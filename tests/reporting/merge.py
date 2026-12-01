"""Merge selected, completed evidence; never copy runtime secrets or temporary databases.

Usage: python -m tests.reporting.merge path/to/selection.json
A selection contains output and parts: {source, results, lanes, include}.
Results defaults to results.json. Include is an explicit list of artifact globs.
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from tests.reporting.catalog import ROOT, inventory, write_csv
from tests.reporting.coverage import combine
from tests.reporting.report import render


def merge(selection: Path) -> Path:
    plan = json.loads(selection.read_text(encoding="utf-8"))
    report_root = (ROOT / "tests/reports").resolve()
    output = (ROOT / plan["output"]).resolve()
    if not output.is_relative_to(report_root) or output.exists():
        raise ValueError("Output must be a new directory inside tests/reports")
    parts, rows, metadata = [], [], None
    for part in plan["parts"]:
        source = (ROOT / part["source"]).resolve()
        if not source.is_relative_to(report_root):
            raise ValueError("Evidence must be inside tests/reports")
        env = json.loads((source / "environment.json").read_text(encoding="utf-8"))
        if env.get("run_state") == "RUNNING":
            raise ValueError("Wait for the source run to finish before merging evidence")
        if metadata is None:
            metadata = dict(env)
        elif any(env[key] != metadata[key] for key in ("commit", "seed")):
            raise ValueError("Cannot merge different product commits or seeds")
        evidence = []
        hashes = {}
        for filename in part.get("results", ["results.json"]):
            path = source / filename
            if not path.is_file():
                raise ValueError("Missing result artifact: " + str(path))
            hashes[filename] = hashlib.sha256(path.read_bytes()).hexdigest()
            evidence.extend(json.loads(path.read_text(encoding="utf-8")))
        selected = [
            dict(row, evidence_source=source.name)
            for row in evidence
            if row["level"] != "plan-condition"
            and row["level"] not in part.get("exclude_levels", [])
            and row["nodeid"] not in {"whole-project-coverage", "coverage-report"}
            and (not part.get("lanes") or row["lane"] in part["lanes"])
            and (not part.get("include_tc") or set(row.get("tc", [])) & set(part["include_tc"]))
            and (not part.get("include_nodeids") or row["nodeid"] in part["include_nodeids"])
            and row["nodeid"] not in part.get("exclude_nodeids", [])
            and not (row["level"] == "command" and row["status"] == "SKIPPED")
        ]
        rows.extend(selected)
        parts.append(
            dict(
                source=source.name,
                selected_rows=len(selected),
                hashes=hashes,
                infrastructure=env.get("infrastructure"),
                timestamp=env["timestamp"],
                selection=part,
            )
        )
    output.mkdir(parents=True)
    for folder in ("metrics", "logs", "coverage", "junit"):
        (output / folder).mkdir()
    for part in plan["parts"]:
        source = (ROOT / part["source"]).resolve()
        raw = output / "evidence" / source.name
        raw.mkdir(parents=True, exist_ok=True)
        for filename in part.get("results", ["results.json"]):
            shutil.copy2(source / filename, raw / Path(filename).name)
        for pattern in part.get("include", []):
            for path in source.glob(pattern):
                relative = path.relative_to(source)
                if any(piece in {"tmp", "cache", "generated-secrets"} for piece in relative.parts):
                    raise ValueError("Temporary runtime artifacts are not report evidence")
                if part.get("artifact_prefix") and relative.parts[0] in {
                    "coverage",
                    "logs",
                    "junit",
                }:
                    relative = (
                        Path(relative.parts[0])
                        / (part["artifact_prefix"] + relative.parts[1])
                        / Path(*relative.parts[2:])
                        if path.is_dir()
                        else Path(relative.parts[0]) / (part["artifact_prefix"] + relative.name)
                    )
                destination = output / relative
                if path.is_dir():
                    shutil.copytree(path, destination, dirs_exist_ok=True)
                else:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, destination)
    assert metadata is not None
    metadata.update(
        evidence_parts=parts,
        run_state="MERGED",
        active_group=None,
        test_filter=None,
        merge_note=plan.get("note", ""),
    )
    coverage = combine(output)
    metadata["combined_coverage"] = coverage
    if coverage:
        passed = (
            coverage["combined_percent"] >= 85
            and coverage["line_rate"] >= 0.85
            and coverage["branch_rate"] >= 0.70
        )
        rows.append(
            dict(
                nodeid="whole-project-coverage",
                lane="L1+L2",
                level="command",
                status="PASS" if passed else "FAIL",
                duration=0,
                tc=[],
                requirements=["NFR-05"],
                message=json.dumps(coverage),
            )
        )
    (output / "provenance.json").write_text(
        json.dumps(parts, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    listing = inventory()
    write_csv(output / "inventory.csv", listing)
    render(output, rows, metadata, listing)
    (report_root / "LATEST.txt").write_text(str(output), encoding="utf-8")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection", type=Path)
    print(merge(parser.parse_args().selection))


if __name__ == "__main__":
    main()
