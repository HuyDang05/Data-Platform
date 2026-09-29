"""10 gold customer rows, batch size 3, four keyset batches."""

from __future__ import annotations

import pytest

from data_platform.layer2.domain.run_states import ProcessingRunStatus, StepRunStatus
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


@pytest.mark.integration
def test_valid_customer_batches_use_keyset_of_four() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    result = process_structured(store, access).execute(TENANT, run_id)

    assert result.status == ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert result.step_status == StepRunStatus.SUCCEEDED_WITH_WARNINGS.value
    assert result.batch_count == 4
    assert result.error_code is None
    counts = [int(row["record_count"]) for row in store.extracted_batches]
    assert counts == [3, 3, 3, 1]
    sequences = [int(row["batch_sequence"]) for row in store.extracted_batches]
    assert sequences == [1, 2, 3, 4]
    assert [row["cursor_end"] for row in store.extracted_batches] == ["3", "6", "9", "10"]
    markers = {row["source_snapshot_marker"] for row in store.extracted_batches}
    assert markers == {"fake-snapshot-1"}
    for batch in store.extracted_batches:
        assert "rows" not in batch
        assert "payload" not in batch
        assert "Clean Customer" not in str(batch)
    assert access.fetch_calls == 4
    assert access.dml_calls == 0
    assert all("OFFSET" not in sql.upper() for sql in access.sql_log)
    assert all("SELECT *" not in sql.upper() for sql in access.sql_log)
    assert store.runs[run_id]["status"] != "SUCCEEDED"
    assert store.access_attempts[0]["outcome"] == "ALLOWED"
    assert store.access_attempts[0]["binding_id"] == "binding-f009-crm-customer-v1"
