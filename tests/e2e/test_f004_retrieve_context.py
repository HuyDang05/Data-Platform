"""E2E F004B gold queries 1, 2, 4 with lexical-only warning."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.ports.embedding_index import DisabledEmbeddingIndex
from data_platform.layer1.application.use_cases.retrieve_context import RetrieveContext
from data_platform.layer1.contracts.v4.context import RetrieveContextRequest
from data_platform.layer1.domain.retrieval import NO_RESULT_CODE
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f004_citations import _resolve
from integration.layer1.test_f004_indexing import NOW, TENANT, _Repo, _Version
from integration.layer1.test_f004_retrieval import _index_corpus, _RetrieveUnit, _table


@pytest.mark.e2e
def test_retrieve_gold_queries_1_2_4_are_lexical_only() -> None:
    table, metadata = _table("tbl_24", "public", "ERP_DB", "ma_nv")
    unit = _RetrieveUnit({table.id: table}, {table.id: (_Version(1, metadata),)})
    _index_corpus(unit)
    retrieve = RetrieveContext(_Repo(unit), DisabledEmbeddingIndex(), FixedClock(NOW))
    context = AccessContext("f001-test", TENANT, "local-developer", uuid4())

    query_1 = retrieve.execute(
        RetrieveContextRequest(target_asset_id=table.id, target_asset_version=1, query="ma_nv"),
        context=context,
    )
    hit = next(item for item in query_1.evidence if "ma_nv" in item.excerpt)
    _resolve(unit, hit)
    assert hit.location.location_kind == "HEADING_BLOCK"
    assert query_1.retrieval_method == "LEXICAL_ONLY"
    assert "SEMANTIC_INDEX_UNAVAILABLE" in query_1.warnings

    returns_asset, returns_meta = _table("returns", "public", "ERP_DB", "return_id")
    unit.assets[returns_asset.id] = returns_asset
    unit.versions[returns_asset.id] = (_Version(1, returns_meta),)
    query_2 = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=returns_asset.id,
            target_asset_version=1,
            query="điều kiện đổi trả",
        ),
        context=context,
    )
    page = next(
        item
        for item in query_2.evidence
        if "Dieu kien doi tra" in item.excerpt or "doi tra" in item.excerpt.casefold()
    )
    _resolve(unit, page)
    assert page.location.location_kind == "PDF_PAGE"
    assert page.location.page_start >= 1

    customers, customers_meta = _table("customers", "public", "ERP_DB", "customer_id")
    unit.assets[customers.id] = customers
    unit.versions[customers.id] = (_Version(1, customers_meta),)
    query_4 = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=customers.id,
            target_asset_version=1,
            query="Customer 360",
        ),
        context=context,
    )
    heading = next(
        item
        for item in query_4.evidence
        if "Customer 360" in item.excerpt and item.location.location_kind == "HEADING_BLOCK"
    )
    _resolve(unit, heading)
    assert heading.location.location_kind == "HEADING_BLOCK"
    assert heading.location.heading_path
    assert query_4.retrieval_method == "LEXICAL_ONLY"

    query_5 = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=table.id,
            target_asset_version=1,
            query="warehouse_temperature_quantum_code",
        ),
        context=context,
    )
    assert query_5.result_status == "NO_RESULT"
    assert query_5.evidence == ()
    assert NO_RESULT_CODE == "CONTEXT_NOT_FOUND"
    assert query_5.scores is None
