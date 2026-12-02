"""Advance L3-M04 current heads and drive store visibility (activate / revoke).

Invariant: **an M04 head never points to a manifest that is not visible in every store that
materialized it.** For each scope the newest COMPLETED + PUBLISHED manifest above the head is
activated in every store whose route was VERIFIED in its completion receipt, and only then is the
M04 head moved with a compare-and-set. Each store projection is itself a monotonic CAS (it
rejects a stale previous version or a regression), so concurrent or replayed advances converge:
a lost race or a crash leaves a store at most *ahead* of the M04 head, never behind it, and the
next run completes the move.

A head whose manifest the owner revoked is revoked in every store that shows it; the M04 head is
kept (it resolves as ``REVOKED``) until a newer manifest completes and replaces it.

Stores without a route for the new manifest are not touched: reads are pinned to the M04 head
token, so an older projection left there is never served as current.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Literal

from ...domain.manifests import canonical_hash
from ...domain.membership import HeadCandidate, MaterializedHead, advance_head
from ...ports.coordination import UnitOfWorkFactory
from ...public.v1.visibility import (
    StoreProjectionV1,
    StoreVisibilityRequestV1,
    StoreVisibilityV1,
)

Clock = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(UTC)


def visibility_request(
    store_module: str,
    action: Literal["ACTIVATE", "REVOKE"],
    target: HeadCandidate | MaterializedHead,
    current: StoreProjectionV1,
    now: datetime,
) -> StoreVisibilityRequestV1:
    body = (
        store_module,
        action,
        target.organization_id,
        target.scope_key,
        target.manifest_id,
        target.manifest_version,
        target.manifest_checksum,
        target.receipt_id,
        target.receipt_checksum,
        current.manifest_version,
        current.projection_version,
    )
    return StoreVisibilityRequestV1(
        action=action,
        command_id=canonical_hash("L3-M04-VISIBILITY-COMMAND-V1", body)[:64],
        command_checksum=canonical_hash("L3-M04-VISIBILITY-BODY-V1", body),
        organization_id=target.organization_id,
        correlation_id=f"head:{target.scope_key}:{target.manifest_version}"[:512],
        scope_key=target.scope_key,
        manifest_id=target.manifest_id,
        manifest_version=target.manifest_version,
        manifest_checksum=target.manifest_checksum,
        receipt_id=target.receipt_id,
        receipt_checksum=target.receipt_checksum,
        expected_previous_manifest_version=current.manifest_version,
        expected_projection_version=current.projection_version,
        issued_at=now,
    )


class PublishHeads:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        stores: Sequence[StoreVisibilityV1],
        *,
        batch: int = 50,
        clock: Clock = _utc_now,
    ) -> None:
        self._uow = unit_of_work
        # A live sequence: the runtime registers stores after composing M04.
        self._stores = stores
        self._batch = batch
        self._clock = clock

    def execute(self) -> dict[str, object]:
        with self._uow() as repository:
            candidates = repository.head_candidates(self._batch)
        advanced = deferred = 0
        errors: list[str] = []
        for candidate in candidates:
            code = self._advance(candidate)
            if code is None:
                advanced += 1
            else:
                deferred += 1
                errors.append(f"{candidate.scope_key}:{code}"[:160])
        with self._uow() as repository:
            revoked_heads = repository.revoked_heads(self._batch)
        revoked = 0
        for head in revoked_heads:
            code = self._revoke(head)
            if code is None:
                revoked += 1
            else:
                errors.append(f"{head.scope_key}:{code}"[:160])
        with self._uow() as repository:
            current_heads = repository.current_heads(self._batch)
        healed = 0
        for head in current_heads:
            count, codes = self._heal(head)
            healed += count
            errors.extend(f"{head.scope_key}:{code}"[:160] for code in codes)
        return {
            "candidates": len(candidates),
            "advanced": advanced,
            "deferred": deferred,
            "revoked": revoked,
            "healed": healed,
            "errors": errors[:20],
        }

    def _heal(self, head: MaterializedHead) -> tuple[int, list[str]]:
        """Re-activate the current head in a store whose projection fell behind it.

        Normally a store is at the head or (after a lost head CAS) ahead of it. A store behind
        the head lost its projection (e.g. restored from an empty volume); after an operator
        REPAIR re-sent its routes, activating the unchanged head restores the invariant.
        """
        with self._uow() as repository:
            stores = set(repository.verified_stores(head.receipt_id))
        healed, codes = 0, []
        for store in self._stores:
            if store.store_module not in stores:
                continue
            current = store.current(head.organization_id, head.scope_key)
            if current.manifest_id == head.manifest_id or (
                (current.manifest_version or 0) > head.manifest_version
            ):
                continue
            outcome = store.apply(
                visibility_request(store.store_module, "ACTIVATE", head, current, self._clock())
            )
            if outcome.status == "FAILED":
                codes.append(f"{store.store_module}:{outcome.safe_error_code or 'HEAL_FAILED'}")
            else:
                healed += 1
        return healed, codes

    def _advance(self, candidate: HeadCandidate) -> str | None:
        """Returns ``None`` when the head moved, else the safe reason it was deferred."""
        with self._uow() as repository:
            stores = set(repository.verified_stores(candidate.receipt_id))
        by_module = {store.store_module: store for store in self._stores}
        missing = sorted(stores - set(by_module))
        if missing:
            return f"STORE_NOT_COMPOSED:{','.join(missing)}"
        for module in sorted(stores):
            store = by_module[module]
            current = store.current(candidate.organization_id, candidate.scope_key)
            if current.manifest_id == candidate.manifest_id:
                continue  # already visible (a replay after a crash before the head CAS)
            if (current.manifest_version or 0) > candidate.manifest_version:
                return f"{module}:STORE_AHEAD"
            outcome = store.apply(
                visibility_request(module, "ACTIVATE", candidate, current, self._clock())
            )
            if outcome.status == "FAILED":
                return f"{module}:{outcome.safe_error_code or 'VISIBILITY_FAILED'}"
        with self._uow() as repository:
            current_head = repository.get_head(candidate.organization_id, candidate.scope_key)
            updated = advance_head(current_head, candidate)
            if updated is current_head:
                return None  # another run already moved the head at least this far
            if not repository.compare_and_set_head(current_head, updated):
                return "HEAD_CAS_LOST"
        return None

    def _revoke(self, head: MaterializedHead) -> str | None:
        for store in self._stores:
            current = store.current(head.organization_id, head.scope_key)
            if current.manifest_id != head.manifest_id:
                continue  # this store never showed the revoked manifest (or moved on)
            outcome = store.apply(
                visibility_request(store.store_module, "REVOKE", head, current, self._clock())
            )
            if outcome.status == "FAILED":
                return f"{store.store_module}:{outcome.safe_error_code or 'REVOKE_FAILED'}"
        with self._uow() as repository:
            repository.mark_head_revoked(head, self._clock())
        return None


__all__ = ["PublishHeads", "visibility_request"]
