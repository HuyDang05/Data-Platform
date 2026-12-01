"""Original deadline, cancellation and bounded retry semantics."""

from dataclasses import replace

import pytest

from data_platform.layer4_access.m05_graph_retriever.application import (
    GraphReadOutcome,
    RetrieveGraph,
)
from data_platform.layer4_access.m05_graph_retriever.domain.execution import ResultStatus
from tests.layer4_access.support.graph_retriever_support import (
    FakeCancellation,
    FakeClock,
    FakePort,
    FakeTelemetry,
    execution,
    path,
)


@pytest.mark.unit
def test_retryable_unavailable_retries_within_original_budget() -> None:
    port = FakePort(
        (
            GraphReadOutcome("UNAVAILABLE", retryable=True),
            GraphReadOutcome("READY", paths=(path(),)),
        )
    )
    budget = replace(execution().budget, max_transient_retries=1)
    result = RetrieveGraph(port, FakeClock(), FakeCancellation(), FakeTelemetry()).execute(
        replace(execution(), budget=budget)
    )
    assert result.status is ResultStatus.SUCCEEDED
    assert result.attempt_count == result.graph_call_count == 2


@pytest.mark.unit
def test_cancelled_and_expired_before_work_are_zero_call() -> None:
    port = FakePort((GraphReadOutcome("READY"),))
    cancelled = RetrieveGraph(
        port, FakeClock(), FakeCancellation((True,)), FakeTelemetry()
    ).execute(execution())
    assert cancelled.status is ResultStatus.CANCELLED
    assert not port.requests
    expired_port = FakePort((GraphReadOutcome("READY"),))
    expired = RetrieveGraph(
        expired_port, FakeClock((0, 5000)), FakeCancellation(), FakeTelemetry()
    ).execute(execution())
    assert expired.status is ResultStatus.DEADLINE_EXCEEDED
    assert not expired_port.requests
