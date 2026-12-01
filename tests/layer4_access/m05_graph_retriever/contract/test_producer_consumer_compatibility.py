"""Fail-closed tests for missing producer semantics."""

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m05_graph_retriever.infrastructure.m02_plan import (
    graph_directive_from_mapping,
)
from data_platform.layer4_access.m05_graph_retriever.public.v1 import GraphExecutionRequestV1
from tests.layer4_access.support.graph_retriever_support import public_request_data


@pytest.mark.contract
@pytest.mark.parametrize("field", ["query_family", "entity_types", "relation_types", "direction"])
def test_missing_graph_directive_semantics_are_rejected(field: str) -> None:
    payload = public_request_data()
    del payload["directive"][field]
    with pytest.raises(ValidationError):
        GraphExecutionRequestV1.model_validate(payload)


@pytest.mark.contract
def test_unaccepted_m02_contract_is_not_executable() -> None:
    with pytest.raises(RuntimeError, match="not accepted"):
        graph_directive_from_mapping(public_request_data()["directive"])


@pytest.mark.contract
def test_unproven_current_binding_and_missing_pinned_reason_fail() -> None:
    current = public_request_data()
    current["capability"]["binding_proof"] = "UNPROVEN"
    assert GraphExecutionRequestV1.model_validate(current).capability.binding_proof == "UNPROVEN"
    pinned = public_request_data()
    pinned["binding"] = {
        "mode": "PINNED_MANIFEST",
        "binding_ref": "binding-history",
        "organization_id": "org-a",
        "scope_key": "support",
        "manifest_id": "manifest-1",
        "manifest_version": 1,
        "manifest_checksum": "1" * 64,
        "history_permission": {"id": "history", "version": "1", "checksum": "2" * 64},
    }
    with pytest.raises(ValidationError):
        GraphExecutionRequestV1.model_validate(pinned)
