"""Final policy and snapshot authority revalidation."""

from __future__ import annotations

from typing import Literal, cast

from ..domain.revalidation import revalidation_outcome
from ..public.v1 import AuthorizedQueryContextV1, PinStateV1, RevalidationResultV1
from ..public.v1.revalidation import AuthorityState
from .ports import Clock, PolicySnapshotReader, SnapshotAuthorityReader


class RevalidateAuthority:
    def __init__(
        self, policies: PolicySnapshotReader, snapshots: SnapshotAuthorityReader, clock: Clock
    ) -> None:
        self._policies = policies
        self._snapshots = snapshots
        self._clock = clock

    async def execute(self, context: AuthorizedQueryContextV1) -> RevalidationResultV1:
        revision, checksum, state = await self._policies.observe(context.policy_id)
        pin_map = await self._snapshots.observe_pins(context.organization_id, context.manifest_ids)
        expired = self._clock.now() >= context.deadline_at
        outcome, reason = revalidation_outcome(
            policy_state=state,
            pin_states=tuple(pin_map.values()),
            attempt_number=context.attempt_number,
            expired=expired,
        )
        return RevalidationResultV1(
            request_id=context.request_id,
            attempt_id=context.attempt_id,
            attempt_number=context.attempt_number,
            policy_id=context.policy_id,
            observed_policy_revision=revision,
            observed_policy_checksum=checksum,
            policy_state=cast(AuthorityState, state),
            pin_states=tuple(
                PinStateV1(manifest_id=key, state=cast(AuthorityState, value))
                for key, value in sorted(pin_map.items())
            ),
            outcome=cast(Literal["RELEASE", "RETRY_WHOLE_REQUEST", "DENY"], outcome),
            reason_code=reason,
            observed_at=self._clock.now(),
        )
