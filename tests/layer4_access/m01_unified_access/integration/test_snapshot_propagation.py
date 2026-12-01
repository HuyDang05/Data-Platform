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
    CursorClaims,
    CursorContext,
    RetrievalOutcome,
    RetrievalPlan,
)
from tests.layer4_access.support.unified_access_support import (
    Audit,
    Composer,
    Heads,
    Identity,
    Planner,
    Policy,
    Registry,
    Retriever,
    dependencies,
    query,
)


class TwoScopeIdentity(Identity):
    async def verify(self, credential: object) -> VerifiedPrincipal:
        self.calls.append("identity")
        return VerifiedPrincipal("principal", "org", ("analyst",), ("alpha", "beta"))


class TwoScopePolicy(Policy):
    async def pre_authorize(self, context: object) -> AuthorizedContext:
        self.calls.append("pre")
        return AuthorizedContext("decision", "policy", "1", "a" * 64, ("alpha", "beta"))


class TwoScopeHeads(Heads):
    async def resolve(self, context: AuthorizedContext) -> SnapshotSet:
        self.calls.append("heads")
        return SnapshotSet.exact(
            ("alpha", "beta"),
            tuple(
                SnapshotBinding(
                    "org",
                    scope,
                    f"manifest-{scope}",
                    1,
                    "b" * 64,
                    f"r-{scope}",
                    "c" * 64,
                )
                for scope in ("beta", "alpha")
            ),
        )


class CapturePlanner(Planner):
    snapshots: SnapshotSet | None = None

    async def plan(self, query: object, context: object, snapshots: SnapshotSet) -> RetrievalPlan:
        self.snapshots = snapshots
        return await super().plan(query, context, snapshots)


class CaptureRetriever(Retriever):
    snapshots: SnapshotSet | None = None

    async def execute(self, branch: object, *args: object) -> RetrievalOutcome:
        self.snapshots = args[1]  # type: ignore[assignment]
        return await super().execute(branch, *args)  # type: ignore[arg-type]


class CaptureComposer(Composer):
    snapshots: SnapshotSet | None = None

    async def compose(
        self, plan: RetrievalPlan, outcomes: tuple[RetrievalOutcome, ...], *args: object
    ) -> Composition:
        self.snapshots = args[0]  # type: ignore[assignment]
        value = await super().compose(plan, outcomes, *args)
        value.payload["results"][0]["scope_key"] = "alpha"
        value.payload["results"][0]["manifest_id"] = "manifest-alpha"
        return value


class CaptureCursor:
    expected: CursorContext | None = None

    def issue(self, claims: CursorClaims) -> str:
        return "unused"

    def verify(self, token: str, expected: CursorContext | None = None) -> CursorClaims:
        self.expected = expected
        raise AssertionError("claims are unused after context capture")


class AcceptingCursor(CaptureCursor):
    def verify(self, token: str, expected: CursorContext | None = None) -> CursorClaims:
        self.expected = expected
        return CursorClaims(
            organization_id="org",
            principal_id="principal",
            purpose="SEARCH",
            policy_checksum="a" * 64,
            request_hash=expected.request_hash if expected else "d" * 64,
            snapshot_root=expected.snapshot_root if expected else "e" * 64,
            position=1,
            issued_at=query().deadline,
            expires_at=query().deadline,
            key_id="fake",
        )


class CaptureAudit(Audit):
    event: object | None = None

    async def append_and_acknowledge(self, event: object) -> None:
        self.calls.append("audit")
        self.event = event


def test_exact_snapshot_object_propagates_to_every_boundary() -> None:
    calls: list[str] = []
    planner = CapturePlanner(calls)
    retriever = CaptureRetriever(calls)
    composer = CaptureComposer(calls)
    cursor = AcceptingCursor()
    audit = CaptureAudit(calls)
    request = query().model_copy(update={"scope_keys": ("alpha", "beta"), "cursor": "opaque"})
    response = asyncio.run(
        ExecuteKnowledgeQuery(
            dependencies(
                calls,
                identity=TwoScopeIdentity(calls),
                policy=TwoScopePolicy(calls),
                heads=TwoScopeHeads(calls),
                planner=planner,
                registry=Registry({"CURATED": retriever}),
                composer=composer,
                cursor=cursor,
                audit=audit,
            )
        ).execute(request, object())
    )
    assert planner.snapshots is retriever.snapshots is composer.snapshots
    assert cursor.expected is not None
    assert cursor.expected.snapshot_root == planner.snapshots.root
    assert tuple(item.scope_key for item in response.snapshot_bindings) == ("alpha", "beta")
    assert audit.event is not None
    assert tuple(item.scope_key for item in audit.event.snapshot_refs) == ("alpha", "beta")  # type: ignore[union-attr]
