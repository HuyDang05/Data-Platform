import asyncio
from datetime import timedelta

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import BudgetExceeded
from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeQueryV1
from tests.layer4_access.support.unified_access_support import NOW, dependencies, query


@pytest.mark.parametrize(
    ("update", "field"),
    [
        ({"text_query": "é" * 4097}, "text_query"),
        ({"scope_keys": tuple(f"s{i}" for i in range(17))}, "scope_keys"),
        ({"top_k": 21}, "top_k"),
        ({"page_size": 101}, "page_size"),
        ({"cursor": "x" * 4097}, "cursor"),
    ],
)
def test_public_boundary_rejects_oversized_values(update: dict[str, object], field: str) -> None:
    payload = query().model_dump(mode="json")
    payload.update(update)
    with pytest.raises(ValidationError) as error:
        KnowledgeQueryV1.model_validate(payload)
    assert field in str(error.value)


def test_unknown_fields_and_incoherent_filters_are_rejected() -> None:
    payload = query().model_dump(mode="json")
    payload["unexpected"] = True
    with pytest.raises(ValidationError):
        KnowledgeQueryV1.model_validate(payload)
    payload.pop("unexpected")
    payload["filters"] = [{"field": "name", "operator": "IN", "value": "x"}]
    with pytest.raises(ValidationError):
        KnowledgeQueryV1.model_validate(payload)


def test_deadline_budget_rejects_before_identity() -> None:
    calls: list[str] = []
    future = query().model_copy(update={"deadline": NOW + timedelta(seconds=31)})
    with pytest.raises(BudgetExceeded):
        asyncio.run(ExecuteKnowledgeQuery(dependencies(calls)).execute(future, object()))
    assert calls == []
