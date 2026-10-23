"""Immutable manifest candidate and published manifest values."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from .eligibility import EligibilityDecision, require_publishable
from .errors import InvalidTransition
from .values import ChangeType

INLINE_LIMIT = 10 * 1024 * 1024


class CandidateState(StrEnum):
    READY = "READY"
    PUBLISHED = "PUBLISHED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True, slots=True)
class StructureLocation:
    byte_size: int
    checksum: str
    inline: bytes | None = None
    artefact_uri: str | None = None

    def __post_init__(self) -> None:
        if self.byte_size <= INLINE_LIMIT and self.inline is None:
            raise ValueError("small structure must be inline")
        if self.byte_size > INLINE_LIMIT and not self.artefact_uri:
            raise ValueError("large structure requires an immutable artefact")
        if self.inline is not None and self.artefact_uri is not None:
            raise ValueError("structure location must be exactly one representation")


@dataclass(frozen=True, slots=True)
class ManifestCandidate:
    candidate_id: UUID
    source_id: UUID
    config_version_id: UUID
    discovery_run_id: UUID
    structure: StructureLocation
    fingerprint: str
    change_type: ChangeType
    created_at: datetime
    state: CandidateState = CandidateState.READY
    asset_eligibility: tuple[EligibilityDecision, ...] = ()
    provenance: dict[str, Any] | None = None
    policy_version: str = ""

    def publish(self) -> ManifestCandidate:
        if self.state is not CandidateState.READY:
            raise InvalidTransition("only a ready candidate can publish")
        require_publishable(self.asset_eligibility)
        return replace(self, state=CandidateState.PUBLISHED)


@dataclass(frozen=True, slots=True)
class SourceManifest:
    manifest_id: UUID
    source_id: UUID
    version: int
    candidate_id: UUID
    fingerprint: str
    published_at: datetime | None = None
    current: bool = True
    superseded_at: datetime | None = None

    def supersede(self, at: datetime) -> SourceManifest:
        if not self.current:
            raise InvalidTransition("a superseded manifest is immutable")
        return replace(self, current=False, superseded_at=at)


def next_manifest_version(current: SourceManifest | None) -> int:
    return 1 if current is None else current.version + 1
