"""Run the selected API/worker profile and React management app from one entry point."""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend" / "management-web-app"
MANAGEMENT_PORTS = (8000, 5173)
MIGRATION_TIMEOUT_SECONDS = 120
LOCAL_BUSINESS_TOKEN = "local-business-token"  # noqa: S105 - documented local-only credential
MAX_LOCAL_WORKER_PROCESSES = 9

LOCAL_WORKER_GROUPS: tuple[tuple[str, str, int], ...] = (
    (
        "control",
        "foundation.smoke.v1,layer1.m03.runs.v1,layer2.processing-workflow.v1,"
        "layer2.status.v1",
        1,
    ),
    (
        "ingestion",
        "layer2.m02.nosql-ingestion.v1,layer2.m03.document-extraction.v1",
        4,
    ),
    ("m04", "layer2.m04.normalization.v1,layer2.m04.recovery.v1", 1),
    (
        "downstream",
        "layer2.m05.entity-resolution.v1,layer2.m06.semantic-enrichment.v1,"
        "layer2.m07.chunking-embedding.v1,layer2.m08.quality-review.v1",
        2,
    ),
    ("maintenance", "layer2.maintenance.v1,layer2.recovery.v1", 1),
)


def _worker_process_count(group: str, default: int) -> int:
    variable = f"DATA_PLATFORM_{group.upper()}_WORKER_PROCESSES"
    raw = os.environ.get(variable, str(default))
    try:
        value = int(raw)
    except ValueError as error:
        raise RuntimeError(f"{variable} must be an integer") from error
    if not 1 <= value <= 16:
        raise RuntimeError(f"{variable} must be between 1 and 16")
    return value


def worker_commands() -> tuple[tuple[str, ...], ...]:
    """Build bounded Windows-safe solo workers with explicit queue ownership."""
    process_counts = {
        group: _worker_process_count(group, default)
        for group, _queues, default in LOCAL_WORKER_GROUPS
    }
    total_processes = sum(process_counts.values())
    if total_processes > MAX_LOCAL_WORKER_PROCESSES:
        raise RuntimeError(
            "local worker process total "
            f"{total_processes} exceeds the safe connection budget "
            f"{MAX_LOCAL_WORKER_PROCESSES}; rebalance DATA_PLATFORM_*_WORKER_PROCESSES"
        )
    commands: list[tuple[str, ...]] = []
    for group, queues, _default in LOCAL_WORKER_GROUPS:
        for index in range(1, process_counts[group] + 1):
            commands.append(
                (
                    sys.executable,
                    "-m",
                    "data_platform.bootstrap",
                    "worker",
                    f"--queues={queues}",
                    "--concurrency=1",
                    f"--worker-name=local-{group}-{index}",
                )
            )
    return tuple(commands)


def commands(profile: str = "default") -> tuple[tuple[str, ...], ...]:
    npm = shutil.which("npm") or "npm"
    if profile == "local-business":
        return (
            (sys.executable, "-m", "data_platform.demo.local_business_api"),
            (npm, "run", "dev"),
        )
    return (
        (sys.executable, "-m", "data_platform.bootstrap", "migrate"),
        (sys.executable, "-m", "data_platform.bootstrap", "api"),
        *worker_commands(),
        (sys.executable, "-m", "data_platform.bootstrap", "scheduler"),
        (npm, "run", "dev"),
    )


def _wait_ready(url: str, attempts: int = 40) -> None:
    for _ in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=1) as response:  # noqa: S310 - local URL
                if response.status < 500:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.25)
    raise RuntimeError(f"management API did not become ready: {url}")


def _port_is_listening(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.2):
            return True
    except OSError:
        return False


def _require_free_management_ports() -> None:
    occupied = [port for port in MANAGEMENT_PORTS if _port_is_listening("127.0.0.1", port)]
    if occupied:
        rendered = ", ".join(str(port) for port in occupied)
        raise RuntimeError(
            f"Management ports {rendered} are already in use by a previous runtime. "
            "Stop the existing dev_management process with Ctrl+C, then start it again."
        )


def _run_migration(command: tuple[str, ...], environment: dict[str, str]) -> None:
    """Run migrations with visible progress and a bounded startup wait."""
    print("[startup 1/3] Applying database migrations...", flush=True)
    started = time.monotonic()
    subprocess.run(  # noqa: S603
        command,
        cwd=ROOT,
        check=True,
        timeout=MIGRATION_TIMEOUT_SECONDS,
        env=environment,
    )
    elapsed = time.monotonic() - started
    print(f"[startup 1/3] Migrations ready ({elapsed:.1f}s).", flush=True)


