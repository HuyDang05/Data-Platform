"""PRE authorization and context issuance."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ..domain.decisions import decide_pre
from ..domain.fingerprints import fingerprint
from ..domain.grants import GrantSet, Obligation
from ..domain.policies import Policy
from ..public.v1 import (
    AuthorizedQueryContextV1,
    PolicyDecisionV1,
    TypedGrantSetV1,
    VerifiedPrincipalV1,
)
from .ports import Clock, PolicySnapshotReader


@dataclass(frozen=True, slots=True)
class PreAuthorizeRequest:
    request_id: str
    attempt_id: str
    attempt_number: int
    organization_id: str
    purpose: str
    requested_grants: TypedGrantSetV1
    snapshot_mode: str
    manifest_ids: tuple[str, ...]
    deadline_at: datetime


class PreAuthorize:
    def __init__(self, policies: PolicySnapshotReader, clock: Clock) -> None:
        self._policies = policies
        self._clock = clock

    async def execute(
        self, principal: VerifiedPrincipalV1, request: PreAuthorizeRequest
    ) -> tuple[PolicyDecisionV1 | None, AuthorizedQueryContextV1 | None, str]:
        if request.organization_id != principal.organization_id:
            return None, None, "ORGANIZATION_CONCEALED"
        snapshot = await self._policies.read_active(principal.organization_id)
        if snapshot is None:
            return None, None, "POLICY_MISSING"
        grants = _grant(snapshot.grants)
        policy = Policy(
            snapshot.policy_id,
            snapshot.revision,
            snapshot.checksum,
            snapshot.organization_id,
            snapshot.effective_from,
            snapshot.effective_until,
            snapshot.active,
            snapshot.revoked_at,
            snapshot.purposes,
            grants,
            tuple(
                Obligation(item.obligation_id, item.kind, item.method_ref, item.required)
                for item in snapshot.obligations
            ),
        )
        outcome = decide_pre(
            organization_id=principal.organization_id,
            purpose=request.purpose,
            requested=_grant(request.requested_grants),
            policy=policy,
            now=self._clock.now(),
        )
        effective = _public_grant(outcome.grants)
        decision = PolicyDecisionV1(
            request_id=request.request_id,
            attempt_id=request.attempt_id,
            policy=snapshot,
            decision=outcome.decision.value,
            reason_code=outcome.reason_code,
            effective_grants=effective,
            obligations=snapshot.obligations if outcome.decision.value != "DENY" else (),
        )
        if outcome.decision.value == "DENY":
            return decision, None, outcome.reason_code
        payload = {
            "request_id": request.request_id,
            "attempt_id": request.attempt_id,
            "attempt_number": request.attempt_number,
            "principal_id": principal.principal_id,
            "organization_id": principal.organization_id,
            "purpose": request.purpose,
            "policy_id": snapshot.policy_id,
            "policy_revision": snapshot.revision,
            "policy_checksum": snapshot.checksum,
            "decision": outcome.decision.value,
            **effective.model_dump(mode="json"),
            "snapshot_mode": request.snapshot_mode,
            "manifest_ids": request.manifest_ids,
            "obligation_ids": tuple(item.obligation_id for item in snapshot.obligations),
        }
        context = AuthorizedQueryContextV1(
            **payload,
            issued_at=self._clock.now(),
            deadline_at=request.deadline_at,
            context_fingerprint=fingerprint(payload),
        )
        return decision, context, outcome.reason_code


def _grant(value: TypedGrantSetV1) -> GrantSet:
    return GrantSet(**value.model_dump())


def _public_grant(value: GrantSet) -> TypedGrantSetV1:
    return TypedGrantSetV1(**{field: getattr(value, field) for field in value.__dataclass_fields__})
