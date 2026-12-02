"""Single governed knowledge-query orchestration use case."""

from __future__ import annotations

import asyncio
import hashlib
import json
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

from ..domain.errors import (
    AccessDenied,
    AuditUnavailable,
    BudgetExceeded,
    Cancelled,
    DeadlineExceeded,
    DependencyUnavailable,
    SnapshotUnavailable,
)
from ..domain.lifecycle import AttemptState, QueryAttempt
from ..domain.limits import DEFAULT_LIMITS, BoundaryLimits
from ..domain.outcomes import BranchOutcome, BranchState, aggregate_status
from ..domain.requests import QueryIntent
from ..ports import (
    AuditPort,
    ComposerPort,
    CursorContext,
    CursorPort,
    HeadPort,
    IdentityPort,
    PlannerPort,
    PolicyPort,
    QuotaPort,
    RetrievalOutcome,
    RetrieverRegistry,
    RuntimePort,
)
from ..ports.heads import DEFAULT_SELECTOR_MODES
from ..public.v1 import (
    AuditSnapshotRefV1,
    GovernedKnowledgeResponseV1,
    KnowledgeAccessAuditMetadataV1,
    KnowledgeQueryV1,
)
from .mapping import map_response


@dataclass(frozen=True, slots=True)
class ExecuteDependencies:
    identity: IdentityPort
    quota: QuotaPort
    policy: PolicyPort
    heads: HeadPort
    planner: PlannerPort
    retrievers: RetrieverRegistry
    composer: ComposerPort
    audit: AuditPort
    runtime: RuntimePort
    cursor: CursorPort | None = None


