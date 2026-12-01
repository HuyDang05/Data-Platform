from __future__ import annotations

import pytest

from data_platform.layer4_access.m03_structured_retriever.application.retrieve_structured import (
    RetrieveStructured,
)
from data_platform.layer4_access.m03_structured_retriever.domain.errors import RetrievalStatus

from .application_fixtures import (
    SUPPORTED,
    FakeCancellation,
    FakeClock,
    FakePort,
    context,
    item,
    outcome,
    request,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_item",
    [
        item(organization_id="other"),
        item(scope_key="other"),
        item(manifest_id="other"),
        item(manifest_checksum="b" * 64),
        item(receipt_id="other"),
        item(receipt_checksum="b" * 64),
        item(projection_version=2),
        item(query_kind="LIST_FACTS"),
    ],
)
def test_any_bad_item_rejects_the_whole_page_atomically(bad_item: object) -> None:
    result = RetrieveStructured(
        FakePort(outcome(items=(item(), bad_item))),
        FakeClock([0, 1]),
        FakeCancellation([False, False]),
    ).execute(context(), SUPPORTED, request())
    assert result.status is RetrievalStatus.INTEGRITY_FAILURE and not result.hits


@pytest.mark.unit
def test_over_limit_page_is_rejected_atomically() -> None:
    result = RetrieveStructured(
        FakePort(outcome(items=(item(), item()))),
        FakeClock([0, 1]),
        FakeCancellation([False, False]),
    ).execute(context(), SUPPORTED, request(limit=1))
    assert result.status is RetrievalStatus.INTEGRITY_FAILURE and not result.hits
