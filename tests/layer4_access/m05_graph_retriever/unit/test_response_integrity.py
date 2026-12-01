"""Malformed graph responses are rejected atomically."""

from dataclasses import replace

import pytest

from data_platform.layer4_access.m05_graph_retriever.application import (
    GraphReadOutcome,
    RetrieveGraph,
)
from data_platform.layer4_access.m05_graph_retriever.domain.execution import ResultStatus
from data_platform.layer4_access.m05_graph_retriever.domain.topology import GraphPath
from tests.layer4_access.support.graph_retriever_support import (
    FakeCancellation,
    FakeClock,
    FakePort,
    FakeTelemetry,
    execution,
    path,
)


@pytest.mark.unit
def test_wrong_anchor_and_over_limit_are_integrity_failures() -> None:
    original = path()
    wrong = GraphPath(tuple(reversed(original.nodes)), original.edges)
    port = FakePort((GraphReadOutcome("READY", paths=(wrong,)),))
    result = RetrieveGraph(port, FakeClock(), FakeCancellation(), FakeTelemetry()).execute(
        execution()
    )
    assert result.status is ResultStatus.INTEGRITY_MISMATCH
    assert not result.candidates

    limited = replace(execution().budget, limit=1)
    port = FakePort((GraphReadOutcome("READY", paths=(path(), path())),))
    result = RetrieveGraph(port, FakeClock(), FakeCancellation(), FakeTelemetry()).execute(
        replace(execution(), budget=limited)
    )
    assert result.status is ResultStatus.INTEGRITY_MISMATCH
