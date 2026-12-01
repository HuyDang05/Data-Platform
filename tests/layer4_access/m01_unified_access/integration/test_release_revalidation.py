import asyncio

import pytest

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import SnapshotUnavailable
from tests.layer4_access.support.unified_access_support import Heads, Policy, dependencies, query


class ChangedPolicy(Policy):
    async def revalidate(self, context: object) -> None:
        self.calls.append("policy-revalidate")
        raise SnapshotUnavailable("policy version changed")


class ChangedHeads(Heads):
    async def revalidate(self, snapshots: object) -> None:
        self.calls.append("head-revalidate")
        raise SnapshotUnavailable("head changed")


@pytest.mark.parametrize("change", ["policy", "head"])
def test_change_after_composition_withholds_audit_and_release(change: str) -> None:
    calls: list[str] = []
    kwargs = (
        {"policy": ChangedPolicy(calls)} if change == "policy" else {"heads": ChangedHeads(calls)}
    )
    with pytest.raises(SnapshotUnavailable):
        asyncio.run(ExecuteKnowledgeQuery(dependencies(calls, **kwargs)).execute(query(), object()))
    assert "compose" in calls and "post" in calls
    assert "audit" not in calls
