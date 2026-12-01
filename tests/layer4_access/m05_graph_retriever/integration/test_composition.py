"""Composition remains disabled until every producer capability is explicitly accepted."""

import pytest

from data_platform.layer4_access.m05_graph_retriever.application import GraphReadOutcome
from data_platform.layer4_access.m05_graph_retriever.composition import build_graph_retriever
from data_platform.layer4_access.m05_graph_retriever.public.v1 import GraphExecutionRequestV1
from tests.layer4_access.support.graph_retriever_support import FakePort, public_request_data


@pytest.mark.integration
def test_default_composition_is_not_ready_and_zero_call() -> None:
    port = FakePort((GraphReadOutcome("READY"),))
    result = build_graph_retriever(port=port).retrieve(
        GraphExecutionRequestV1.model_validate(public_request_data())
    )
    assert result.status == "NOT_READY"
    assert result.graph_call_count == 0
    assert not port.requests


@pytest.mark.integration
def test_all_acceptance_flags_enable_one_injected_call() -> None:
    port = FakePort((GraphReadOutcome("READY"),))
    payload = public_request_data()
    payload["filter_proofs"].append(
        {
            "dimension": "PURPOSE",
            "state": "SUPPORTED_PRE_TRAVERSAL",
            "producer_contract_checksum": "5" * 64,
        }
    )
    facade = build_graph_retriever(
        port=port,
        accepted_m02_directive=True,
        accepted_m08_filter_contract=True,
        accepted_l3_graph_contract=True,
    )
    result = facade.retrieve(GraphExecutionRequestV1.model_validate(payload))
    assert result.status == "NO_MATCH"
    assert result.graph_call_count == 1
    assert len(port.requests) == 1
