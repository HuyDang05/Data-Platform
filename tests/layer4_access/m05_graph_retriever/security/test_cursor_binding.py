"""Initial V1 rejects cursors unless full-context signing is proven."""

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m05_graph_retriever.public.v1 import GraphExecutionRequestV1
from tests.layer4_access.support.graph_retriever_support import public_request_data


@pytest.mark.security
@pytest.mark.parametrize("cursor", ["tampered", "cross-principal", "cross-policy", "path-cursor"])
def test_disabled_cursor_profile_rejects_every_cursor(cursor: str) -> None:
    payload = public_request_data()
    payload["budget"]["cursor"] = cursor
    with pytest.raises(ValidationError):
        GraphExecutionRequestV1.model_validate(payload)
