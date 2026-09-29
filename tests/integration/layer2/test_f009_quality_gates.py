"""Gold PASS_WITH_WARNINGS versus threshold FAIL."""

from __future__ import annotations

from dataclasses import replace
from json import loads

import pytest

from data_platform.layer2.contracts.errors import Layer2ErrorCode
from data_platform.layer2.domain.quality import load_quality_policy
from data_platform.layer2.domain.run_states import ProcessingRunStatus, StepRunStatus
from integration.layer2.memory_store import MemoryIntakeStore
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


def _normalized(store: MemoryIntakeStore) -> list[dict[str, object]]:
    artifact = next(row for row in store.artifacts if row["kind"] == "NORMALIZED_DATASET")
    payload = store.staging.read(artifact_id=artifact["artifact_id"])
    return [loads(line) for line in payload.decode("utf-8").splitlines() if line]


@pytest.mark.integration
def test_gold_dataset_pass_with_warnings() -> None:
    store = queued_intake_store()
    result = process_structured(store, gold_access()).execute(TENANT, next(iter(store.runs)))
    records = _normalized(store)
    quarantined = [row for row in records if row["quality_disposition"] == "QUARANTINED"]
    kept = [
        row
        for row in records
        if row["quality_disposition"] in {"ACCEPTED", "ACCEPTED_WITH_WARNINGS"}
    ]
    assert len(quarantined) == 1
    assert quarantined[0]["source_record_id"] == "9"
    assert "source_locator" in quarantined[0]
    assert len(kept) == 9
    assert result.dataset_disposition == "PASS_WITH_WARNINGS"
    assert result.status == ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert result.step_status == StepRunStatus.SUCCEEDED_WITH_WARNINGS.value
    assert store.quality_reports[0]["dataset_disposition"] == "PASS_WITH_WARNINGS"
    assert store.outbox_events
    assert store.outbox_events[0]["event_type"] == "layer2.structured_processing.completed"
    assert store.outbox_events[0]["payload"]["dataset_disposition"] != "FAIL"


@pytest.mark.integration
def test_quality_threshold_fail_blocks_completion() -> None:
    store = queued_intake_store()
    policy = replace(load_quality_policy(), max_quarantine_ratio=0.05)
    result = process_structured(store, gold_access(), quality_policy=policy).execute(
        TENANT, next(iter(store.runs))
    )
    assert result.dataset_disposition == "FAIL"
    assert result.status == ProcessingRunStatus.BLOCKED.value
    assert result.error_code == Layer2ErrorCode.L2_QUALITY_GATE_FAILED.value
    assert result.status != ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert store.quality_reports[0]["dataset_disposition"] == "FAIL"
    assert store.outbox_events == []
