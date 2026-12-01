"""Deterministic atomic-publication gate decisions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from .errors import PublicationRejected
from .values import ChangeType

MAX_CANDIDATE_AGE = timedelta(seconds=900)


@dataclass(frozen=True, slots=True)
class PublicationGates:
    validation_succeeded: bool
    discovery_succeeded: bool
    candidate_ready: bool
    snapshots_match: bool
    adapter_enabled: bool
    breaking_acknowledged: bool = False


@dataclass(frozen=True, slots=True)
class PublicationDecision:
    candidate_id: UUID
    change_type: ChangeType
    create_manifest: bool
    create_reference: bool
    required_effects: tuple[str, ...]


def decide_publication(
    *,
    candidate_id: UUID,
    change_type: ChangeType,
    candidate_created_at: datetime,
    now: datetime,
    gates: PublicationGates,
) -> PublicationDecision:
    required = (
        gates.validation_succeeded,
        gates.discovery_succeeded,
        gates.candidate_ready,
        gates.snapshots_match,
        gates.adapter_enabled,
    )
    if not all(required):
        raise PublicationRejected("mandatory publication gate failed")
    if now - candidate_created_at > MAX_CANDIDATE_AGE:
        raise PublicationRejected("candidate is older than 900 seconds")
    if change_type is ChangeType.BREAKING and not gates.breaking_acknowledged:
        raise PublicationRejected("breaking change requires acknowledgement")
    if change_type is ChangeType.NO_CHANGE:
        return PublicationDecision(candidate_id, change_type, False, False, ("receipt",))
    return PublicationDecision(
        candidate_id,
        change_type,
        True,
        True,
        ("m01_config", "manifest", "reference", "audit", "outbox", "receipt"),
    )
