from __future__ import annotations

import pytest

from data_platform.layer4_access.m03_structured_retriever.application.ports import PortAuthorization
from data_platform.layer4_access.m03_structured_retriever.infrastructure.l3_curated import (
    to_l3_request,
)

from .application_fixtures import request


@pytest.mark.unit
@pytest.mark.parametrize(
    ("kind", "params"),
    [
        ("GET_ENTITY", {"entity_id": "e"}),
        ("LIST_RECORDS", {"collection": "orders", "business_key": "o"}),
        ("LIST_FACTS", {"subject_id": "e"}),
        ("LIST_DOCUMENT_ELEMENTS", {"document_id": "d"}),
        ("LIST_MEMBERS", {"entity_id": "e"}),
        ("LIST_RELATIONS", {"entity_id": "e", "direction": "BOTH"}),
    ],
)
def test_six_queries_translate_one_to_one(kind: str, params: dict[str, object]) -> None:
    authority = PortAuthorization("principal", ("reader",), ("scope",), "support", "policy:1")
    translated = to_l3_request(
        request(query_kind=kind, query_params=params, authorization=authority, limit=7)
    )
    assert translated.query.query_kind == kind
    assert translated.limit == 7 and translated.cursor is None
    assert translated.visibility.projection_version == 1


@pytest.mark.unit
def test_missing_authority_and_cursor_fail_closed() -> None:
    with pytest.raises(ValueError):
        to_l3_request(request())
