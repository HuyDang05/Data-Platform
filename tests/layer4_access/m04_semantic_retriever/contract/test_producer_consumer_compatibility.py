from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m04_semantic_retriever.composition import build_semantic_retriever
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import (
    FakePreparation,
    FakeSearch,
    make_request,
)


def test_missing_current_projection_is_rejected_before_composition() -> None:
    value = make_request().model_dump(mode="json")
    del value["binding"]["projection_version"]
    with pytest.raises(ValidationError):
        type(make_request()).model_validate(value)


def test_unaccepted_query_preparation_producer_is_zero_call_not_ready() -> None:
    preparation = FakePreparation()
    search = FakeSearch()
    facade = build_semantic_retriever(
        {Modality.LEXICAL: preparation},
        search,
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
    )
    result = facade.retrieve(make_request())
    assert result.status == "NOT_READY"
    assert result.search_call_count == 0
    assert not preparation.calls
    assert not search.calls


def test_public_adapter_imports_only_l3_public_surface() -> None:
    source = Path(
        "src/data_platform/layer4_access/m04_semantic_retriever/infrastructure/l3_vector.py"
    ).read_text(encoding="utf-8")
    assert "layer3_storage.m02_vector_index.public.v1" in source
    assert "layer3_storage.m02_vector_index.infrastructure" not in source
    assert "layer3_storage.m02_vector_index.application" not in source
