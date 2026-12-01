"""Local fake-port candidate proves bounded behavior, not real graph readiness."""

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


@pytest.mark.integration
def test_local_path_candidate_preserves_identity_direction_and_evidence_gap() -> None:
    port = FakePort((GraphReadOutcome("READY", paths=(path(),)),))
    result = RetrieveGraph(port, FakeClock(), FakeCancellation(), FakeTelemetry()).execute(
        execution()
    )
    assert result.status is ResultStatus.SUCCEEDED
    candidate = result.candidates[0]
    assert candidate.nodes[0].stable_id == "customer-1"
    assert candidate.edges[0].edge.relation_id == "relation-1"
    assert candidate.edges[0].traversal_orientation.value == "FORWARD"
    assert candidate.evidence_completeness.value == "EDGE_POINTER_MISSING"
