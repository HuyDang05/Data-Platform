from __future__ import annotations

import pytest

from data_platform.layer4_access.m03_structured_retriever.application.retrieve_structured import (
    RetrieveStructured,
)
from data_platform.layer4_access.m03_structured_retriever.domain.errors import RetrievalStatus

from .application_fixtures import (
    BLOCKED,
    SUPPORTED,
    FakeCancellation,
    FakeClock,
    FakePort,
    context,
    outcome,
    request,
)


@pytest.mark.unit
def test_invalid_context_and_unsupported_capability_are_zero_call() -> None:
    port = FakePort(outcome())
    service = RetrieveStructured(port, FakeClock([0, 1]), FakeCancellation([]))
    assert service.execute(context(), SUPPORTED, request(scope_key="other")).port_call_count == 0
    assert (
        service.execute(context(), BLOCKED, request()).status is RetrievalStatus.FILTER_UNSUPPORTED
    )
    assert not port.calls


@pytest.mark.unit
def test_success_is_exactly_one_call_and_preserves_page_order() -> None:
    port = FakePort(outcome())
    result = RetrieveStructured(port, FakeClock([0, 1]), FakeCancellation([False, False])).execute(
        context(), SUPPORTED, request()
    )
    assert result.status is RetrievalStatus.SUCCESS
    assert result.port_call_count == result.page_count == len(port.calls) == 1
    assert result.hits[0].identity.item_id == "entity"


@pytest.mark.unit
def test_cancellation_and_late_result_are_discarded() -> None:
    pre = RetrieveStructured(FakePort(outcome()), FakeClock([]), FakeCancellation([True]))
    assert pre.execute(context(), SUPPORTED, request()).status is RetrievalStatus.CANCELLED
    late = RetrieveStructured(
        FakePort(outcome()), FakeClock([0, 101]), FakeCancellation([False, False])
    )
    result = late.execute(context(), SUPPORTED, request())
    assert result.status is RetrievalStatus.DEADLINE_EXCEEDED and not result.hits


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
def test_each_directive_produces_one_call_without_hidden_fanout(
    kind: str, params: dict[str, object]
) -> None:
    port = FakePort(outcome())
    service = RetrieveStructured(port, FakeClock([0, 1]), FakeCancellation([False, False]))
    result = service.execute(
        context(query_kind=kind, query_params=params),
        SUPPORTED,
        request(query_kind=kind, query_params=params),
    )
    assert result.port_call_count == len(port.calls) == 1


@pytest.mark.unit
def test_limit_and_timeout_are_narrowed_before_call() -> None:
    port = FakePort(outcome())
    service = RetrieveStructured(port, FakeClock([0, 1]), FakeCancellation([False, False]))
    service.execute(context(), SUPPORTED, request(limit=100, timeout_ms=1000))
    assert port.calls[0].limit == 10
    assert port.calls[0].timeout_ms == 100