class ExecuteKnowledgeQuery:
    def __init__(
        self,
        dependencies: ExecuteDependencies,
        limits: BoundaryLimits = DEFAULT_LIMITS,
    ) -> None:
        self._deps = dependencies
        self._limits = limits

    async def execute(
        self,
        query: KnowledgeQueryV1,
        credential: object,
    ) -> GovernedKnowledgeResponseV1:
        now = self._deps.runtime.now().astimezone(UTC)
        self._validate_boundary(query, now)
        served = getattr(self._deps.heads, "selector_modes", DEFAULT_SELECTOR_MODES)
        if query.snapshot_selector.mode not in served:
            # Fail closed: an unserved selector (e.g. PINNED) must never be answered from the
            # CURRENT snapshot, which would return data of another manifest version.
            raise SnapshotUnavailable(
                f"snapshot selector {query.snapshot_selector.mode} is not served"
            )
        attempt = QueryAttempt(str(query.request_id)).advance(AttemptState.VALIDATED)
        principal = await self._deps.identity.verify(credential)
        attempt = attempt.advance(AttemptState.PRINCIPAL_VERIFIED)
        intent = QueryIntent(
            request_id=str(query.request_id),
            correlation_id=str(query.correlation_id or query.request_id),
            organization_id=query.organization_id,
            purpose=query.purpose,
            mode=query.query_mode,
            scopes=query.scope_keys,
            deadline=query.deadline,
        )
        trusted = intent.trust(principal, now)
        reservation = await self._deps.quota.reserve(principal)
        if not reservation.accepted:
            raise BudgetExceeded("quota rejected")
        try:
            authorized = await self._deps.policy.pre_authorize(trusted)
        except AccessDenied:
            denial_event = KnowledgeAccessAuditMetadataV1(
                event_id=uuid5(NAMESPACE_URL, f"l4-m01:{query.request_id}:denied"),
                request_id=query.request_id,
                correlation_id=query.correlation_id or query.request_id,
                principal_id=principal.principal_id,
                organization_id=query.organization_id,
                purpose=query.purpose,
                snapshot_refs=(),
                modalities=(),
                safe_asset_ids=(),
                outcome="DENIED",
                duration_ms=0,
                mask_count=0,
                denial_reason_code="ACCESS_DENIED",
                occurred_at=self._deps.runtime.now(),
            )
            # A denied response must remain denied when operational audit is unavailable.
            with suppress(Exception):
                await self._deps.audit.append_and_acknowledge(denial_event)
            raise
        attempt = attempt.advance(AttemptState.PRE_AUTHORIZED)
        snapshots = await self._deps.heads.resolve(authorized)
        attempt = attempt.advance(AttemptState.SNAPSHOTS_PINNED)
        if query.cursor is not None:
            if self._deps.cursor is None:
                raise DependencyUnavailable("cursor verification is unavailable")
            self._deps.cursor.verify(
                query.cursor,
                CursorContext(
                    organization_id=principal.organization_id,
                    principal_id=principal.principal_id,
                    purpose=query.purpose,
                    policy_checksum=authorized.policy_checksum,
                    request_hash=self._request_hash(query),
                    snapshot_root=snapshots.root,
                ),
            )
        plan = await self._deps.planner.plan(query, authorized, snapshots)
        attempt = attempt.advance(AttemptState.PLANNED).advance(AttemptState.EXECUTING)
        outcomes = []
        retrieval_results: list[RetrievalOutcome] = []
        deadline_monotonic = self._deps.runtime.monotonic() + max(
            0.0, (query.deadline - now).total_seconds()
        )
        for branch in plan.branches:
            self._require_active(deadline_monotonic)
            retriever = self._deps.retrievers.for_modality(branch.modality)
            if retriever is None:
                outcome = BranchOutcome(
                    branch.branch_id,
                    branch.requirement,
                    BranchState.UNSUPPORTED,
                )
                if branch.requirement.value == "REQUIRED":
                    raise DependencyUnavailable("required modality is unsupported")
                outcomes.append(outcome)
                retrieval_results.append(
                    RetrievalOutcome(
                        branch_id=branch.branch_id,
                        state=BranchState.UNSUPPORTED,
                        warning_code="CAPABILITY_UNAVAILABLE",
                    )
                )
                continue
            remaining = deadline_monotonic - self._deps.runtime.monotonic()
            if remaining <= 0:
                raise DeadlineExceeded("deadline expired")
            try:
                result = await asyncio.wait_for(
                    retriever.execute(branch, authorized, snapshots, deadline_monotonic),
                    timeout=remaining,
                )
            except TimeoutError as error:
                raise DeadlineExceeded("retriever timed out") from error
            outcomes.append(
                BranchOutcome(
                    branch.branch_id,
                    branch.requirement,
                    result.state,
                    len(result.items),
                )
            )
            retrieval_results.append(result)
        composition = await self._deps.composer.compose(
            plan,
            tuple(retrieval_results),
            snapshots,
            self._limits.response_bytes,
        )
        # Composer adapters may retain the branch payloads; M01 validates their honest summary.
        expected_status = aggregate_status(
            tuple(outcomes),
            evidence_complete=composition.evidence_complete,
            evidence_partial=composition.evidence_partial,
            needs_disambiguation=plan.needs_disambiguation,
        )
        if expected_status != composition.status:
            raise DependencyUnavailable("composer returned a dishonest status")
        attempt = attempt.advance(AttemptState.COMPOSED)
        post = await self._deps.policy.post_authorize(authorized, composition.payload)
        attempt = attempt.advance(AttemptState.POST_AUTHORIZED)
        await self._deps.policy.revalidate(authorized)
        await self._deps.heads.revalidate(snapshots)
        attempt = attempt.advance(AttemptState.REVALIDATED)
        response = map_response(
            request_id=query.request_id,
            correlation_id=query.correlation_id or query.request_id,
            policy=authorized,
            snapshots=snapshots,
            projection=post.payload,
        )
        self._limits.require_response(response.model_dump_json().encode("utf-8"))
        audit = self._audit_event(query, principal.principal_id, response, post.masked_fields)
        try:
            await self._deps.audit.append_and_acknowledge(audit)
        except Exception as error:
            raise AuditUnavailable("audit acknowledgement failed") from error
        attempt = attempt.advance(AttemptState.AUDIT_ACKNOWLEDGED).advance(AttemptState.RELEASED)
        return response

    def _validate_boundary(self, query: KnowledgeQueryV1, now: datetime) -> None:
        query_bytes = len((query.text_query or "").encode("utf-8"))
        self._limits.require_request(
            body_bytes=len(query.model_dump_json().encode("utf-8")),
            query_bytes=query_bytes,
            scopes=len(query.scope_keys),
            top_k=query.top_k,
            page_size=query.page_size,
        )
        remaining = (query.deadline - now).total_seconds()
        if remaining <= 0:
            raise DeadlineExceeded("deadline already expired")
        if remaining > self._limits.deadline_seconds:
            raise BudgetExceeded("deadline exceeds the accepted boundary")

    @staticmethod
    def _request_hash(query: KnowledgeQueryV1) -> str:
        material = query.model_dump(
            mode="json",
            exclude={"request_id", "correlation_id", "cursor", "deadline"},
        )
        encoded = json.dumps(material, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    def _require_active(self, deadline_monotonic: float) -> None:
        if self._deps.runtime.cancelled():
            raise Cancelled("request cancelled")
        if self._deps.runtime.monotonic() >= deadline_monotonic:
            raise DeadlineExceeded("deadline expired")

    def _audit_event(
        self,
        query: KnowledgeQueryV1,
        principal_id: str,
        response: GovernedKnowledgeResponseV1,
        masked_fields: tuple[str, ...],
    ) -> KnowledgeAccessAuditMetadataV1:
        return KnowledgeAccessAuditMetadataV1(
            event_id=uuid5(NAMESPACE_URL, f"l4-m01:{query.request_id}:audit"),
            request_id=query.request_id,
            correlation_id=query.correlation_id or query.request_id,
            principal_id=principal_id,
            organization_id=query.organization_id,
            purpose=query.purpose,
            policy_decision_id=response.policy_decision.decision_id,
            policy_checksum=response.policy_decision.policy_checksum,
            snapshot_refs=tuple(
                AuditSnapshotRefV1(
                    scope_key=item.scope_key,
                    manifest_id=item.manifest_id,
                    manifest_version=item.manifest_version,
                )
                for item in response.snapshot_bindings
            ),
            modalities=(),
            safe_asset_ids=(),
            outcome=response.status,
            duration_ms=0,
            mask_count=len(masked_fields),
            occurred_at=self._deps.runtime.now(),
        )


__all__ = ["ExecuteDependencies", "ExecuteKnowledgeQuery"]
