"""Exact public L3-M03 request translation and response mapping."""

import pytest
from tests.layer4.graph_retriever_support import authorization, binding, directive

from data_platform.layer4.graph_retriever.adapters.l3_graph import to_l3_request
from data_platform.layer4.graph_retriever.application import GraphReadRequest


@pytest.mark.unit
def test_current_request_uses_the_manifest_checksum_token_and_bounds() -> None:
    value = GraphReadRequest(
        "org-a", "corr", authorization(), binding(), directive(), 3, 10, None, 1000
    )
    mapped = to_l3_request(value)
    # L3-M03 binds CURRENT reads to the manifest checksum, never the opaque M04 head token.
    assert mapped.selector.current_token == binding().manifest_checksum
    assert mapped.query == "PATH"
    assert mapped.max_depth == 3


@pytest.mark.unit
def test_non_digest_current_token_is_not_guessed() -> None:
    invalid = binding()
    object.__setattr__(invalid, "manifest_checksum", "opaque")
    value = GraphReadRequest(
        "org-a", "corr", authorization(), invalid, directive(), 1, 1, None, 100
    )
    with pytest.raises(ValueError, match="manifest_checksum"):
        to_l3_request(value)
