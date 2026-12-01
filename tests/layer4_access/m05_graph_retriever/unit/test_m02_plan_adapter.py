"""M02 adapter accepts only an exact tagged directive."""

import pytest

from data_platform.layer4_access.m05_graph_retriever.domain.values import QueryFamily
from data_platform.layer4_access.m05_graph_retriever.infrastructure.m02_plan import (
    graph_directive_from_mapping,
)
from tests.layer4_access.support.graph_retriever_support import public_request_data


@pytest.mark.unit
def test_exact_directive_maps_without_text_inference() -> None:
    value = public_request_data()["directive"]
    result = graph_directive_from_mapping(value, accepted_producer_contract=True)
    assert result.query_family is QueryFamily.NEIGHBORS
    assert result.anchor.stable_id == "customer-C"


@pytest.mark.unit
def test_unknown_or_missing_semantics_fail() -> None:
    value = public_request_data()["directive"]
    value["query_text"] = "find related orders"
    with pytest.raises(ValueError):
        graph_directive_from_mapping(value, accepted_producer_contract=True)
