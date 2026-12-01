"""Regression checks for trustworthy reporting, rather than product coverage."""

import json
import sys
from pathlib import Path

import pytest

from tests.reporting.report import latex_escape, parse_junit, render


def test_junit_failure_and_trace_tags_survive_normalization(tmp_path: Path) -> None:
    path = tmp_path / "frontend.xml"
    path.write_text(
        '<testsuites><testsuite><testcase classname="Form" name="[TC-UI-002][FR-01] rejects input" time="0.2">'
        '<failure message="assertion">Mismatch</failure></testcase></testsuite></testsuites>',
        encoding="utf-8",
    )
    rows = parse_junit(path, "L1")
    assert rows[0]["status"] == "FAIL"
    assert rows[0]["tc"] == ["TC-UI-002"]
    assert rows[0]["requirements"] == ["FR-01"]
    assert rows[0]["message"] == "Mismatch"


def test_report_does_not_turn_unexecuted_plan_conditions_into_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "matplotlib", None)
    env = dict(commit="a" * 40, timestamp="2026-12-01T00:00:00+07:00", dirty=True)
    code = render(tmp_path, [], env, [])
    rows = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert code == 2
    assert any(row["tc"] == ["TC-SYS-004"] and row["status"] == "BLOCKED" for row in rows)
    assert not any(row["status"] == "PASS" for row in rows)
    assert (tmp_path / "TEST_REPORT.html").exists()
    assert (tmp_path / "latex/hnsw.tex").exists()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("a_b&c%", r"a\_b\&c\%"),
        (0.85, "0{,}85"),
    ],
)
def test_latex_escapes_identifiers_and_formats_decimal_comma(value: object, expected: str) -> None:
    assert latex_escape(value) == expected


def test_untrusted_junit_passes_are_blocked_and_real_failures_remain_failures(
    tmp_path: Path,
) -> None:
    path = tmp_path / "worker-crashed.xml"
    path.write_text(
        '<testsuites tests="2" failures="1"><testsuite>'
        '<testcase classname="screen" name="rendered" time="0"/>'
        '<testcase classname="screen" name="failed" time="1">'
        '<failure message="assertion">expected rows</failure></testcase>'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )
    rows = parse_junit(path, "L1", trusted=False)
    assert [row["status"] for row in rows] == ["BLOCKED", "FAIL"]
    assert "cannot be trusted" in rows[0]["message"]
    assert "expected rows" in rows[1]["message"]


def test_frontend_process_crash_is_not_hidden_by_an_unrelated_backend_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "matplotlib", None)
    env = dict(commit="a" * 40, timestamp="2026-12-01T00:00:00+07:00", dirty=True)
    rows = [
        dict(
            nodeid="backend::contract",
            tc=["TC-ARC-004"],
            requirements=["NFR-05"],
            lane="L1",
            level="architecture",
            status="FAIL",
            duration=1,
            message="route drift",
        ),
        dict(
            nodeid="l1-frontend",
            tc=["TC-UI-001"],
            requirements=["FR-15"],
            lane="L1",
            level="command",
            status="FAIL",
            duration=1,
            message="worker exited",
        ),
    ]
    assert render(tmp_path, rows, env, []) == 1
    import csv

    with (tmp_path / "defects.csv").open(encoding="utf-8-sig") as source:
        summaries = {row["summary"] for row in csv.DictReader(source)}
    assert "backend::contract" in summaries
    assert "l1-frontend" in summaries
