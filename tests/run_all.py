# ruff: noqa: E402, S603, S607
# Project-root setup precedes imports; all child argv are constructed in this module, shell=False.
"""Unified KHKT-DP-01 runner. Exit 0=clean, 1=failures, 2=blocked/incomplete."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from tests.reporting.catalog import inventory, write_csv
from tests.reporting.coverage import combine
from tests.reporting.report import environment, parse_junit, render
from tests.support.services import DisposableStack, clean_environment, legacy_urls

FRONTEND = ROOT / "src/frontend/management-web-app"
PYTHON = sys.executable
NPM = shutil.which("npm.cmd") or shutil.which("npm") or "npm"
ROWS: list[dict] = []


def record(
    name: str,
    lane: str,
    status: str,
    message: str = "",
    duration: float = 0.0,
    tc: list[str] | None = None,
    command: str | None = None,
) -> None:
    ROWS.append(
        dict(
            nodeid=name,
            tc=tc or [],
            requirements=[],
            lane=lane,
            level="command",
            status=status,
            duration=duration,
            message=message,
            command=command or name,
        )
    )


def run(
    name: str,
    argv: list[str],
    lane: str,
    output: Path,
    env: dict,
    cwd: Path = ROOT,
    timeout: int = 1800,
    tc: list[str] | None = None,
) -> int:
    log = output / "logs" / (name + ".log")
    log.parent.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    print(f"[{lane}] {name}", flush=True)
    command = subprocess.list2cmdline(argv)
    try:
        with log.open("w", encoding="utf-8") as stream:
            stream.write(command + "\n")
            stream.flush()
            result = subprocess.run(
                argv,
                cwd=cwd,
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                check=False,
            )
        code = result.returncode
        status = "PASS" if code == 0 else "FAIL"
        message = "" if code == 0 else f"Exit {code}; xem logs/{name}.log"
    except (OSError, subprocess.TimeoutExpired) as error:
        code, status = 2, "BLOCKED"
        message = type(error).__name__ + ": không chạy được công cụ hoặc vượt thời hạn; xem log."
    record(name, lane, status, message, time.perf_counter() - start, tc, command)
    return code


def verify_gold() -> list[dict]:
    manifest = json.loads((ROOT / "tests/data/MANIFEST.json").read_text(encoding="utf-8"))
    missing = []
    for item in manifest["datasets"]:
        path = (ROOT / item["path"]).resolve()
        if not path.is_relative_to(ROOT / "tests"):
            raise ValueError("Gold paths must stay within tests/")
        if not path.exists():
            if item.get("required", False):
                raise ValueError("Missing checksummed dataset: " + item["id"])
            missing.append(item)
        elif not item.get("sha256") or sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(
                "Gold checksum mismatch: "
                + item["id"]
                + "; review labels and update manifest explicitly"
            )
    return missing


def pytest_lane(
    lane: str,
    output: Path,
    env: dict,
    workers: int,
    repeat: int = 1,
    paths: list[str] | None = None,
    group: str = "",
) -> None:
    for iteration in range(1, repeat + 1):
        label = (
            lane.lower()
            + ("-" + group if group else "")
            + ("-" + str(iteration) if repeat > 1 else "")
        )
        target = output / "coverage" / label
        target.mkdir(parents=True, exist_ok=True)
        result_path = output / (label + "-backend.json")
        argv = [
            PYTHON,
            "-m",
            "pytest",
            "--dp-lane=" + lane,
            "--dp-results=" + str(result_path),
            "--basetemp=" + str(output / "tmp" / label),
            "-o",
            "cache_dir=" + str(output / "cache" / label),
            "--junitxml=" + str(output / "junit" / (label + "-backend.xml")),
            "--cov-report=xml:" + str(target / "coverage.xml"),
            "--cov-report=html:" + str(target / "html"),
            "--cov-report=term",
            "--timeout=" + ("600" if lane == "L2" else "120"),
            "--tb=short",
            "-q",
        ]
        if paths:
            argv += paths
        if env.get("DP_TEST_MATCH"):
            argv += ["-k", env["DP_TEST_MATCH"]]
        if lane == "L1" and workers > 1:
            argv += ["-n", str(workers)]
        # Per-lane coverage is partial. The original whole-project 85% gate is applied after combining lanes.
        argv += ["--cov-fail-under=0"]
        return_code = run(
            label + "-backend",
            argv,
            lane,
            output,
            {**env, "COVERAGE_FILE": str(target / ".coverage")},
            timeout=1800,
        )
        if return_code == 5 and env.get("DP_TEST_MATCH"):
            ROWS[-1]["status"] = "SKIPPED"
            ROWS[-1]["message"] = "No backend tests in this group match the requested filter"
        stems = {
            p.with_suffix("")
            for p in output.glob(label + "-backend*")
            if p.suffix in {".json", ".jsonl"}
        }
        worker_stems = {p for p in stems if p.name.startswith(label + "-backend-")}
        for stem in sorted(worker_stems or stems):
            complete = stem.with_suffix(".json")
            if complete.exists():
                ROWS.extend(json.loads(complete.read_text(encoding="utf-8")))
            else:
                for line in stem.with_suffix(".jsonl").read_text(encoding="utf-8").splitlines():
                    try:
                        ROWS.append(json.loads(line))
                    except ValueError:
                        record(
                            label + "-partial-evidence",
                            lane,
                            "BLOCKED",
                            "Incomplete final JSONL record after interrupted test process",
                        )
        if lane == "L1":
            for name, script, tc in [
                ("frontend", "test", "TC-UI-001"),
                ("accessibility", "test:a11y", "TC-UI-005"),
            ]:
                junit = output / "junit" / (label + "-" + name + ".xml")
                args = [
                    NPM,
                    "run",
                    script,
                    "--",
                    "--maxWorkers=2",
                    "--reporter=default",
                    "--reporter=junit",
                    "--outputFile=" + str(junit),
                ]
                if name == "frontend":
                    args += [
                        "--coverage",
                        "--coverage.provider=v8",
                        "--coverage.reporter=html",
                        "--coverage.reporter=json-summary",
                        "--coverage.reportsDirectory=" + str(target / "frontend"),
                    ]
                exit_code = run(label + "-" + name, args, lane, output, env, FRONTEND, tc=[tc])
                raw_log = (output / "logs" / (label + "-" + name + ".log")).read_text(
                    encoding="utf-8", errors="replace"
                )
                trusted = not any(
                    token in raw_log
                    for token in (
                        "Unhandled Errors",
                        "Worker exited unexpectedly",
                        "Worker forks emitted error",
                    )
                )
                if exit_code and not any(
                    row["status"] == "FAIL" for row in parse_junit(junit, lane)
                ):
                    trusted = False
                ROWS.extend(parse_junit(junit, lane, trusted=trusted))
    if repeat > 1:
        signatures = []
        for iteration in range(1, repeat + 1):
            prefix = f"l1-{iteration}-backend"
            paths = list(output.glob(prefix + "-*.json")) or [output / (prefix + ".json")]
            signature = {}
            for path in paths:
                if path.exists():
                    for row in json.loads(path.read_text(encoding="utf-8")):
                        signature[row["nodeid"]] = row["status"]
            for name in ("frontend", "accessibility"):
                label_name = f"l1-{iteration}-{name}"
                command = next((r for r in ROWS if r["nodeid"] == label_name), None)
                signature["command:" + name] = command["status"] if command else "BLOCKED"
                log = (output / "logs" / (label_name + ".log")).read_text(
                    encoding="utf-8", errors="replace"
                )
                trusted = not any(
                    token in log
                    for token in (
                        "Unhandled Errors",
                        "Worker exited unexpectedly",
                        "Worker forks emitted error",
                    )
                )
                for row in parse_junit(
                    output / "junit" / f"{label_name}.xml", lane, trusted=trusted
                ):
                    signature[row["nodeid"]] = row["status"]
            signatures.append(signature)
        stable = all(signatures) and all(s == signatures[0] for s in signatures)
        record(
            "L1-stability",
            lane,
            "PASS" if stable else "FAIL",
            "So sanh ket qua tung test backend va frontend giua ba lan chay.",
        )


def static_lane(output: Path, env: dict) -> None:
    commands = [
        ("ruff-format", [PYTHON, "-m", "ruff", "format", "--check", "."], []),
        ("ruff", [PYTHON, "-m", "ruff", "check", "."], []),
        ("mypy", [PYTHON, "-m", "mypy"], []),
        ("architecture", [PYTHON, "src/scripts/check_architecture.py"], ["TC-ARC-001"]),
        ("contracts", [PYTHON, "src/scripts/verify_contracts.py"], ["TC-ARC-003"]),
        (
            "bandit",
            [
                PYTHON,
                "-m",
                "bandit",
                "-r",
                "src/data_platform",
                "-ll",
                "-f",
                "json",
                "-o",
                str(output / "metrics/bandit.json"),
            ],
            ["TC-SEC-003"],
        ),
        (
            "pip-audit",
            [
                PYTHON,
                "-m",
                "pip_audit",
                "--format=json",
                "--output",
                str(output / "metrics/pip-audit.json"),
            ],
            ["TC-SEC-002"],
        ),
    ]
    for name, argv, tc in commands:
        run(name, argv, "L0", output, env, tc=tc, timeout=300)
    # Explicit tracked-file list excludes real .env/.secrets even from the scanner.
    tracked = (
        subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT
        )
        .decode()
        .split("\0")
    )
    safe = [
        p
        for p in tracked
        if p
        and p != ".env"
        and not p.startswith((".env.", ".secrets/", ".runtime/"))
        and not p.startswith("tests/reports/")
    ]
    if ".env.example" not in safe:
        safe.append(".env.example")
    filelist = output / "tracked-scan-files.json"
    filelist.write_text(json.dumps(safe), encoding="utf-8")
    run(
        "detect-secrets",
        [
            PYTHON,
            "tests/static/scan_secrets.py",
            str(filelist),
            str(output / "metrics/secrets.json"),
        ],
        "L0",
        output,
        env,
        tc=["TC-SEC-001"],
    )
    for script in ("typecheck", "lint", "build"):
        run("frontend-" + script, [NPM, "run", script], "L0", output, env, FRONTEND, timeout=300)
    run(
        "npm-audit",
        [NPM, "audit", "--omit=dev", "--json"],
        "L0",
        output,
        env,
        FRONTEND,
        tc=["TC-SEC-002"],
    )


def checkpoint(output: Path, metadata: dict, state: str, group: str | None = None) -> None:
    metadata["run_state"] = state
    metadata["active_group"] = group
    metadata["updated_at"] = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat()
    for filename, value in (
        ("environment.json", metadata),
        (
            "runner_state.json",
            {
                "pid": os.getpid(),
                "state": state,
                "group": group,
                "project": metadata.get("infrastructure", {}).get("project"),
                "updated_at": metadata["updated_at"],
            },
        ),
    ):
        path = output / filename
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)


def main() -> int:
    ROWS.clear()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lanes", default="L0,L1,L2")
    parser.add_argument(
        "--l2-groups",
        default="core,performance,reliability,system",
        help="Comma-separated L2 groups for focused reruns",
    )
    parser.add_argument("--with-l3", action="store_true")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--match", help="Only run backend tests matching a pytest -k expression")
    args = parser.parse_args()
    lanes = list(dict.fromkeys(args.lanes.upper().split(",")))
    if any(lane not in {"L0", "L1", "L2", "L3"} for lane in lanes):
        parser.error("--lanes accepts L0,L1,L2,L3")
    if args.workers < 1 or args.repeat < 1:
        parser.error("workers and repeat must be positive")
    if args.with_l3 and "L3" not in lanes:
        lanes.append("L3")
    groups = list(dict.fromkeys(args.l2_groups.lower().split(",")))
    if not groups or any(g not in {"core", "performance", "reliability", "system"} for g in groups):
        parser.error("--l2-groups accepts core,performance,reliability,system")
    env = clean_environment()
    env.pop("DP_TEST_MATCH", None)
    if args.match:
        env["DP_TEST_MATCH"] = args.match
    metadata = environment()
    metadata["test_filter"] = args.match
    metadata["l2_groups"] = groups
    stamp = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%Y%m%d-%H%M%S")
    output = (
        args.output
        or ROOT
        / "tests/reports"
        / (
            "baseline/" + stamp + "_" + metadata["commit"][:7]
            if args.baseline
            else stamp + "_" + metadata["commit"][:7]
        )
    ).resolve()
    if not output.is_relative_to(ROOT / "tests/reports"):
        parser.error("--output must be inside tests/reports")
    if output.exists() and any(output.iterdir()):
        parser.error("Output directory must be empty to avoid mixing reports")
    output.mkdir(parents=True, exist_ok=True)
    for folder in ("junit", "coverage", "metrics", "logs", "tmp"):
        (output / folder).mkdir(exist_ok=True)
    env["DP_TEST_REPORT_DIR"] = str(output)
    checkpoint(output, metadata, "RUNNING")
    print("Report: " + str(output), flush=True)
    listing = inventory()
    write_csv(ROOT / "tests/reports/inventory.csv", listing)
    write_csv(
        output / "cleanup_log.csv",
        json.loads((ROOT / "tests/cleanup_decisions.json").read_text(encoding="utf-8")),
    )
    stack = None
    try:
        missing = verify_gold()
        metadata["missing_gold"] = [x["id"] for x in missing]
        for lane in lanes:
            checkpoint(output, metadata, "RUNNING", lane)
            if lane == "L0":
                static_lane(output, env)
            elif lane == "L1":
                pytest_lane("L1", output, env, args.workers, args.repeat)
            elif lane == "L2":
                stack = DisposableStack()
                metadata["infrastructure"] = {"project": stack.project}
                checkpoint(output, metadata, "RUNNING", "L2-startup")
                try:
                    endpoints = stack.start()
                except (OSError, subprocess.SubprocessError) as error:
                    detail = str(getattr(error, "stderr", None) or type(error).__name__)
                    detail = detail.replace(stack.env["DP_TEST_PASSWORD"], "<redacted>")
                    (output / "logs/infrastructure.log").write_text(detail, encoding="utf-8")
                    record(
                        "L2-disposable-infrastructure",
                        "L2",
                        "BLOCKED",
                        "Docker Desktop chưa chạy hoặc hạ tầng disposable không sẵn sàng. Không dùng CSDL phát triển.",
                    )
                else:
                    metadata["infrastructure"] = stack.versions
                    env.update(legacy_urls(endpoints))
                    env["DP_TEST_COMPOSE_PROJECT"] = stack.project
                    env.update({k: v for k, v in stack.env.items() if k.startswith("DP_TEST_")})
                    core = ["tests/foundation"] + [
                        str(p.relative_to(ROOT))
                        for p in sorted((ROOT / "tests").glob("layer*"))
                        if p.is_dir()
                    ]
                    for name, selected in (
                        ("core", core),
                        ("performance", ["tests/performance"]),
                        ("reliability", ["tests/reliability"]),
                        ("system", ["tests/system"]),
                    ):
                        if name not in groups:
                            continue
                        checkpoint(output, metadata, "RUNNING", "L2-" + name)
                        pytest_lane("L2", output, env, 1, paths=selected, group=name)
            else:
                if os.getenv("DP_TEST_ENABLE_REAL_LANE") != "1":
                    record(
                        "L3-authorization",
                        "L3",
                        "BLOCKED",
                        "L3 cần DP_TEST_ENABLE_REAL_LANE=1 và dữ liệu vàng. Không chạy reset.",
                    )
                else:
                    # No reset or mutation of the development stack is ever performed here.
                    pytest_lane("L3", output, env, 1)
    except (ValueError, OSError, KeyboardInterrupt) as error:
        record("runner-precondition", "L0", "BLOCKED", str(error))
    finally:
        if stack is not None:
            try:
                stack.stop()
            except (OSError, subprocess.SubprocessError):
                record(
                    "L2-cleanup",
                    "L2",
                    "FAIL",
                    "Không xóa được stack disposable; kiểm tra Docker project " + stack.project,
                )
        try:
            coverage = combine(output)
            metadata["combined_coverage"] = coverage
            if coverage is not None:
                complete = all(lane in lanes for lane in ("L1", "L2")) and any(
                    row["lane"] == "L2" and row["level"] != "command" for row in ROWS
                )
                passed = (
                    coverage["combined_percent"] >= 85
                    and coverage["line_rate"] >= 0.85
                    and coverage["branch_rate"] >= 0.70
                )
                record(
                    "whole-project-coverage",
                    "L1+L2",
                    ("PASS" if passed else "FAIL") if complete else "BLOCKED",
                    "Coverage gate requires combined L1+L2; measured: " + str(coverage),
                    tc=[],
                )
                ROWS[-1]["requirements"] = ["NFR-05"]
        except Exception as error:
            record(
                "coverage-report",
                "L1+L2",
                "FAIL",
                type(error).__name__ + ": cannot combine coverage",
            )
        checkpoint(output, metadata, "FINISHED")
        result = render(output, ROWS, metadata, listing)
        latest = ROOT / "tests/reports/LATEST.txt"
        latest.write_text(str(output), encoding="utf-8")
        print(f"Report: {output / 'TEST_REPORT.html'}", flush=True)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
