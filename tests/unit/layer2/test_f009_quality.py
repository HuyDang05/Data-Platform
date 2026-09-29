"""Quality rules, quarantine ratio, and dataset disposition."""

from __future__ import annotations

from dataclasses import replace

import pytest

from data_platform.layer2.domain.normalization import normalize_customer_record
from data_platform.layer2.domain.quality import evaluate_quality, load_quality_policy
from data_platform.layer2.infrastructure.intake.extraction_profile import load_extraction_profile
from unit.layer2.conftest_f008 import ASSET_ID, NOW, SOURCE_ID, TENANT
from unit.layer2.gold_customers_f009 import gold_customer_rows
from uuid import UUID

STEP = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
RUN = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


def _records() -> list[dict]:
    profile = load_extraction_profile()
    return [
        normalize_customer_record(
            row,
            tenant_id=TENANT,
            run_id=RUN,
            step_id=STEP,
            batch_sequence=1,
            source_id=SOURCE_ID,
            asset_id=ASSET_ID,
            asset_version=1,
            profile=profile,
            observed_at=NOW,
        )
        for row in gold_customer_rows()
    ]


@pytest.mark.unit
def test_gold_policy_quarantines_blank_name_and_warns_optional_invalid() -> None:
    policy = load_quality_policy()
    assert policy.max_quarantine_ratio == 0.2
    result = evaluate_quality(_records(), policy)
    by_id = {str(item["source_record_id"]): item for item in result.records}
    assert by_id["9"]["quality_disposition"] == "QUARANTINED"
    assert "required-name" in result.issue_counts_by_rule
    assert by_id["8"]["quality_disposition"] == "ACCEPTED_WITH_WARNINGS"
    assert result.quarantined_count == 1
    assert result.accepted_count + result.warning_count == 9
    assert result.dataset_disposition == "PASS_WITH_WARNINGS"


@pytest.mark.unit
def test_quarantine_ratio_above_threshold_fails_dataset() -> None:
    policy = load_quality_policy()
    records = _records()
    extras = [item for item in records if item["source_record_id"] in {"1", "2", "4"}]
    for record in extras:
        record["name"] = {"state": "INVALID", "value": None}
    result = evaluate_quality(records, policy)
    assert result.quarantined_count == 4
    assert result.quarantine_ratio > 0.2
    assert result.dataset_disposition == "FAIL"


@pytest.mark.unit
def test_stricter_policy_fails_gold_single_quarantine() -> None:
    policy = replace(load_quality_policy(), max_quarantine_ratio=0.05)
    result = evaluate_quality(_records(), policy)
    assert result.quarantined_count == 1
    assert result.dataset_disposition == "FAIL"
