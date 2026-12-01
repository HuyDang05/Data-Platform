import asyncio

import pytest

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import Cancelled, DeadlineExceeded
from tests.layer4_access.support.unified_access_support import NOW, Runtime, dependencies, query


def test_cancellation_stops_before_retrieval() -> None:
    calls: list[str] = []
    with pytest.raises(Cancelled):
        asyncio.run(
            ExecuteKnowledgeQuery(dependencies(calls, runtime=Runtime(cancelled=True))).execute(
                query(), object()
            )
        )
    assert "compose" not in calls and "audit" not in calls


def test_exhausted_monotonic_budget_never_releases() -> None:
    calls: list[str] = []
    with pytest.raises(DeadlineExceeded):
        asyncio.run(
            ExecuteKnowledgeQuery(dependencies(calls)).execute(
                query().model_copy(update={"deadline": NOW}), object()
            )
        )
    assert "audit" not in calls
