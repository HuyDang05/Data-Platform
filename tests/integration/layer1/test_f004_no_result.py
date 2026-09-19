"""Indexed corpus + unknown query yields NO_RESULT and CONTEXT_NOT_FOUND mapping."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.ports.embedding_index import DisabledEmbeddingIndex
from data_platform.layer1.application.use_cases.retrieve_context import RetrieveContext
from data_platform.layer1.contracts.v4.context import RetrieveContextRequest
from data_platform.layer1.domain.retrieval import NO_RESULT_CODE
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f004_indexing import NOW, TENANT, _Repo, _Version
from integration.layer1.test_f004_retrieval import _index_corpus, _RetrieveUnit, _table

GOLD_UNKNOWN = "warehouse_temperature_quantum_code"


@pytest.mark.integration
def test_unknown_query_returns_empty_no_result_package() -> None:
    table, metadata = _table("tbl_24", "public", "ERP_DB", "ma_nv")
    unit = _RetrieveUnit({table.id: table}, {table.id: (_Version(1, metadata),)})
    _index_corpus(unit)
    retrieve = RetrieveContext(_Repo(unit), DisabledEmbeddingIndex(), FixedClock(NOW))
    context = AccessContext("f001-test", TENANT, "local-developer", uuid4())
    package = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=table.id,
            target_asset_version=1,
            query=GOLD_UNKNOWN,
        ),
        context=context,
    )
    assert package.result_status == "NO_RESULT"
    assert package.evidence == ()
    assert package.scores is None
    assert NO_RESULT_CODE == "CONTEXT_NOT_FOUND"
    persisted = unit.packages[-1]
    assert persisted["status"] == "NO_RESULT"
    payload = persisted["payload"]
    assert isinstance(payload, dict)
    assert payload["evidence"] == []
    assert "generated" not in str(payload).casefold()
