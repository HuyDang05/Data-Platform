"""Enforce real labelling requirements, without substituting generated labels."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.quality
@pytest.mark.req("FR-07")
def test_entity_gold_is_approved_disjoint_and_sufficient() -> None:
    path = ROOT / "tests/data/entity-resolution-gold-v2.json"
    if not path.exists():
        pytest.skip("BLOCKED: thiếu dữ liệu vàng DS-03 mở rộng do chủ dự án gán nhãn")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["approved"] is True
    pairs = data["pairs"]
    assert len(pairs) >= 200
    assert {pair["match"] for pair in pairs} == {True, False}
    assert all(
        isinstance(pair["match"], bool) and pair["evidence"] and pair["reviewer"] for pair in pairs
    )
    assert all(pair["partition"] in {"calibration", "held_out"} for pair in pairs)
    assert all(
        pair["match"] == (pair["left_cluster_id"] == pair["right_cluster_id"]) for pair in pairs
    )

    def members(partition: str, suffix: str) -> set[str]:
        return {
            pair[f"{side}_{suffix}"]
            for pair in pairs
            if pair["partition"] == partition
            for side in ("left", "right")
        }

    calibration = members("calibration", "cluster_id")
    held_out = members("held_out", "cluster_id")
    assert calibration and held_out and calibration.isdisjoint(held_out)
    assert members("calibration", "id").isdisjoint(members("held_out", "id"))


@pytest.mark.quality
@pytest.mark.req("FR-08")
def test_semantic_gold_has_real_evidence_for_both_input_kinds() -> None:
    path = ROOT / "tests/data/semantic-enrichment-gold-v1.json"
    if not path.exists():
        pytest.skip("BLOCKED: thiếu dữ liệu vàng DS-04 do chủ dự án gán nhãn")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["approved"] is True
    assert len(data["documents"]) >= 30 and len(data["records"]) >= 30
    assert all(
        item["evidence"] and item["reviewer"]
        for kind in ("documents", "records")
        for item in data[kind]
    )


@pytest.mark.quality
@pytest.mark.req("FR-13")
def test_retrieval_gold_has_approved_questions_and_frozen_corpus() -> None:
    path = ROOT / "tests/data/retrieval-gold-v1.json"
    if not path.exists():
        pytest.skip("BLOCKED: thiếu dữ liệu vàng DS-05 do chủ dự án gán nhãn")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["approved"] is True
    assert data["snapshot"] and len(data["corpus_checksum"]) == 64 and data["model_profile"]
    assert len(data["queries"]) >= 26
    assert len({q["query_id"] for q in data["queries"]}) == len(data["queries"])
    assert all(q["query"].strip() and q["relevant_ids"] and q["reviewer"] for q in data["queries"])
