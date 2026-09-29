"""Redelivery after extract completion does not query the source again."""

from __future__ import annotations

import pytest

from data_platform.layer2.domain.run_states import StepRunStatus
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


@pytest.mark.integration
def test_redelivery_after_completion_skips_source() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    first = process_structured(store, access).execute(TENANT, run_id)
    fetches = access.fetch_calls
    inspects = access.inspect_calls
    batch_ids = [row["batch_id"] for row in store.extracted_batches]
    artifact_ids = [row["artifact_id"] for row in store.artifacts]

    second = process_structured(store, access).execute(TENANT, run_id)

    assert first.step_status == StepRunStatus.SUCCEEDED_WITH_WARNINGS.value
    assert second.step_status == StepRunStatus.SUCCEEDED_WITH_WARNINGS.value
    assert second.batch_count == 4
    assert access.fetch_calls == fetches
    assert access.inspect_calls == inspects
    assert [row["batch_id"] for row in store.extracted_batches] == batch_ids
    assert [row["artifact_id"] for row in store.artifacts] == artifact_ids
