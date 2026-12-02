"""Read-only L3 quality measurements against owner-labelled gold data (DS-03, DS-04).

TC-QUAL-001: M05 linking on DS-03-v2. Predicted link = both members belong to the same M05
entity; candidate = predicted or reported as a near miss. Counts and rates come from M05's own
``evaluate`` (domain.evaluation) per partition, with Wilson 95 % intervals.
TC-QUAL-002: M06 enrichment on DS-04. A labelled relation is found when an accepted or
review-required M06 artifact of the same source carries the same predicate and object
(case/space-insensitive); precision is measured over the artifacts of the labelled sources.
Both stay BLOCKED (never PASS) until the owner's approved, checksummed labels exist.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest
from tests.reporting.catalog import write_csv
from tests.support.metrics import classification, wilson
from tests.support.services import validate_local_url

from data_platform.layer2_processing.m05_entity_resolution.domain.evaluation import evaluate

pytestmark = [pytest.mark.acceptance]


def stack(gold: str, label: str) -> tuple[dict, httpx.Client]:
    if os.getenv("DP_TEST_ENABLE_REAL_LANE") != "1":
        pytest.skip("BLOCKED: L3 chưa được bật rõ ràng")
    path = Path("tests/data") / gold
    if not path.exists():
        pytest.skip(f"BLOCKED: thiếu dữ liệu vàng {label} do chủ dự án gán nhãn")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("approved"):
        pytest.skip(f"BLOCKED: dữ liệu vàng {label} chưa được duyệt (approved=false)")
    target = os.getenv("DP_TEST_ACCEPTANCE_URL", "")
    if not target:
        pytest.skip("BLOCKED: cần DP_TEST_ACCEPTANCE_URL của API phát triển đã chuẩn bị dữ liệu")
    validate_local_url(target, database=False)
    http = httpx.Client(
        base_url=target.rstrip("/") + "/api/management/v1",
        headers={
            "X-Organization-ID": os.getenv("DP_TEST_ORGANIZATION_ID", "thesis-org"),
            "X-Principal-ID": "quality-evaluator",
            "X-Roles": "OPERATOR",
        },
        timeout=60,
    )
    return data, http


def metrics_dir() -> Path:
    path = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    path.mkdir(parents=True, exist_ok=True)
    return path


def member_index(http: httpx.Client) -> tuple[dict[str, str], set[tuple[str, str]]]:
    """member id -> M05 entity id, and member pairs M05 reported as near misses."""
    owner: dict[str, str] = {}
    near_entities: set[tuple[str, str]] = set()
    offset: int | None = 0
    while offset is not None:
        page = http.get(
            "/layer2/entity-resolution/explorer/entities", params={"limit": 100, "offset": offset}
        ).json()
        for card in page.get("items", []):
            detail = http.get(f"/layer2/entity-resolution/explorer/entities/{card['entity_id']}")
            body = detail.json()
            for member in body.get("members", []):
                owner[str(member["member_id"])] = card["entity_id"]
            for near in body.get("near_misses", []):
                other = near.get("other") or (near.get("other_card") or {}).get("entity_id")
                if other:
                    near_entities.add(tuple(sorted((card["entity_id"], other))))  # type: ignore[arg-type]
        offset = page.get("next_offset")
    return owner, near_entities


@pytest.mark.tc("TC-QUAL-001")
@pytest.mark.req("FR-07")
def test_entity_resolution_quality_on_ds03() -> None:
    data, http = stack("entity-resolution-gold-v2.json", "DS-03-v2")
    with http:
        owner, near = member_index(http)
    rows = []
    for partition in ("calibration", "held_out"):
        pairs = [p for p in data["pairs"] if p["partition"] == partition]
        positive = {(p["left_id"], p["right_id"]) for p in pairs if p["match"]}
        negative = {(p["left_id"], p["right_id"]) for p in pairs if not p["match"]}
        predicted, candidates, missing = set(), set(), 0
        for left, right in positive | negative:
            a, b = owner.get(left), owner.get(right)
            if a is None or b is None:
                missing += 1
                continue
            if a == b:
                predicted.add((left, right))
            if a == b or tuple(sorted((a, b))) in near:
                candidates.add((left, right))
        result = evaluate(positive, negative, predicted, candidates)
        derived = classification(result.tp, result.fp, result.tn, result.fn)
        precision_ci = (
            wilson(result.tp, result.tp + result.fp) if result.tp + result.fp else (None, None)
        )
        recall_ci = wilson(result.tp, len(positive)) if positive else (None, None)
        rows.append(
            dict(
                partition=partition,
                pairs=len(pairs),
                tp=result.tp,
                fp=result.fp,
                tn=result.tn,
                fn=result.fn,
                precision=round(derived["precision"], 4),
                recall=round(derived["recall"], 4),
                f1=round(derived["f1"], 4),
                candidate_recall=result.candidate_recall_bp / 10_000,
                false_merge_rate=result.false_merge_bp / 10_000,
                false_split_rate=result.false_split_bp / 10_000,
                precision_ci95=precision_ci,
                recall_ci95=recall_ci,
                ci95_low=recall_ci[0],
                ci95_high=recall_ci[1],
                members_not_found=missing,
            )
        )
    write_csv(metrics_dir() / "entity_quality.csv", rows)
    assert all(row["members_not_found"] == 0 for row in rows), rows


def _norm(value: object) -> str:
    return " ".join(str(value).casefold().split())


@pytest.mark.tc("TC-QUAL-002")
@pytest.mark.req("FR-08")
def test_semantic_enrichment_quality_on_ds04() -> None:
    data, http = stack("semantic-enrichment-gold-v1.json", "DS-04")
    rows = []
    with http:
        for kind in ("documents", "records"):
            labels = data[kind]
            sources = {item["source_id"] for item in labels}
            produced: set[tuple[str, str, str]] = set()
            for source in sorted(sources):
                offset: int | None = 0
                while offset is not None:
                    page = http.get(
                        "/layer2/semantic-enrichment/artifacts",
                        params={"subject": source, "limit": 100, "offset": offset},
                    ).json()
                    for item in page.get("items", []):
                        if item.get("disposition") in {"ACCEPTED", "REVIEW_REQUIRED"}:
                            produced.add(
                                (
                                    source,
                                    _norm(item.get("semantic_key")),
                                    _norm(item.get("value") or item.get("payload_value")),
                                )
                            )
                    offset = page.get("next_offset")
            gold = {
                (item["source_id"], _norm(item["predicate"]), _norm(item["object"]))
                for item in labels
            }
            tp, fp, fn = len(gold & produced), len(produced - gold), len(gold - produced)
            derived = classification(tp, fp, 0, fn)
            rows.append(
                dict(
                    unit_kind=kind,
                    labels=len(gold),
                    produced=len(produced),
                    tp=tp,
                    fp=fp,
                    fn=fn,
                    precision=round(derived["precision"], 4),
                    recall=round(derived["recall"], 4),
                    f1=round(derived["f1"], 4),
                    recall_ci95=wilson(tp, len(gold)) if gold else None,
                )
            )
    write_csv(metrics_dir() / "semantic_quality.csv", rows)
    assert all(row["labels"] >= 30 for row in rows), rows
