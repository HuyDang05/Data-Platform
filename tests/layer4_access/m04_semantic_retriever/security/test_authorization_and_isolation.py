import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m04_semantic_retriever.composition import (
    SemanticRetrieverFacade,
    build_semantic_retriever,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import (
    FakePreparation,
    FakeSearch,
    make_request,
)


def _enabled(preparation: FakePreparation, search: FakeSearch) -> SemanticRetrieverFacade:
    return build_semantic_retriever(
        {Modality.LEXICAL: preparation},
        search,
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=True,
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
    )


def test_forged_cross_tenant_context_is_rejected() -> None:
    value = make_request().model_dump(mode="json")
    value["authorization"]["organization_id"] = "org-other"
    with pytest.raises(ValidationError):
        type(make_request()).model_validate(value)


@pytest.mark.parametrize("dimension", ["SOURCE", "ROW_POLICY", "FIELD", "PURPOSE"])
def test_unrepresentable_policy_dimension_makes_zero_broad_calls(dimension: str) -> None:
    value = make_request().model_dump(mode="json")
    value["filter_proofs"].append(
        {
            "dimension": dimension,
            "state": "UNSUPPORTED",
            "producer_contract_checksum": "f" * 64,
        }
    )
    request = type(make_request()).model_validate(value)
    preparation = FakePreparation()
    search = FakeSearch()
    result = _enabled(preparation, search).retrieve(request)
    assert result.status == "POLICY_FILTER_UNSUPPORTED"
    assert result.search_call_count == 0
    assert not preparation.calls and not search.calls
