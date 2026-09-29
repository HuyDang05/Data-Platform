"""E2E F009-AC-016 / AC-017 / AC-020: quarantine, fail gate, ready-for-resolution."""

from __future__ import annotations

from dataclasses import replace
from json import loads

import pytest

from data_platform.layer2.contracts.errors import Layer2ErrorCode
from data_platform.layer2.domain.quality import evaluate_quality, load_quality_policy
from data_platform.layer2.domain.run_states import ProcessingRunStatus, StepRunStatus
from integration.layer2.memory_store import MemoryIntakeStore
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store
from unit.layer2.gold_customers_f009 import gold_customer_rows


def _records(store: MemoryIntakeStore) -> list[dict[str, object]]:
    artifact = next(row for row in store.artifacts if row["kind"] == "NORMALIZED_DATASET")
    payload = store.staging.read(artifact_id=artifact["artifact_id"])
    return [loads(line) for line in payload.decode("utf-8").splitlines() if line]


@pytest.mark.e2e
def test_ac016_blank_name_is_quarantined_others_kept() -> None:
    store = queued_intake_store()
    process_structured(store, gold_access()).execute(TENANT, next(iter(store.runs)))
    records = _records(store)
    by_id = {str(row["source_record_id"]): row for row in records}
    assert by_id["9"]["quality_disposition"] == "QUARANTINED"
    assert "public.customer#id=9" in str(by_id["9"]["source_locator"])
    quarantined_artifact = next(row for row in store.artifacts if row["kind"] == "QUARANTINE")
    assert quarantined_artifact["record_count"] == 1
    kept = [
        row
        for row in records
        if row["quality_disposition"] in {"ACCEPTED", "ACCEPTED_WITH_WARNINGS"}
    ]
    assert len(kept) == 9
    assert "9" not in {str(row["source_record_id"]) for row in kept}


@pytest.mark.e2e
def test_ac017_ratio_over_threshold_fails_without_completed_event() -> None:
    policy = load_quality_policy()
    records = []
    from uuid import UUID

    from data_platform.layer2.domain.normalization import normalize_customer_record
    from data_platform.layer2.infrastructure.intake.extraction_profile import (
        load_extraction_profile,
    )
    from unit.layer2.conftest_f008 import ASSET_ID, NOW, SOURCE_ID

    profile = load_extraction_profile()
    for row in gold_customer_rows():
        records.append(
            normalize_customer_record(
                row,
                tenant_id=TENANT,
                run_id=UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"),
                step_id=UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd"),
                batch_sequence=1,
                source_id=SOURCE_ID,
                asset_id=ASSET_ID,
                asset_version=1,
                profile=profile,
                observed_at=NOW,
            )
        )
    for record in records[:3]:
        record["name"] = {"state": "INVALID", "value": None}
    evaluation = evaluate_quality(records, policy)
    assert evaluation.quarantine_ratio > 0.2
    assert evaluation.dataset_disposition == "FAIL"

    store = queued_intake_store()
    strict = replace(policy, max_quarantine_ratio=0.05)
    result = process_structured(store, gold_access(), quality_policy=strict).execute(
        TENANT, next(iter(store.runs))
    )
    assert result.dataset_disposition == "FAIL"
    assert result.status != ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert result.error_code == Layer2ErrorCode.L2_QUALITY_GATE_FAILED.value
    assert store.outbox_events == []


@pytest.mark.e2e
def test_ac020_success_is_ready_for_entity_resolution_not_succeeded() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    result = process_structured(store, gold_access()).execute(TENANT, run_id)
    assert result.status == ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert result.status != "SUCCEEDED"
    assert store.runs[run_id]["status"] != "SUCCEEDED"
    assert result.step_status == StepRunStatus.SUCCEEDED_WITH_WARNINGS.value
    assert result.dataset_disposition == "PASS_WITH_WARNINGS"
    assert store.outbox_events[0]["payload"]["dataset_disposition"] == "PASS_WITH_WARNINGS"
