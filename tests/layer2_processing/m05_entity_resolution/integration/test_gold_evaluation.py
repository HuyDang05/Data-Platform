import json
from pathlib import Path

import pytest

from data_platform.layer2_processing.m05_entity_resolution.domain import digest
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.gold_evaluator import (
    DeterministicGoldEvaluator,
)


def test_gold_split_must_not_leak_clusters() -> None:
    evaluator = DeterministicGoldEvaluator()
    report = evaluator.evaluate(
        {"cal"}, {"hold"}, {("a", "b")}, {("a", "c")}, {("a", "b")}, {("a", "b")}
    )
    assert report.tp == 1 and report.fp == 0
    with pytest.raises(ValueError):
        evaluator.evaluate({"same"}, {"same"}, set(), set(), set(), set())


def test_curated_thesis_fixture_is_cluster_disjoint_and_checksum_bound() -> None:
    payload = json.loads(
        Path("tests/layer2_processing/fixtures/gold/entity-resolution-gold-v1.json").read_text(
            encoding="utf-8"
        )
    )
    calibration, held_out = payload["partitions"]
    calibration_ids = {item["cluster_id"] for item in calibration["clusters"]}
    held_out_ids = {item["cluster_id"] for item in held_out["clusters"]}

    assert calibration_ids.isdisjoint(held_out_ids)
    assert {item["entity_type"] for item in calibration["clusters"]} == {
        "CUSTOMER",
        "ORDER",
        "TICKET_COMPLAINT",
        "DOCUMENT_MENTION",
    }
    assert payload["fixture_checksum"] == digest("gold-fixture-labels", payload["partitions"])
    assert payload["expected_default_decision"] == "REVIEW_ONLY"
