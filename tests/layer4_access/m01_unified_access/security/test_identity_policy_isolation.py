import asyncio

import pytest

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    DependencyUnavailable,
)
from data_platform.layer4_access.m01_unified_access.domain.requests import VerifiedPrincipal
from tests.layer4_access.support.unified_access_support import Identity, Policy, dependencies, query


class AnonymousIdentity(Identity):
    async def verify(self, credential: object) -> VerifiedPrincipal:
        self.calls.append("identity")
        raise AccessDenied("anonymous")


class UnavailablePolicy(Policy):
    async def pre_authorize(self, context: object) -> object:
        self.calls.append("pre")
        raise DependencyUnavailable("policy endpoint:8443 failed")


@pytest.mark.parametrize("mode", ["anonymous", "forged-org", "pre-deny", "policy-down"])
def test_identity_and_policy_failures_never_discover_heads(mode: str) -> None:
    calls: list[str] = []
    identity = Identity(calls)
    policy = Policy(calls)
    request = query()
    if mode == "anonymous":
        identity = AnonymousIdentity(calls)
    elif mode == "forged-org":
        request = request.model_copy(update={"organization_id": "other-org"})
    elif mode == "pre-deny":
        policy = Policy(calls, fail_pre=True)
    else:
        policy = UnavailablePolicy(calls)
    with pytest.raises((AccessDenied, DependencyUnavailable)):
        asyncio.run(
            ExecuteKnowledgeQuery(dependencies(calls, identity=identity, policy=policy)).execute(
                request, object()
            )
        )
    assert "heads" not in calls
    assert not any(value.startswith("retrieve:") for value in calls)
