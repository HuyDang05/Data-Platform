from __future__ import annotations

import pytest

from data_platform.layer4_access.m03_structured_retriever.application.ports import CuratedCallStatus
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
    outcome,
    request,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("producer", "expected"),
    [
        (CuratedCallStatus.NOT_FOUND, RetrievalStatus.NO_MATCH),
        (CuratedCallStatus.ACCESS_DENIED, RetrievalStatus.ACCESS_DENIED),
        (CuratedCallStatus.FILTER_UNSUPPORTED, RetrievalStatus.FILTER_UNSUPPORTED),
        (CuratedCallStatus.SNAPSHOT_MISMATCH, RetrievalStatus.SNAPSHOT_MISMATCH),
        (CuratedCallStatus.CURSOR_INVALID, RetrievalStatus.CURSOR_INVALID),
        (CuratedCallStatus.NOT_READY, RetrievalStatus.DEPENDENCY_NOT_READY),
        (CuratedCallStatus.FAILED, RetrievalStatus.FAILED),
    ],
)
@pytest.mark.parametrize("optional", [False, True])
def test_complete_status_and_necessity_matrix(
    producer: CuratedCallStatus, expected: RetrievalStatus, optional: bool
) -> None:
    service = RetrieveStructured(
        FakePort(outcome(producer)), FakeClock([0, 1]), FakeCancellation([False, False])
    )
    result = service.execute(context(optional=optional), SUPPORTED, request())
    assert result.status is expected
    if producer is CuratedCallStatus.NOT_FOUND:
        assert result.error_code is result.warning_code is None
    elif optional:
        assert result.warning_code and result.error_code is None
    else:
        assert result.error_code and result.warning_code is None


@pytest.mark.unit
def test_ok_with_error_and_failure_with_items_are_integrity_failures() -> None:
    for contradictory in (
        outcome(CuratedCallStatus.OK, safe_error_code="L3-M01-BAD"),
        outcome(CuratedCallStatus.ACCESS_DENIED, items=outcome().items),
    ):
        result = RetrieveStructured(
            FakePort(contradictory), FakeClock([0, 1]), FakeCancellation([False, False])
        ).execute(context(), SUPPORTED, request())
        assert result.status is RetrievalStatus.INTEGRITY_FAILURE
