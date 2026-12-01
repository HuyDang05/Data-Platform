import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.read import GraphReadRequestV1

SHA = "a" * 64


def _base() -> dict[str, object]:
    return {
        "query": "PATH",
        "organization_id": "org-1",
        "authorization": {
            "principal_id": "user-1",
            "roles": ["GRAPH_READ"],
            "purpose_code": "support",
            "policy_version": "1",
        },
        "selector": {"mode": "CURRENT", "scope_key": "scope-1", "current_token": SHA},
        "anchor_stable_id": "customer-1",
        "target_stable_id": "order-1",
    }


@pytest.mark.contract
def test_graph_read_bounds_and_query_shape() -> None:
    assert GraphReadRequestV1.model_validate(_base()).max_depth == 1
    for field, value in (("max_depth", 4), ("limit", 101), ("timeout_ms", 5001)):
        payload = _base()
        payload[field] = value
        with pytest.raises(ValidationError):
            GraphReadRequestV1.model_validate(payload)
    payload = _base()
    payload["target_stable_id"] = None
    with pytest.raises(ValidationError):
        GraphReadRequestV1.model_validate(payload)
