import asyncio
from datetime import timedelta

import pytest

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import DeadlineExceeded
from tests.layer4_access.support.unified_access_support import (
    NOW,
    Registry,
    Retriever,
    dependencies,
    query,
)


class SlowRetriever(Retriever):
    async def execute(self, branch: object, *args: object) -> object:
        self.calls.append("retrieve:slow")
        await asyncio.sleep(0.05)
        return await super().execute(branch, *args)  # type: ignore[arg-type]


def test_deadline_cancels_once_and_never_audits_late_completion() -> None:
    calls: list[str] = []
    slow = SlowRetriever(calls)
    request = query().model_copy(update={"deadline": NOW + timedelta(milliseconds=5)})
    with pytest.raises(DeadlineExceeded):
        asyncio.run(
            ExecuteKnowledgeQuery(
                dependencies(calls, registry=Registry({"CURATED": slow}))
            ).execute(request, object())
        )
    assert calls.count("retrieve:slow") == 1
    assert "compose" not in calls and "audit" not in calls