def _terminate_process_tree(process: subprocess.Popen[bytes], *, platform: str = os.name) -> None:
    if process.poll() is not None:
        return
    if platform == "nt":
        taskkill = shutil.which("taskkill")
        if taskkill is not None:
            subprocess.run(  # noqa: S603 - resolved Windows binary and numeric child PID
                (taskkill, "/PID", str(process.pid), "/T", "/F"),
                check=False,
                capture_output=True,
                timeout=10,
            )
            return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def run(profile: str = "default") -> None:
    _require_free_management_ports()
    selected_commands = commands(profile)
    environment = os.environ.copy()
    git = shutil.which("git")
    revision = ""
    if git is not None:
        revision = subprocess.run(  # noqa: S603 - resolved git executable, fixed arguments
            (git, "rev-parse", "HEAD"),
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    if len(revision) != 40 or any(character not in "0123456789abcdef" for character in revision):
        revision = "0" * 40
    environment.setdefault("DATA_PLATFORM_SOURCE_REVISION", revision)
    environment.setdefault("DATA_PLATFORM_BUILT_AT", datetime.now(UTC).isoformat())
    environment.setdefault("DATA_PLATFORM_ENABLE_LAYER2_RUNTIME", "true")
    environment.setdefault("DATA_PLATFORM_LAYER2_CONTENT_ROOT", str(ROOT / ".runtime" / "layer2"))
    environment.setdefault("DATA_PLATFORM_BROKER_VISIBILITY_TIMEOUT_SECONDS", "14400")
    process_commands: tuple[tuple[str, ...], ...]
    if profile == "local-business":
        api, frontend = selected_commands
        environment.setdefault(
            "DATA_PLATFORM_LOCAL_BUSINESS_DB",
            str(ROOT / ".runtime" / "local-business" / "local-business.db"),
        )
        print("[startup 1/3] SQLite local-business store ready.", flush=True)
        process_commands = (api, frontend)
    else:
        migration = selected_commands[0]
        api = selected_commands[1]
        frontend = selected_commands[-1]
        _run_migration(migration, environment)
        process_commands = (api, *selected_commands[2:-1], frontend)
    process_label = (
        "local API and inline workers"
        if profile == "local-business"
        else f"API, {len(process_commands) - 3} bounded queue workers, and scheduler"
    )
    print(f"[startup 2/3] Starting {process_label}...", flush=True)
    backend_commands = process_commands[:-1]
    frontend_command = process_commands[-1]
    processes = [
        subprocess.Popen(  # noqa: S603 - commands are fixed by the selected profile
            command,
            cwd=ROOT,
            env=environment,
        )
        for command in backend_commands
    ]
    try:
        print("[startup 3/3] Waiting for API before starting frontend...", flush=True)
        ready_url = (
            "http://127.0.0.1:8000/health"
            if profile == "local-business"
            else "http://127.0.0.1:8000/api/management/v1/connectors"
        )
        _wait_ready(ready_url)
        processes.append(
            subprocess.Popen(  # noqa: S603 - fixed npm frontend command
                frontend_command,
                cwd=FRONTEND,
                env=environment,
            )
        )
        print("Management runtime ready: http://127.0.0.1:5173/layer2")
        if profile == "local-business":
            print(f"Development token: {LOCAL_BUSINESS_TOKEN}")
        for process in processes:
            process.wait()
    except KeyboardInterrupt:
        pass
    finally:
        for process in reversed(processes):
            _terminate_process_tree(process)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print the five commands only")
    parser.add_argument("--profile", choices=("default", "local-business"), default="default")
    arguments = parser.parse_args(argv)
    if arguments.dry_run:
        for command in commands(arguments.profile):
            print(" ".join(command))
        return 0
    try:
        if arguments.profile == "default":
            run()
        else:
            run(arguments.profile)
    except KeyboardInterrupt:
        print("Startup cancelled by user; child processes have been stopped.", file=sys.stderr)
        return 130
    except subprocess.TimeoutExpired as error:
        print(
            f"ERROR: Startup phase timed out after {error.timeout} seconds: {error.cmd}",
            file=sys.stderr,
        )
        return 2
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
