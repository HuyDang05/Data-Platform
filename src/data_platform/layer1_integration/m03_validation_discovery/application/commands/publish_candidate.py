"""Atomic publication orchestration and deterministic replay result."""

from __future__ import annotations

from datetime import datetime

from ...contracts.v1 import M03PublicationFactV1
from ...domain.eligibility import require_publishable
from ...domain.manifests import ManifestCandidate
from ...domain.publication import PublicationDecision, PublicationGates, decide_publication
from ..ports.publication import AtomicPublicationCoordinator


def publish_candidate(
    *,
    candidate: ManifestCandidate,
    fact: M03PublicationFactV1,
    gates: PublicationGates,
    now: datetime,
    coordinator: AtomicPublicationCoordinator,
    participant: object,
) -> PublicationDecision:
    require_publishable(candidate.asset_eligibility)
    decision = decide_publication(
        candidate_id=candidate.candidate_id,
        change_type=candidate.change_type,
        candidate_created_at=candidate.created_at,
        now=now,
        gates=gates,
    )
    if decision.create_manifest:
        coordinator.publish(fact, participant)
    return decision
