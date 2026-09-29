"""denied-audit-log blocks before any source query."""

from __future__ import annotations

import pytest

from data_platform.layer2.contracts.errors import Layer2ErrorCode
from data_platform.layer2.domain.run_states import ProcessingRunStatus, StepRunStatus
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


@pytest.mark.integration
def test_denied_audit_log_blocks_before_query() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    store.snapshots[run_id]["raw_reference"] = "postgresql://crm-db:5432/crm_dev/public.audit_log"
    result = process_structured(store, access).execute(TENANT, run_id)

    assert result.status == ProcessingRunStatus.BLOCKED.value
    assert result.step_status == StepRunStatus.BLOCKED.value
    assert result.error_code == Layer2ErrorCode.L2_SOURCE_NOT_ALLOWED.value
    assert result.batch_count == 0
    assert access.fetch_calls == 0
    assert access.inspect_calls == 0
    assert access.sql_log == []
    assert store.extracted_batches == []
    assert store.access_attempts[0]["outcome"] == "DENIED"
    assert store.access_attempts[0]["error_code"] == Layer2ErrorCode.L2_SOURCE_NOT_ALLOWED.value
    assert store.runs[run_id]["current_phase"] == "PREFLIGHT"
