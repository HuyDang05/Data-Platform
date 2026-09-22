"""Read stored fingerprints and evidence versions for a review freshness check."""

from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from data_platform.layer1.domain.review_freshness import FreshnessResult, evaluate_review_freshness
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.domain.review_task import ReviewTask


def inspect_task_freshness(unit: object, task: ReviewTask) -> FreshnessResult:
    run = unit.load_classification_run(task.tenant_id, task.classification_run_id)  # type: ignore[attr-defined]
    proposal = unit.load_annotation_proposal(task.tenant_id, task.classification_run_id)  # type: ignore[attr-defined]
    claims = tuple(unit.list_semantic_claims(task.tenant_id, task.classification_run_id))  # type: ignore[attr-defined]
    verified = tuple(
        unit.list_verified_annotations(  # type: ignore[attr-defined]
            task.tenant_id, task.asset_id, task.asset_version
        )
    )
    evidence_items = _context_evidence(unit, task, run)
    current_fields = _field_names(unit, task.tenant_id, task.asset_id, _latest_version(unit, task))
    task_fields = _field_names(unit, task.tenant_id, task.asset_id, task.asset_version)
    proposal_id = None
    if proposal is not None and proposal.get("proposal_id") is not None:
        proposal_id = UUID(str(proposal["proposal_id"]))
    return evaluate_review_freshness(
        task,
        current_proposal_id=proposal_id,
        evidence_items=evidence_items,
        claims=claims,
        verified=verified,
        current_asset_version=_latest_version(unit, task),
        changed_field_paths=tuple(sorted(set(current_fields) ^ set(task_fields))),
    )


def persist_stale_if_needed(unit: object, task: ReviewTask) -> ReviewTask:
    if task.status is ReviewTaskStatus.STALE:
        return task
    stored = unit.persist_review_task(task.apply_stale(), expected_version=task.version)  # type: ignore[attr-defined]
    return stored


def _latest_version(unit: object, task: ReviewTask) -> int:
    versions = getattr(unit, "versions", None)
    if isinstance(versions, Mapping):
        numbers = [
            number
            for (asset_id, number) in versions
            if asset_id == task.asset_id
        ]
        if numbers:
            return max(int(number) for number in numbers)
    return task.asset_version


def _field_names(
    unit: object, tenant_id: str, asset_id: UUID, asset_version: int
) -> tuple[str, ...]:
    listing = getattr(unit, "list_asset_field_names", None)
    if not callable(listing):
        return ()
    return tuple(listing(tenant_id, asset_id, asset_version))


def _context_evidence(
    unit: object, task: ReviewTask, run: object
) -> tuple[Mapping[str, object], ...]:
    package_id = getattr(getattr(run, "versions", None), "context_package_id", None)
    if package_id is None:
        return ()
    payload = unit.get_context_package_payload(task.tenant_id, package_id)  # type: ignore[attr-defined]
    if not isinstance(payload, Mapping):
        return ()
    raw = payload.get("evidence") or ()
    return tuple(item for item in raw if isinstance(item, Mapping))
