"""Validated modality and semantic candidate identities."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Literal

from .values import Classification, EvidencePointer, Modality, SearchPath, checksum, nonempty


@dataclass(frozen=True, slots=True)
class CandidateIdentity:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    profile_root: str
    chunk_id: str
    chunk_version: int

    def __post_init__(self) -> None:
        for name in ("organization_id", "scope_key", "manifest_id", "chunk_id"):
            nonempty(getattr(self, name), name)
        if self.manifest_version < 1 or self.chunk_version < 1:
            raise ValueError("identity versions must be positive")
        checksum(self.profile_root, "profile_root")

    @property
    def chunk_key(self) -> tuple[str, str, str, int, str, int]:
        """Cross-modality fusion key: the same chunk under one binding, whatever the profile.

        A lexical and a dense profile always have different roots, so fusing on the full identity
        (with ``profile_root``) could never merge a chunk found by both branches (errata to INV08).
        """
        return (
            self.organization_id,
            self.scope_key,
            self.manifest_id,
            self.manifest_version,
            self.chunk_id,
            self.chunk_version,
        )


@dataclass(frozen=True, slots=True)
class CandidateMetadata:
    manifest_checksum: str
    artifact_id: str
    artifact_version: int
    artifact_checksum: str
    membership_state: Literal["CURRENT", "HISTORICAL"]
    classification: Classification
    citation: EvidencePointer
    asset_id: str | None = None
    document_id: str | None = None
    document_type: str | None = None

    def __post_init__(self) -> None:
        checksum(self.manifest_checksum, "manifest_checksum")
        nonempty(self.artifact_id, "artifact_id")
        if self.artifact_version < 1 or self.membership_state not in {"CURRENT", "HISTORICAL"}:
            raise ValueError("artifact version or membership is invalid")
        checksum(self.artifact_checksum, "artifact_checksum")


@dataclass(frozen=True, slots=True)
class ModalityCandidate:
    identity: CandidateIdentity
    metadata: CandidateMetadata
    modality: Modality
    rank: int
    score: float
    search_path: SearchPath

    def __post_init__(self) -> None:
        if not 1 <= self.rank <= 50 or not math.isfinite(self.score):
            raise ValueError("candidate rank or score is invalid")


@dataclass(frozen=True, slots=True)
class SemanticCandidate:
    identity: CandidateIdentity
    metadata: CandidateMetadata
    lexical_rank: int | None = None
    lexical_score: float | None = None
    lexical_search_path: SearchPath | None = None
    dense_rank: int | None = None
    dense_score: float | None = None
    dense_search_path: SearchPath | None = None
    fused_rank: int | None = None
    fused_score: float | None = None
    fusion_owner: Literal["L4_M04_RRF_V1"] | None = None
    hydration_status: Literal["POINTER_ONLY"] = "POINTER_ONLY"

    @classmethod
    def from_modality(cls, value: ModalityCandidate) -> SemanticCandidate:
        if value.modality is Modality.LEXICAL:
            return cls(
                value.identity,
                value.metadata,
                lexical_rank=value.rank,
                lexical_score=value.score,
                lexical_search_path=value.search_path,
            )
        return cls(
            value.identity,
            value.metadata,
            dense_rank=value.rank,
            dense_score=value.score,
            dense_search_path=value.search_path,
        )

    def merge(self, value: ModalityCandidate) -> SemanticCandidate:
        if self.identity.chunk_key != value.identity.chunk_key or self.metadata != value.metadata:
            raise ValueError("cross-list candidate metadata conflicts")
        if value.modality is Modality.LEXICAL:
            if self.lexical_rank is not None:
                raise ValueError("duplicate lexical candidate")
            return replace(
                self,
                lexical_rank=value.rank,
                lexical_score=value.score,
                lexical_search_path=value.search_path,
            )
        if self.dense_rank is not None:
            raise ValueError("duplicate dense candidate")
        return replace(
            self,
            dense_rank=value.rank,
            dense_score=value.score,
            dense_search_path=value.search_path,
        )


def validate_ranked_list(values: tuple[ModalityCandidate, ...], modality: Modality) -> None:
    if [item.rank for item in values] != list(range(1, len(values) + 1)):
        raise ValueError("candidate ranks must be dense and ordered")
    identities = [item.identity for item in values]
    if len(identities) != len(set(identities)) or any(
        item.modality is not modality for item in values
    ):
        raise ValueError("candidate list has duplicate identity or wrong modality")


__all__ = [
    "CandidateIdentity",
    "CandidateMetadata",
    "ModalityCandidate",
    "SemanticCandidate",
    "validate_ranked_list",
]
