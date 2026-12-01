"""Build the exact owner outcome persisted with an accepted review decision."""

import json
from hashlib import sha256

from data_platform.layer2_processing.m08_quality_review.domain.decisions import ReviewDecision
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask
from data_platform.layer2_processing.m08_quality_review.public.v1.common import (
    ActorAttestationV1,
    ExactRefV1,
)
from data_platform.layer2_processing.m08_quality_review.public.v2 import ReviewOutcomeV2


def _digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def build_review_outcome(
    *,
    organization_id: str,
    task: ReviewTask,
    decision: ReviewDecision,
    input_binding_hash: str,
    principal_roles: frozenset[str],
) -> ReviewOutcomeV2:
    """Create a fully bound, checksum-protected owner command without raw evidence data."""
    patch_ref = None
    if decision.action == "EDIT":
        patch_ref = ExactRefV1(
            id=f"{decision.decision_id}:patch",
            version=1,
            checksum=_digest(decision.patch),
        )
    material: dict[str, object] = {
        "organization_id": organization_id,
        "outcome_id": decision.decision_id,
        "owner_module": task.owner_module,
        "target_id": task.target_id,
        "target_version": task.target_version,
        "target_checksum": task.target_checksum,
        "input_binding_hash": input_binding_hash,
        "generation": task.generation,
        "cancellation_fence": task.cancellation_fence,
        "action": decision.action,
        "patch": decision.patch,
        "actor_id": decision.actor_id,
        "request_hash": decision.request_hash,
    }
    return ReviewOutcomeV2(
        organization_id=organization_id,
        outcome_id=decision.decision_id,
        decision_ref=ExactRefV1(
            id=decision.decision_id,
            version=1,
            checksum=decision.request_hash,
        ),
        owner_module=task.owner_module,
        target_ref=ExactRefV1(
            id=task.target_id,
            version=task.target_version,
            checksum=task.target_checksum,
        ),
        input_binding_hash=input_binding_hash,
        expected_owner_revision=task.target_version,
        generation=task.generation,
        cancellation_fence=task.cancellation_fence,
        action=decision.action,  # type: ignore[arg-type]
        patch_ref=patch_ref,
        actor_attestation=ActorAttestationV1(
            principal_id=decision.actor_id,
            roles=tuple(sorted(principal_roles)),
            scope_ref=ExactRefV1(
                id=organization_id,
                version=1,
                checksum=_digest({"organization_id": organization_id}),
            ),
        ),
        outcome_checksum=_digest(material),
    )


__all__ = ["build_review_outcome"]
