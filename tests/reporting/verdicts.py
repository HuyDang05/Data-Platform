"""Per-condition verdicts: derived from execution evidence, refined only by a reviewed file.

Evidence decides PASS/FAIL. ``tests/condition_review.json`` may only *narrow* a verdict
(``partial``: the automated cases do not exercise the whole condition) or explain why there is
no evidence (``out_of_scope``, ``awaiting_gold``). It can never turn a failure into a pass.
"""

from __future__ import annotations

import json
from collections import Counter

from tests.reporting.catalog import ROOT

REVIEW = ROOT / "tests/condition_review.json"
PASS, PARTIAL, FAIL = "ĐẠT", "ĐẠT MỘT PHẦN", "KHÔNG ĐẠT"
GOLD, OUT, NONE = "CHỜ DỮ LIỆU VÀNG", "NGOÀI PHẠM VI", "CHƯA CÓ BẰNG CHỨNG"
ORDER = (PASS, PARTIAL, FAIL, GOLD, OUT, NONE)


def review() -> dict:
    if not REVIEW.exists():
        return {"out_of_scope": {}, "awaiting_gold": {}, "partial": {}}
    data = json.loads(REVIEW.read_text(encoding="utf-8"))
    return {key: data.get(key, {}) for key in ("out_of_scope", "awaiting_gold", "partial")}


def unique_results(rows: list[dict]) -> list[dict]:
    """One row per executed test (repeated L1 runs collapse): FAIL wins, then PASS."""
    merged: dict[str, dict] = {}
    for row in rows:
        if row["level"] in {"plan-condition", "command"}:
            continue
        item = merged.setdefault(
            row["nodeid"], {**row, "statuses": Counter(), "executions": 0, "duration": 0.0}
        )
        item["statuses"][row["status"]] += 1
        item["executions"] += 1
        item["duration"] += float(row.get("duration") or 0)
    for item in merged.values():
        statuses = item["statuses"]
        item["status"] = next(
            (s for s in ("FAIL", "PASS", "XFAIL", "BLOCKED", "SKIPPED") if statuses[s]), "SKIPPED"
        )
        item["flaky"] = bool(statuses["FAIL"] and statuses["PASS"])
    return list(merged.values())


def condition_verdicts(catalog: dict, rows: list[dict]) -> list[dict]:
    notes = review()
    verdicts = []
    for tc, spec in catalog.items():
        evidence = [r for r in rows if tc in r.get("tc", []) and r["level"] != "plan-condition"]
        statuses = Counter(r["status"] for r in evidence)
        tests = {r["nodeid"] for r in evidence if r["level"] != "command"}
        note = ""
        if tc in notes["out_of_scope"]:
            verdict, note = OUT, notes["out_of_scope"][tc]
        elif statuses["FAIL"]:
            verdict = FAIL
            failed = sorted(
                {r["nodeid"].split("::")[-1] for r in evidence if r["status"] == "FAIL"}
            )
            note = "Ca không đạt: " + ", ".join(failed[:5])
        elif statuses["PASS"]:
            verdict = PARTIAL if tc in notes["partial"] else PASS
            note = notes["partial"].get(tc, "")
        elif tc in notes["awaiting_gold"]:
            verdict, note = GOLD, notes["awaiting_gold"][tc]
        else:
            verdict = NONE
            note = "Không có lần thực thi hợp lệ trong báo cáo này" + (
                " (chỉ có: " + ", ".join(sorted(statuses)) + ")" if statuses else ""
            )
        verdicts.append(
            dict(
                tc=tc,
                suite=spec["suite"],
                priority=spec["priority"],
                requirements=";".join(spec["requirements"]),
                description=spec["description"],
                verdict=verdict,
                unique_tests=len(tests),
                executions=sum(statuses.values()),
                outcomes=";".join(f"{k}={v}" for k, v in sorted(statuses.items())),
                note=note,
            )
        )
    return verdicts


def conclusion(verdicts: list[dict]) -> str:
    counts = Counter(v["verdict"] for v in verdicts)
    summary = ", ".join(f"{name}: {counts[name]}" for name in ORDER if counts[name])
    if counts[FAIL]:
        head = f"KHÔNG ĐẠT tiêu chí kết thúc: {counts[FAIL]} điều kiện không đạt"
    elif counts[NONE]:
        head = f"CHƯA ĐỦ BẰNG CHỨNG: {counts[NONE]} điều kiện chưa có lần thực thi hợp lệ"
    else:
        head = (
            "ĐẠT tiêu chí kết thúc trong phạm vi đã thực thi; các điều kiện còn lại có lý do "
            "được ghi nhận (chờ dữ liệu vàng hoặc ngoài phạm vi)"
        )
    return f"{head}. Phân bố {len(verdicts)} điều kiện: {summary}"


def requirement_rows(catalog: dict, verdicts: list[dict]) -> list[list]:
    by_tc = {v["tc"]: v["verdict"] for v in verdicts}
    requirements = sorted(
        {r for spec in catalog.values() for r in spec["requirements"]},
        key=lambda r: (r.startswith("NFR"), int(r.split("-")[1])),
    )
    rows = []
    for requirement in requirements:
        cases = [tc for tc, spec in catalog.items() if requirement in spec["requirements"]]
        verdict_counts = Counter(by_tc[tc] for tc in cases)
        if verdict_counts[FAIL]:
            overall = FAIL
        elif all(by_tc[tc] in {PASS, OUT} for tc in cases) and verdict_counts[PASS]:
            overall = PASS
        elif verdict_counts[PASS] or verdict_counts[PARTIAL]:
            overall = PARTIAL
        else:
            overall = NONE
        rows.append(
            [
                requirement,
                len(cases),
                verdict_counts[PASS],
                verdict_counts[PARTIAL],
                verdict_counts[FAIL],
                verdict_counts[GOLD] + verdict_counts[OUT] + verdict_counts[NONE],
                overall,
                "; ".join(cases),
            ]
        )
    return rows


__all__ = [
    "FAIL",
    "GOLD",
    "NONE",
    "ORDER",
    "OUT",
    "PARTIAL",
    "PASS",
    "conclusion",
    "condition_verdicts",
    "requirement_rows",
    "review",
    "unique_results",
]
