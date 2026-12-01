"""Happy path, no-match and producer status fidelity."""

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


def service(port: FakePort) -> RetrieveGraph:
    return RetrieveGraph(port, FakeClock(), FakeCancellation(), FakeTelemetry())


@pytest.mark.unit
def test_exact_one_call_path_success_and_evidence_gap_warning() -> None:
    port = FakePort((GraphReadOutcome("READY", paths=(path(),)),))
    result = service(port).execute(execution())
    assert result.status is ResultStatus.SUCCEEDED
    assert result.graph_call_count == 1
    assert result.warning_codes == ("L4-M05-EDGE-EVIDENCE-GAP",)
    assert len(port.requests) == 1


@pytest.mark.unit
def test_ready_empty_is_no_match_and_denied_stays_denied() -> None:
    no_match = service(FakePort((GraphReadOutcome("READY"),))).execute(execution())
    denied = service(FakePort((GraphReadOutcome("DENIED"),))).execute(execution())
    assert no_match.status is ResultStatus.NO_MATCH
    assert denied.status is ResultStatus.DENIED
    assert denied.producer_status == "DENIED"
