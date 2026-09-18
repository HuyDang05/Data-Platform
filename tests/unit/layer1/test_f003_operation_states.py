"""Expanded shared run-state rules required by F003."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")


def _queued() -> OperationRun:
    return OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(minutes=5),
        run_id=RUN_ID,
    )


@pytest.mark.unit
def test_starting_running_and_partial_success_form_a_valid_path() -> None:
    starting = _queued().begin_starting(now=NOW)
    running = starting.start(execution_token=RUN_ID, now=NOW)
    partial = running.partial({"result_type": "MCP_DISCOVERY", "complete": False}, now=NOW)

    assert starting.state is OperationState.STARTING
    assert running.state is OperationState.RUNNING
    assert partial.state is OperationState.PARTIAL_SUCCESS
    assert partial.terminal and partial.result_summary is not None


@pytest.mark.unit
def test_cancel_and_timeout_are_terminal_and_reject_late_success() -> None:
    running = _queued().start(execution_token=RUN_ID, now=NOW)
    cancelled = running.request_cancel(now=NOW).cancel(now=NOW)
    timed_out = running.timeout(now=NOW)

    assert cancelled.state is OperationState.CANCELLED and cancelled.terminal
    assert timed_out.state is OperationState.TIMED_OUT and timed_out.terminal
    with pytest.raises(ValueError, match="running operation"):
        cancelled.succeed({"complete": True}, now=NOW)
    with pytest.raises(ValueError, match="terminal operation"):
        timed_out.fail(code="INTERNAL_ERROR", message="late", retryable=False, now=NOW)


@pytest.mark.unit
def test_legacy_direct_queued_to_running_path_remains_valid() -> None:
    running = _queued().start(execution_token=RUN_ID, now=NOW)

    assert running.state is OperationState.RUNNING
    assert running.execution_attempt_count == 1
