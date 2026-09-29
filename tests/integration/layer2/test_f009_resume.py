"""Crash after batch 2: resume from checkpoint without duplicating committed batches."""

from __future__ import annotations

import pytest

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.run_states import StepRunStatus
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


@pytest.mark.integration
def test_worker_crash_after_batch_2_resumes_without_duplicate() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    crashing = process_structured(store, access, halt_after_sequence=2)
    with pytest.raises(Layer2Error) as caught:
        crashing.execute(TENANT, run_id)
    assert caught.value.code == Layer2ErrorCode.L2_INTERNAL_ERROR.value
    assert [int(row["batch_sequence"]) for row in store.extracted_batches] == [1, 2]
    assert access.fetch_calls == 2
    step = next(row for row in store.steps if row["run_id"] == run_id)
    assert step["status"] == StepRunStatus.RUNNING.value

    resumed = process_structured(store, access).execute(TENANT, run_id)
    sequences = [int(row["batch_sequence"]) for row in store.extracted_batches]
    assert sequences == [1, 2, 3, 4]
    assert resumed.batch_count == 4
    assert resumed.step_status == StepRunStatus.SUCCEEDED_WITH_WARNINGS.value
    assert access.fetch_calls == 4
    checkpoint = next(iter(store.checkpoints.values()))
    assert int(checkpoint["last_batch_sequence"]) == 4
    assert checkpoint["cursor_value"] == "10"
    assert len(store.attempts) >= 2
