"""E2E F009-AC-008 / AC-009 / AC-019: checkpoint resume, redelivery, staging retry."""

from __future__ import annotations

import pytest

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.run_states import StepRunStatus
from data_platform.layer2.infrastructure.staging.memory import MemoryArtifactStaging
from data_platform.layer2.workers.structured_processing_task import StructuredProcessingHandler
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


@pytest.mark.e2e
def test_ac008_resume_after_checkpoint_does_not_recommit_prefix() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    with pytest.raises(Layer2Error):
        process_structured(store, access, halt_after_sequence=2).execute(TENANT, run_id)
    first_ids = [row["batch_id"] for row in store.extracted_batches]
    outcome = StructuredProcessingHandler(process_structured(store, access)).execute(
        {
            "schema_version": "1.0",
            "producer": "data-platform-api",
            "operation": "structured_processing",
            "tenant_id": TENANT,
            "run_id": str(run_id),
            "command_id": str(run_id),
            "correlation_id": str(store.runs[run_id]["correlation_id"]),
            "route": "STRUCTURED_EXTRACTION",
            "published_at": "2026-09-28T08:00:00+00:00",
        }
    )
    assert outcome["batch_count"] == 4
    assert [row["batch_id"] for row in store.extracted_batches][:2] == first_ids
    assert [int(row["batch_sequence"]) for row in store.extracted_batches] == [1, 2, 3, 4]


@pytest.mark.e2e
def test_ac009_redelivery_after_completion_is_effective_noop() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    handler = StructuredProcessingHandler(process_structured(store, access))
    payload = {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "operation": "structured_processing",
        "tenant_id": TENANT,
        "run_id": str(run_id),
        "command_id": str(run_id),
        "correlation_id": str(store.runs[run_id]["correlation_id"]),
        "route": "STRUCTURED_EXTRACTION",
        "published_at": "2026-09-28T08:00:00+00:00",
    }
    first = handler.execute(payload)
    fetches = access.fetch_calls
    second = handler.execute(payload)
    assert first["step_status"] == StepRunStatus.SUCCEEDED_WITH_WARNINGS.value
    assert second["batch_count"] == first["batch_count"] == 4
    assert access.fetch_calls == fetches


@pytest.mark.e2e
def test_ac019_artifact_store_transient_failure_retries_once() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    staging = MemoryArtifactStaging(remaining_failures=1)
    with pytest.raises(Layer2Error) as caught:
        process_structured(store, access, staging=staging).execute(TENANT, run_id)
    assert caught.value.code == Layer2ErrorCode.L2_ARTIFACT_WRITE_FAILED.value
    result = process_structured(store, access, staging=staging).execute(TENANT, run_id)
    assert result.batch_count == 4
    assert len(store.artifacts) == 7
    assert all(row["state"] == "COMMITTED" for row in store.artifacts)
    assert staging.write_calls == 8
