"""Context, binding and policy gates produce zero dependency calls."""

from dataclasses import replace

import pytest

from data_platform.layer4_access.m05_graph_retriever.application import (
    GraphReadOutcome,
    RetrieveGraph,
)
from data_platform.layer4_access.m05_graph_retriever.domain.capabilities import ProofState
from data_platform.layer4_access.m05_graph_retriever.domain.execution import ResultStatus
from tests.layer4_access.support.graph_retriever_support import (
    FakeCancellation,
    FakeClock,
    FakePort,
    FakeTelemetry,
    execution,
    proofs,
)


def run(value: object, port: FakePort) -> object:
    return RetrieveGraph(port, FakeClock(), FakeCancellation(), FakeTelemetry()).execute(value)  # type: ignore[arg-type]


@pytest.mark.unit
def test_tenant_mismatch_is_zero_call() -> None:
    value = execution()
    auth = replace(value.authorization, organization_id="org-b")
    port = FakePort((GraphReadOutcome("READY"),))
    result = run(replace(value, authorization=auth), port)
    assert result.status is ResultStatus.TENANT_MISMATCH
    assert not port.requests


@pytest.mark.unit
def test_unsupported_policy_proof_is_zero_call() -> None:
    port = FakePort((GraphReadOutcome("READY"),))
    result = run(execution(filter_proofs=proofs(state=ProofState.UNPROVEN)), port)
    assert result.status is ResultStatus.POLICY_FILTER_UNSUPPORTED
    assert result.graph_call_count == 0
    assert not port.requests
