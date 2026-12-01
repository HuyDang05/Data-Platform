from pathlib import Path

from data_platform.layer4_access.m04_semantic_retriever.composition import build_semantic_retriever
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import (
    FakePreparation,
    FakeSearch,
    make_request,
)


def test_composition_is_disabled_by_default() -> None:
    preparation = FakePreparation()
    search = FakeSearch()
    result = build_semantic_retriever({Modality.LEXICAL: preparation}, search).retrieve(
        make_request()
    )
    assert result.status == "NOT_READY"
    assert not preparation.calls and not search.calls


def test_composition_executes_only_with_all_required_mode_capabilities() -> None:
    preparation = FakePreparation()
    search = FakeSearch()
    facade = build_semantic_retriever(
        {Modality.LEXICAL: preparation},
        search,
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=True,
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
    )
    result = facade.retrieve(make_request())
    assert result.status == "SUCCEEDED"
    assert len(search.calls) == 1


def test_composition_adds_no_http_worker_or_database_surface() -> None:
    source = Path(
        "src/data_platform/layer4_access/m04_semantic_retriever/composition.py"
    ).read_text(encoding="utf-8")
    assert "FastAPI" not in source
    assert "Celery" not in source
    assert "sqlalchemy" not in source
