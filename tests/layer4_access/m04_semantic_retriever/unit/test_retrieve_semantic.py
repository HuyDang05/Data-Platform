import pytest

from data_platform.layer4_access.m04_semantic_retriever.composition import (
    SemanticRetrieverFacade,
    build_semantic_retriever,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import (
    CaptureTelemetry,
    FakePreparation,
    FakeSearch,
    make_request,
)


def _facade(
    mode: str, search: FakeSearch | None = None
) -> tuple[
    SemanticRetrieverFacade,
    FakePreparation,
    FakePreparation,
    FakeSearch,
    CaptureTelemetry,
]:
    lexical = FakePreparation()
    dense = FakePreparation()
    search = search or FakeSearch()
    ports = {}
    if mode in {"LEXICAL", "HYBRID"}:
        ports[Modality.LEXICAL] = lexical
    if mode in {"DENSE", "HYBRID"}:
        ports[Modality.DENSE] = dense
    telemetry = CaptureTelemetry()
    facade = build_semantic_retriever(
        ports,
        search,
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=mode in {"LEXICAL", "HYBRID"},
        dense_preparation_accepted=mode in {"DENSE", "HYBRID"},
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
        telemetry=telemetry,
    )
    return facade, lexical, dense, search, telemetry


@pytest.mark.parametrize("mode,expected_calls", [("LEXICAL", 1), ("DENSE", 1), ("HYBRID", 2)])
def test_selected_mode_has_exact_search_call_count(mode: str, expected_calls: int) -> None:
    facade, _, _, search, _ = _facade(mode)
    result = facade.retrieve(make_request(mode))
    assert result.status == "SUCCEEDED"
    assert result.search_call_count == expected_calls
    assert len(search.calls) == expected_calls
    assert result.executed_mode == mode


def test_hybrid_uses_same_binding_filter_depth_and_fuses_once() -> None:
    facade, _, _, search, telemetry = _facade("HYBRID")
    result = facade.retrieve(make_request("HYBRID"))
    first, second = search.calls
    assert first.binding == second.binding
    assert first.effective_filter == second.effective_filter
    assert first.limit == second.limit == 50
    assert result.fusion is not None and result.fusion.applied_once
    assert len(result.candidates) == 1
    assert result.candidates[0].lexical_score is not None
    assert result.candidates[0].dense_score is not None
    assert telemetry.events[0]["candidate_count"] == 1


def test_only_ok_empty_is_no_match() -> None:
    facade, _, _, _, _ = _facade("LEXICAL", FakeSearch(empty=True))
    result = facade.retrieve(make_request())
    assert result.status == "NO_MATCH"
    assert result.error is None
