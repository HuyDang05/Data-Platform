import asyncio

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.requests import VerifiedPrincipal
from data_platform.layer4_access.m01_unified_access.domain.snapshots import (
    SnapshotBinding,
    SnapshotSet,
)
from data_platform.layer4_access.m01_unified_access.ports import (
    AuthorizedContext,
    Composition,
    RetrievalOutcome,
    RetrievalPlan,
)
from tests.layer4_access.support.unified_access_support import (
    Composer,
    Heads,
    Identity,
    Policy,
    dependencies,
    query,
)


class ContextComposer(Composer):
    def __init__(self, calls: list[str], suffix: str) -> None:
        super().__init__(calls)
        self.suffix = suffix

    async def compose(
        self, plan: RetrievalPlan, outcomes: tuple[RetrievalOutcome, ...], *args: object
    ) -> Composition:
        value = await super().compose(plan, outcomes, *args)
        value.payload["results"][0]["manifest_id"] = f"manifest-{self.suffix}"
        return value


class ContextIdentity(Identity):
    def __init__(self, calls: list[str], principal: str, organization: str) -> None:
        super().__init__(calls)
        self.principal = principal
        self.organization = organization

    async def verify(self, credential: object) -> VerifiedPrincipal:
        self.calls.append(f"identity:{self.principal}")
        return VerifiedPrincipal(self.principal, self.organization, (), ("scope",))


class ContextPolicy(Policy):
    def __init__(self, calls: list[str], suffix: str) -> None:
        super().__init__(calls)
        self.suffix = suffix

    async def pre_authorize(self, context: object) -> AuthorizedContext:
        self.calls.append(f"pre:{self.suffix}")
        return AuthorizedContext(
            f"decision-{self.suffix}", "policy", self.suffix, self.suffix * 64, ("scope",)
        )


class ContextHeads(Heads):
    def __init__(self, calls: list[str], organization: str, suffix: str) -> None:
        super().__init__(calls)
        self.organization = organization
        self.suffix = suffix

    async def resolve(self, context: AuthorizedContext) -> SnapshotSet:
        self.calls.append(f"heads:{self.suffix}")
        return SnapshotSet.exact(
            ("scope",),
            (
                SnapshotBinding(
                    self.organization,
                    "scope",
                    f"manifest-{self.suffix}",
                    1,
                    self.suffix * 64,
                    f"receipt-{self.suffix}",
                    self.suffix * 64,
                ),
            ),
        )


async def run_context(suffix: str) -> object:
    calls: list[str] = []
    organization = f"org-{suffix}"
    request = query().model_copy(update={"organization_id": organization})
    return await ExecuteKnowledgeQuery(
        dependencies(
            calls,
            identity=ContextIdentity(calls, f"principal-{suffix}", organization),
            policy=ContextPolicy(calls, suffix),
            heads=ContextHeads(calls, organization, suffix),
            composer=ContextComposer(calls, suffix),
        )
    ).execute(request, object())


def test_concurrent_requests_do_not_cross_organization_policy_or_snapshot_context() -> None:
    async def scenario() -> tuple[object, object]:
        first, second = await asyncio.gather(run_context("a"), run_context("b"))
        return first, second

    first, second = asyncio.run(scenario())
    assert first.policy_decision.policy_checksum == "a" * 64  # type: ignore[union-attr]
    assert second.policy_decision.policy_checksum == "b" * 64  # type: ignore[union-attr]
    assert first.snapshot_bindings[0].organization_id == "org-a"  # type: ignore[union-attr]
    assert second.snapshot_bindings[0].organization_id == "org-b"  # type: ignore[union-attr]
