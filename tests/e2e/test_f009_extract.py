"""E2E F009-AC-003-007 and AC-011-012: extract-only, no normalize."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.layer2.contracts.errors import Layer2ErrorCode
from data_platform.layer2.contracts.v1.structured_task import Layer2StructuredProcessingTaskV1
from data_platform.layer2.domain.run_states import ProcessingRunStatus, StepRunStatus
from data_platform.layer2.infrastructure.postgres.controlled_access import (
    GOLD_SCHEMA,
    MemoryControlledAccess,
)
from data_platform.layer2.workers.structured_processing_task import StructuredProcessingHandler
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store
from unit.layer2.gold_customers_f009 import gold_customer_rows
from unit.layer2.test_f009_outbox_dispatch import RecordingPublisher


def _handler(
    store: MemoryIntakeStore, access: MemoryControlledAccess
) -> StructuredProcessingHandler:
    return StructuredProcessingHandler(process_structured(store, access))


def _task_payload(store: MemoryIntakeStore) -> dict[str, object]:
    run_id = next(iter(store.runs))
    publisher = RecordingPublisher()
    DispatchLayer2Outbox(store, publisher, FixedClock(NOW)).execute(TENANT, run_id)
    dumped = publisher.sent[0].model_dump(mode="json")
    return dumped


@pytest.mark.e2e
def test_ac003_approved_customer_uses_layer2_binding() -> None:
    store = queued_intake_store()
    access = gold_access()
    payload = _task_payload(store)
    outcome = _handler(store, access).execute(payload)

    assert outcome["status"] == ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert store.access_attempts[0]["binding_id"] == "binding-f009-crm-customer-v1"
    assert store.access_attempts[0]["outcome"] == "ALLOWED"
    assert all("audit_log" not in sql for sql in access.sql_log)
    assert all('"public"."customer"' in sql for sql in access.sql_log)


@pytest.mark.e2e
def test_ac004_denied_audit_log_before_query() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    store.snapshots[run_id]["raw_reference"] = "postgresql://host/db/public.audit_log"
    payload = _task_payload(store)
    outcome = _handler(store, access).execute(payload)

    assert outcome["status"] == ProcessingRunStatus.BLOCKED.value
    assert outcome["error_code"] == Layer2ErrorCode.L2_SOURCE_NOT_ALLOWED.value
    assert access.fetch_calls == 0
    assert access.sql_log == []


@pytest.mark.e2e
def test_ac005_extract_does_not_mutate_source() -> None:
    store = queued_intake_store()
    access = gold_access()
    _handler(store, access).execute(_task_payload(store))

    assert access.dml_calls == 0
    joined = " ".join(access.sql_log).upper()
    assert "INSERT" not in joined
    assert "UPDATE" not in joined
    assert "DELETE" not in joined
    assert "DROP" not in joined
    assert "ALTER" not in joined


@pytest.mark.e2e
def test_ac006_ten_rows_yield_four_keyset_batches() -> None:
    store = queued_intake_store()
    access = gold_access()
    outcome = _handler(store, access).execute(_task_payload(store))

    assert outcome["batch_count"] == 4
    assert [row["record_count"] for row in store.extracted_batches] == [3, 3, 3, 1]
    assert all("OFFSET" not in sql.upper() for sql in access.sql_log)
    assert outcome["step_status"] == StepRunStatus.SUCCEEDED_WITH_WARNINGS.value
    assert store.runs[next(iter(store.runs))]["status"] != "SUCCEEDED"


@pytest.mark.e2e
def test_ac007_projection_is_minimized() -> None:
    store = queued_intake_store()
    access = gold_access()
    _handler(store, access).execute(_task_payload(store))

    assert all("SELECT *" not in sql.upper() for sql in access.sql_log)
    expected = 'SELECT "id", "name", "email", "profile", "created_at" FROM "public"."customer"'
    assert all(sql.startswith(expected) for sql in access.sql_log)


@pytest.mark.e2e
def test_ac011_schema_drift_blocks_without_fetch() -> None:
    store = queued_intake_store()
    schema = dict(GOLD_SCHEMA)
    del schema["name"]
    access = gold_access(schema_columns=schema)
    outcome = _handler(store, access).execute(_task_payload(store))

    assert outcome["status"] == ProcessingRunStatus.BLOCKED.value
    assert outcome["error_code"] == Layer2ErrorCode.L2_SCHEMA_DRIFT.value
    assert access.fetch_calls == 0


@pytest.mark.e2e
def test_ac012_optional_column_is_not_read() -> None:
    store = queued_intake_store()
    schema = dict(GOLD_SCHEMA)
    schema["loyalty_tier"] = "text"
    access = gold_access(schema_columns=schema)
    access._rows = gold_customer_rows(extra={"loyalty_tier": "gold"})
    outcome = _handler(store, access).execute(_task_payload(store))

    assert outcome["status"] == ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert all("loyalty_tier" not in sql for sql in access.sql_log)
    assert all("gold" not in str(batch) for batch in store.extracted_batches)


@pytest.mark.e2e
def test_worker_loads_db_state_and_ignores_task_command_identity() -> None:
    store = queued_intake_store()
    access = gold_access()
    payload = _task_payload(store)
    original_command = payload["command_id"]
    payload["command_id"] = str(uuid4())
    Layer2StructuredProcessingTaskV1.model_validate(payload)
    outcome = _handler(store, access).execute(payload)

    assert original_command != payload["command_id"]
    assert outcome["batch_count"] == 4
    assert outcome["run_id"] == str(next(iter(store.runs)))
