"""Schema drift blocks; optional extra columns are ignored."""

from __future__ import annotations

import pytest

from data_platform.layer2.contracts.errors import Layer2ErrorCode
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from data_platform.layer2.infrastructure.postgres.controlled_access import GOLD_SCHEMA
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store
from unit.layer2.gold_customers_f009 import gold_customer_rows


@pytest.mark.integration
def test_required_column_missing_is_schema_drift() -> None:
    store = queued_intake_store()
    schema = dict(GOLD_SCHEMA)
    del schema["email"]
    access = gold_access(schema_columns=schema)
    result = process_structured(store, access).execute(TENANT, next(iter(store.runs)))

    assert result.status == ProcessingRunStatus.BLOCKED.value
    assert result.error_code == Layer2ErrorCode.L2_SCHEMA_DRIFT.value
    assert access.fetch_calls == 0
    assert access.inspect_calls == 1
    assert store.extracted_batches == []


@pytest.mark.integration
def test_incompatible_column_type_is_schema_drift() -> None:
    store = queued_intake_store()
    schema = dict(GOLD_SCHEMA)
    schema["id"] = "text"
    access = gold_access(schema_columns=schema)
    result = process_structured(store, access).execute(TENANT, next(iter(store.runs)))

    assert result.status == ProcessingRunStatus.BLOCKED.value
    assert result.error_code == Layer2ErrorCode.L2_SCHEMA_DRIFT.value
    assert access.fetch_calls == 0


@pytest.mark.integration
def test_optional_column_added_is_ignored() -> None:
    store = queued_intake_store()
    schema = dict(GOLD_SCHEMA)
    schema["notes"] = "text"
    access = gold_access(
        schema_columns=schema,
    )
    access._rows = gold_customer_rows(extra={"notes": "should-not-be-read"})
    result = process_structured(store, access).execute(TENANT, next(iter(store.runs)))

    assert result.status == ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert result.batch_count == 4
    assert all("notes" not in sql for sql in access.sql_log)
    assert all('"id", "name", "email", "profile", "created_at"' in sql for sql in access.sql_log)
    for batch in store.extracted_batches:
        assert "should-not-be-read" not in str(batch)
        assert "notes" not in batch
