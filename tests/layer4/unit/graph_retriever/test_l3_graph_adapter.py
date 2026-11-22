"""Exact public L3-M03 request translation and response mapping."""

import pytest
from tests.layer4.graph_retriever_support import authorization, binding, directive

from data_platform.layer4.graph_retriever.adapters.l3_graph import to_l3_request
from data_platform.layer4.graph_retriever.application import GraphReadRequest


@pytest.mark.unit
def test_current_request_uses_exact_head_token_and_bounds() -> None:
    value = GraphReadRequest(
        "org-a", "corr", authorization(), binding(), directive(), 3, 10, None, 1000
    )
    mapped = to_l3_request(value)
    assert mapped.selector.current_token == binding().head_token
    assert mapped.query == "PATH"
    assert mapped.max_depth == 3


@pytest.mark.unit
def test_non_digest_current_token_is_not_guessed() -> None:
    invalid = binding()
    object.__setattr__(invalid, "head_token", "opaque")
    value = GraphReadRequest(
        "org-a", "corr", authorization(), invalid, directive(), 1, 1, None, 100
    )
    with pytest.raises(ValueError, match="head_token"):
        to_l3_request(value)
