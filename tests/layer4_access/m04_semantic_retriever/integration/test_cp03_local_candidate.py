from pathlib import Path

import pytest

from data_platform.layer4_access.m04_semantic_retriever.composition import build_semantic_retriever
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import (
    FakePreparation,
    FakeSearch,
    make_request,
)


@pytest.mark.parametrize("mode,calls", [("LEXICAL", 1), ("DENSE", 1), ("HYBRID", 2)])
def test_local_candidate_a_b_c_paths_are_bounded_and_pointer_only(mode: str, calls: int) -> None:
    ports = {}
    if mode in {"LEXICAL", "HYBRID"}:
        ports[Modality.LEXICAL] = FakePreparation()
    if mode in {"DENSE", "HYBRID"}:
        ports[Modality.DENSE] = FakePreparation()
    search = FakeSearch()
    result = build_semantic_retriever(
        ports,
        search,
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=mode in {"LEXICAL", "HYBRID"},
        dense_preparation_accepted=mode in {"DENSE", "HYBRID"},
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
    ).retrieve(make_request(mode))
    assert result.status == "SUCCEEDED"
    assert result.search_call_count == calls
    assert all(item.hydration_status == "POINTER_ONLY" for item in result.candidates)
    assert result.model_dump(mode="json") == type(result).model_validate_json(
        result.model_dump_json()
    ).model_dump(mode="json")


def test_local_candidate_does_not_claim_real_checkpoint() -> None:
    source = Path("src/data_platform/layer4_access/m04_semantic_retriever/README.md").read_text(
        encoding="utf-8"
    )
    assert "real L4-CP03 remains" in source
    assert "BLOCKED" in source
