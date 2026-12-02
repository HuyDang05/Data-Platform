"""Combine per-lane coverage before applying the unchanged whole-project gate."""

import json
from pathlib import Path

from coverage import Coverage, CoverageData

from tests.reporting.catalog import write_csv


def combine(output: Path) -> dict | None:
    sources = []
    # ``.coverage`` is the pytest process; ``.coverage.<host>.<pid>.<n>`` are API/worker/beat
    # children started by the system fixtures (tests/support/child_coverage.py).
    paths = [
        *(output / "coverage").glob("*/.coverage"),
        *(output / "coverage").glob("*/.coverage.*"),
    ]
    child_files = 0
    for path in paths:
        data = CoverageData(basename=str(path))
        data.read()
        if data.measured_files():
            sources.append(path)
            child_files += path.name != ".coverage"
    if not sources:
        return None
    destination = output / "coverage" / "combined"
    destination.mkdir(parents=True, exist_ok=True)
    cov = Coverage(data_file=str(destination / ".coverage"))
    cov.combine(data_paths=[str(path) for path in sources], strict=True, keep=True)
    cov.save()
    cov.xml_report(outfile=str(destination / "coverage.xml"))
    cov.html_report(directory=str(destination / "html"))
    cov.json_report(outfile=str(destination / "coverage.json"))
    report = json.loads((destination / "coverage.json").read_text(encoding="utf-8"))
    layers = {}
    for filename, data in report["files"].items():
        pieces = filename.replace("\\", "/").split("/")
        index = pieces.index("data_platform") + 1
        layer = pieces[index] if index < len(pieces) else "other"
        counts = layers.setdefault(
            layer, dict(statements=0, covered_lines=0, branches=0, covered_branches=0)
        )
        summary = data["summary"]
        counts["statements"] += summary["num_statements"]
        counts["covered_lines"] += summary["covered_lines"]
        counts["branches"] += summary["num_branches"]
        counts["covered_branches"] += summary["covered_branches"]
    write_csv(
        output / "metrics/coverage_by_layer.csv",
        [
            dict(
                layer=layer,
                **counts,
                line_rate=counts["covered_lines"] / counts["statements"]
                if counts["statements"]
                else 1.0,
                branch_rate=counts["covered_branches"] / counts["branches"]
                if counts["branches"]
                else None,
            )
            for layer, counts in sorted(layers.items())
        ],
    )
    totals = report["totals"]
    return dict(
        line_rate=totals["covered_lines"] / totals["num_statements"],
        branch_rate=totals["covered_branches"] / totals["num_branches"],
        combined_percent=totals["percent_covered"],
        child_process_data_files=child_files,
    )
