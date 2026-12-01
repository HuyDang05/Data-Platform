import asyncio

import pytest

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import AccessDenied
from tests.layer4_access.support.unified_access_support import Policy, dependencies, query


def test_pre_precedes_heads_and_release_follows_audit() -> None:
    calls: list[str] = []
    response = asyncio.run(ExecuteKnowledgeQuery(dependencies(calls)).execute(query(), object()))
    assert response.status == "ANSWERED"
    assert calls == [
        "identity",
        "quota",
        "pre",
        "heads",
        "plan",
        "retrieve:branch",
        "compose",
        "post",
        "policy-revalidate",
        "head-revalidate",
        "audit",
    ]


def test_pre_denial_makes_zero_head_or_retrieval_calls() -> None:
    calls: list[str] = []
    with pytest.raises(AccessDenied):
        asyncio.run(
            ExecuteKnowledgeQuery(dependencies(calls, policy=Policy(calls, fail_pre=True))).execute(
                query(), object()
            )
        )
    assert calls == ["identity", "quota", "pre", "audit"]
    assert "heads" not in calls and not any(item.startswith("retrieve:") for item in calls)
