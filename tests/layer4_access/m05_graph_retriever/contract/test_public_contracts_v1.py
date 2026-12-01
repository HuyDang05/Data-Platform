"""Coherence tests for the DRAFT M05 public result contract."""

import json

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m05_graph_retriever.public.v1 import (
    GraphExecutionRequestV1,
    GraphRetrievalResultV1,
)
from tests.layer4_access.support.graph_retriever_support import EXAMPLES, public_request_data


@pytest.mark.contract
def test_current_neighbors_and_reverse_path_examples_are_strict() -> None:
    request = GraphExecutionRequestV1.model_validate(public_request_data())
    reverse = GraphRetrievalResultV1.model_validate_json(
        (EXAMPLES / "reverse-path-success-v1.json").read_text()
    )
    assert request.directive.query_family == "NEIGHBORS"
    assert reverse.candidates[0].edges[0].traversal_orientation == "REVERSE"
    assert reverse.candidates[0].edges[0].source_type == "TICKET_COMPLAINT"


@pytest.mark.contract
def test_filter_gap_is_zero_call_and_edge_gap_is_honest() -> None:
    unsupported = GraphRetrievalResultV1.model_validate_json(
        (EXAMPLES / "filter-unsupported-v1.json").read_text()
    )
    edge_gap = GraphRetrievalResultV1.model_validate_json(
        (EXAMPLES / "edge-evidence-gap-v1.json").read_text()
    )
    assert unsupported.graph_call_count == 0
    assert unsupported.outcome.producer_status == "NOT_CALLED"
    assert edge_gap.status == "EVIDENCE_GAP"
    assert edge_gap.error is not None


@pytest.mark.contract
def test_cursor_is_rejected_when_profile_is_disabled() -> None:
    payload = public_request_data()
    payload["budget"]["cursor"] = "unsigned"
    with pytest.raises(ValidationError, match="signed full-context"):
        GraphExecutionRequestV1.model_validate(payload)


@pytest.mark.contract
def test_failure_cannot_carry_candidates() -> None:
    payload = json.loads((EXAMPLES / "reverse-path-success-v1.json").read_text())
    payload["status"] = "FAILED"
    with pytest.raises(ValidationError):
        GraphRetrievalResultV1.model_validate(payload)
