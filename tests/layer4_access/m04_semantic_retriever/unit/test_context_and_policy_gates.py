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


def _facade(preparation: FakePreparation, search: FakeSearch) -> SemanticRetrieverFacade:
    return build_semantic_retriever(
        {Modality.LEXICAL: preparation},
        search,
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=True,
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
    )


def test_unsupported_mandatory_filter_is_zero_call_fail_closed() -> None:
    preparation = FakePreparation()
    search = FakeSearch()
    result = _facade(preparation, search).retrieve(make_request(proof_state="UNSUPPORTED"))
    assert result.status == "POLICY_FILTER_UNSUPPORTED"
    assert result.search_call_count == 0
    assert not preparation.calls
    assert not search.calls


def test_missing_preparation_capability_is_zero_call_not_ready() -> None:
    preparation = FakePreparation()
    search = FakeSearch()
    result = build_semantic_retriever(
        {Modality.LEXICAL: preparation},
        search,
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=True,
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
    ).retrieve(make_request(capability_state="NOT_READY"))
    assert result.status == "NOT_READY"
    assert not search.calls
