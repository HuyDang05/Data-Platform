from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from data_platform.layer4_access.m01_unified_access.application.execute_query import (
    ExecuteDependencies,
)
from data_platform.layer4_access.m01_unified_access.domain.errors import AccessDenied
from data_platform.layer4_access.m01_unified_access.domain.outcomes import BranchState, Requirement
from data_platform.layer4_access.m01_unified_access.domain.requests import VerifiedPrincipal
from data_platform.layer4_access.m01_unified_access.domain.snapshots import (
    SnapshotBinding,
    SnapshotSet,
)
from data_platform.layer4_access.m01_unified_access.ports import (
    AuthorizedContext,
    Composition,
    CursorPort,
    PlanBranch,
    PostAuthorizedProjection,
    QuotaReservation,
    RetrievalOutcome,
    RetrievalPlan,
)
from data_platform.layer4_access.m01_unified_access.public.v1 import (
    CurrentSnapshotSelectorV1,
    KnowledgeQueryV1,
)

NOW = datetime(2026, 11, 23, 8, 0, tzinfo=UTC)


def query() -> KnowledgeQueryV1:
    return KnowledgeQueryV1(
        request_id=UUID("11111111-1111-4111-8111-111111111111"),
        correlation_id=UUID("22222222-2222-4222-8222-222222222222"),
        organization_id="org",
        purpose="SEARCH",
        query_mode="LEXICAL",
        text_query="safe query",
        scope_keys=("scope",),
        snapshot_selector=CurrentSnapshotSelectorV1(),
        top_k=5,
        page_size=10,
        deadline=NOW + timedelta(seconds=5),
    )


class Identity:
    def __init__(self, calls: list[str]) -> None:
        self.calls = calls

    async def verify(self, credential: object) -> VerifiedPrincipal:
        self.calls.append("identity")
        return VerifiedPrincipal("principal", "org", ("analyst",), ("scope",))


class Quota:
    def __init__(self, calls: list[str], accepted: bool = True) -> None:
        self.calls, self.accepted = calls, accepted

    async def reserve(self, principal: VerifiedPrincipal) -> QuotaReservation:
        self.calls.append("quota")
        return QuotaReservation("reservation", self.accepted)


class Policy:
    def __init__(self, calls: list[str], fail_pre: bool = False) -> None:
        self.calls, self.fail_pre = calls, fail_pre

    async def pre_authorize(self, context: object) -> AuthorizedContext:
        self.calls.append("pre")
        if self.fail_pre:
            raise AccessDenied("denied")
        return AuthorizedContext("decision", "policy", "1", "a" * 64, ("scope",))

    async def post_authorize(
        self, context: AuthorizedContext, payload: dict[str, Any]
    ) -> PostAuthorizedProjection:
        self.calls.append("post")
        return PostAuthorizedProjection(payload, ("secret",))

    async def revalidate(self, context: AuthorizedContext) -> None:
        self.calls.append("policy-revalidate")


class Heads:
    def __init__(self, calls: list[str]) -> None:
        self.calls = calls

    async def resolve(self, context: AuthorizedContext) -> SnapshotSet:
        self.calls.append("heads")
        return SnapshotSet.exact(
            ("scope",),
            (SnapshotBinding("org", "scope", "manifest", 1, "b" * 64, "receipt", "c" * 64),),
        )

    async def revalidate(self, snapshots: SnapshotSet) -> None:
        self.calls.append("head-revalidate")


class Planner:
    def __init__(self, calls: list[str], branches: tuple[PlanBranch, ...] | None = None) -> None:
        self.calls = calls
        self.branches = branches or (PlanBranch("branch", "CURATED", Requirement.REQUIRED, 1000),)

    async def plan(self, query: object, context: object, snapshots: object) -> RetrievalPlan:
        self.calls.append("plan")
        return RetrievalPlan("plan", self.branches)


class Retriever:
    def __init__(self, calls: list[str], state: BranchState = BranchState.SUCCEEDED) -> None:
        self.calls, self.state = calls, state

    async def execute(self, branch: PlanBranch, *args: object) -> RetrievalOutcome:
        self.calls.append(f"retrieve:{branch.branch_id}")
        items = ({"id": "item"},) if self.state is BranchState.SUCCEEDED else ()
        return RetrievalOutcome(branch.branch_id, self.state, items)


class Registry:
    def __init__(self, retrievers: dict[str, Retriever]) -> None:
        self.retrievers = retrievers

    def for_modality(self, modality: str) -> Retriever | None:
        return self.retrievers.get(modality)


class Composer:
    def __init__(self, calls: list[str], status: str = "ANSWERED") -> None:
        self.calls, self.status = calls, status

    async def compose(
        self, plan: RetrievalPlan, outcomes: tuple[RetrievalOutcome, ...], *args: object
    ) -> Composition:
        self.calls.append("compose")
        payload: dict[str, Any] = {
            "status": self.status,
            "results": [
                {
                    "result_id": "result",
                    "result_type": "FACT",
                    "scope_key": "scope",
                    "manifest_id": "manifest",
                    "payload": {
                        "subject_id": "subject",
                        "fact_key": "key",
                        "field_state": "VALID",
                        "value": "safe",
                    },
                    "evidence_ids": ["evidence"],
                    "citation_ids": [],
                }
            ],
            "evidence": [
                {
                    "evidence_id": "evidence",
                    "kind": "CURATED",
                    "artifact_id": "artifact",
                    "artifact_version": 1,
                    "artifact_checksum": "d" * 64,
                }
            ],
            "citations": [],
            "masked_fields": ["secret"],
            "warnings": [],
        }
        if self.status in {"NO_MATCH", "NEEDS_DISAMBIGUATION"}:
            payload["results"] = []
            payload["evidence"] = []
        return Composition(self.status, payload, 1, True)


class Audit:
    def __init__(self, calls: list[str], fail: bool = False) -> None:
        self.calls, self.fail = calls, fail

    async def append_and_acknowledge(self, event: object) -> None:
        self.calls.append("audit")
        if self.fail:
            raise RuntimeError("sink unavailable")


class Runtime:
    def __init__(self, *, cancelled: bool = False) -> None:
        self.cancelled_value = cancelled
        self.monotonic_value = 100.0

    def now(self) -> datetime:
        return NOW

    def monotonic(self) -> float:
        return self.monotonic_value

    def cancelled(self) -> bool:
        return self.cancelled_value


def dependencies(
    calls: list[str],
    *,
    identity: Identity | None = None,
    quota: Quota | None = None,
    policy: Policy | None = None,
    heads: Heads | None = None,
    planner: Planner | None = None,
    registry: Registry | None = None,
    composer: Composer | None = None,
    runtime: Runtime | None = None,
    audit: Audit | None = None,
    cursor: CursorPort | None = None,
) -> ExecuteDependencies:
    return ExecuteDependencies(
        identity=identity or Identity(calls),
        quota=quota or Quota(calls),
        policy=policy or Policy(calls),
        heads=heads or Heads(calls),
        planner=planner or Planner(calls),
        retrievers=registry or Registry({"CURATED": Retriever(calls)}),
        composer=composer or Composer(calls),
        audit=audit or Audit(calls),
        runtime=runtime or Runtime(),
        cursor=cursor,
    )
