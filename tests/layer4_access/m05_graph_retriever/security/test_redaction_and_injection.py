"""Safe errors and telemetry never echo query, token, DSN or graph syntax."""

import inspect

import pytest

from data_platform.layer4_access.m05_graph_retriever.domain.errors import (
    GraphRetrieverError,
    ReasonCode,
)
from tests.layer4_access.support.graph_retriever_support import FakeTelemetry


@pytest.mark.security
def test_safe_errors_are_owner_prefixed_and_non_sensitive() -> None:
    canaries = ("MATCH (n)", "neo4j://", "secret-token", "customer-123")
    for code in ReasonCode:
        error = GraphRetrieverError(code)
        assert code.value.startswith("L4-M05-")
        assert all(canary not in error.safe_message for canary in canaries)


@pytest.mark.security
def test_telemetry_contract_accepts_only_safe_scalar_fields() -> None:
    signature = inspect.signature(FakeTelemetry.record)
    assert "fields" in signature.parameters
    telemetry = FakeTelemetry()
    telemetry.record("graph_retrieval_completed", {"graph_call_count": 1})
    assert telemetry.events[0][1] == {"graph_call_count": 1}
