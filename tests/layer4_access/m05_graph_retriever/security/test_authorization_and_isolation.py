"""Tenant/scope/policy denials are non-enumerating zero-call outcomes."""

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
)


@pytest.mark.security
def test_cross_tenant_and_unauthorized_scope_never_traverse() -> None:
    base = execution()
    cases = (
        replace(base, organization_id="org-b"),
        replace(base, authorization=replace(base.authorization, permitted_scope_keys=("other",))),
    )
    for value in cases:
        port = FakePort((GraphReadOutcome("READY"),))
        result = RetrieveGraph(port, FakeClock(), FakeCancellation(), FakeTelemetry()).execute(
            value
        )
        assert result.status in {ResultStatus.TENANT_MISMATCH, ResultStatus.DENIED}
        assert result.graph_call_count == 0
        assert not port.requests
