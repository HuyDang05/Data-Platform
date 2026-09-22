"""Impact-based review freshness. Unrelated schema fields do not stale every annotation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from data_platform.layer1.domain.decision_package import _evidence_stale
from data_platform.layer1.domain.review_task import ReviewTask


class FreshnessCode(StrEnum):
    CURRENT = "CURRENT"
    EVIDENCE_STALE = "EVIDENCE_STALE"
    ASSET_VERSION_STALE = "ASSET_VERSION_STALE"
    PROPOSAL_VERSION_STALE = "PROPOSAL_VERSION_STALE"


@dataclass(frozen=True, slots=True)
class FreshnessResult:
    code: FreshnessCode
    stale: bool
    impacted_verified_paths: tuple[str, ...]


def _field_path(item: Mapping[str, object]) -> str:
    return str(
        item.get("target_field_path")
        or item.get("field_path")
        or item.get("field_name")
        or item.get("claim_type")
        or ""
    ).strip()


def impacted_verified_paths(
    verified: Sequence[Mapping[str, object]],
    *,
    changed_field_paths: Sequence[str],
) -> tuple[str, ...]:
    changed = {path for path in changed_field_paths if path}
    if not changed:
        return ()
    return tuple(
        path
        for item in verified
        if (path := _field_path(item)) and path in changed
    )


def evaluate_review_freshness(
    task: ReviewTask,
    *,
    current_input_fingerprint: str | None = None,
    current_evidence_fingerprint: str | None = None,
    current_proposal_id: UUID | None = None,
    evidence_items: Sequence[Mapping[str, object]] = (),
    claims: Sequence[Mapping[str, object]] = (),
    verified: Sequence[Mapping[str, object]] = (),
    current_asset_version: int | None = None,
    changed_field_paths: Sequence[str] = (),
) -> FreshnessResult:
    claim_paths = {_field_path(item) for item in claims if _field_path(item)}
    verified_paths = {_field_path(item) for item in verified if _field_path(item)}
    impacted = impacted_verified_paths(verified, changed_field_paths=changed_field_paths)
    if any(_evidence_stale(item, task.asset_version) for item in evidence_items):
        return FreshnessResult(FreshnessCode.EVIDENCE_STALE, True, impacted)
    if (
        current_evidence_fingerprint is not None
        and current_evidence_fingerprint != task.evidence_fingerprint
    ):
        return FreshnessResult(FreshnessCode.EVIDENCE_STALE, True, impacted)
    if current_proposal_id is not None and current_proposal_id != task.proposal_id:
        return FreshnessResult(FreshnessCode.PROPOSAL_VERSION_STALE, True, impacted)
    if (
        current_input_fingerprint is not None
        and current_input_fingerprint != task.input_fingerprint
    ):
        return FreshnessResult(FreshnessCode.ASSET_VERSION_STALE, True, impacted)
    if current_asset_version is not None and current_asset_version > task.asset_version:
        relevant = set(changed_field_paths) & (claim_paths | verified_paths)
        if relevant:
            return FreshnessResult(
                FreshnessCode.ASSET_VERSION_STALE,
                True,
                impacted_verified_paths(verified, changed_field_paths=tuple(relevant)),
            )
        return FreshnessResult(FreshnessCode.CURRENT, False, ())
    return FreshnessResult(FreshnessCode.CURRENT, False, impacted)
