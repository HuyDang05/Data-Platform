"""Schema-level invariants for foundation persistence mappings."""

from __future__ import annotations

from typing import cast

import pytest
from sqlalchemy import CheckConstraint, Table, UniqueConstraint

from data_platform.foundation.infrastructure.db.models import AuditEvent, SmokeRun
from data_platform.foundation.infrastructure.db.session import PLATFORM_SCHEMA


@pytest.mark.unit
def test_smoke_run_mapping_uses_owned_schema_and_required_fields() -> None:
    table = cast(Table, SmokeRun.__table__)

    assert table.schema == PLATFORM_SCHEMA
    assert table.name == "smoke_runs"
    assert {
        "environment_id",
        "tenant_id",
        "actor_id",
        "idempotency_key",
        "request_fingerprint",
        "state",
        "dispatch_state",
        "deadline_at",
        "row_version",
    }.issubset(table.columns.keys())
    assert all(not column.nullable for column in table.primary_key.columns)


@pytest.mark.unit
def test_smoke_run_has_scoped_idempotency_and_lookup_indexes() -> None:
    table = cast(Table, SmokeRun.__table__)
    unique_columns = {
        tuple(column.name for column in constraint.columns)
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    indexes = {
        str(index.name): tuple(column.name for column in index.columns) for index in table.indexes
    }

    assert ("environment_id", "tenant_id", "actor_id", "idempotency_key") in unique_columns
    assert indexes["ix_smoke_runs_scoped_lookup"] == (
        "environment_id",
        "tenant_id",
        "id",
        "state",
    )
    assert indexes["ix_smoke_runs_reconciliation"] == ("state", "deadline_at")


@pytest.mark.unit
def test_smoke_run_has_terminal_state_and_counter_constraints() -> None:
    table = cast(Table, SmokeRun.__table__)
    constraints = {
        constraint.name
        for constraint in table.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert {
        "ck_smoke_runs_states",
        "ck_smoke_runs_counters",
        "ck_smoke_runs_deadline",
        "ck_smoke_runs_result_consistency",
        "ck_smoke_runs_failure_consistency",
        "ck_smoke_runs_active_consistency",
        "ck_smoke_runs_running_consistency",
    }.issubset(constraints)


@pytest.mark.unit
def test_audit_event_is_append_only_shape_without_payload_or_secret_columns() -> None:
    table = cast(Table, AuditEvent.__table__)

    assert table.schema == PLATFORM_SCHEMA
    assert table.name == "audit_events"
    assert {"actor_id", "action", "result", "correlation_id", "occurred_at"}.issubset(
        table.columns.keys()
    )
    assert not ({"payload", "headers", "token", "password", "dsn"} & set(table.columns.keys()))
