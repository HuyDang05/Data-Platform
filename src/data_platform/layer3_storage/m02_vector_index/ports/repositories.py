"""Persistence protocols owned by the L3-M02 application boundary."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from data_platform.layer3_storage.m02_vector_index.domain.chunks import ChunkVersion
from data_platform.layer3_storage.m02_vector_index.domain.dense import DenseProfile, DenseRow
from data_platform.layer3_storage.m02_vector_index.domain.identities import (
    ArtifactKey,
    ChunkKey,
    PageKey,
)
from data_platform.layer3_storage.m02_vector_index.domain.lexical import (
    LexicalProfile,
    LexicalVector,
    VocabularyTerm,
)
from data_platform.layer3_storage.m02_vector_index.domain.materialization import (
    PageReceipt,
    VectorArtifactVersion,
)
from data_platform.layer3_storage.m02_vector_index.domain.membership import (
    CurrentScopeProjection,
    ManifestBinding,
    VectorMembership,
)


@dataclass(frozen=True, slots=True)
class StoredProfile:
    """One immutable profile; exactly one of ``dense``/``lexical`` is set."""

    organization_id: str
    profile_root: str
    profile_id: str
    kind: str
    profile_checksum: str
    tokenizer_root: str | None
    preprocessing_root: str | None
    masking_root: str | None
    dense: DenseProfile | None = None
    lexical: LexicalProfile | None = None
    model_id: str | None = None
    model_revision: str | None = None
    execution_kind: str | None = None

    def __post_init__(self) -> None:
        if (self.kind == "DENSE") != (self.dense is not None) or (self.kind == "LEXICAL") != (
            self.lexical is not None
        ):
            raise ValueError("stored profile kind and payload differ")


@dataclass(frozen=True, slots=True)
class ArtifactItem:
    """Owner position of one materialized item inside its artifact (for owner-root replay)."""

    item_kind: str
    item_id: str
    item_version: int
    ordinal: int
    owner_checksum: str


@dataclass(frozen=True, slots=True)
class PageContent:
    """Validated domain content of one page; written atomically with its receipt."""

    manifest: ManifestBinding
    chunks: tuple[ChunkVersion, ...] = ()
    profile: StoredProfile | None = None
    vocabulary: tuple[VocabularyTerm, ...] = ()
    dense_rows: tuple[DenseRow, ...] = ()
    lexical_rows: tuple[LexicalVector, ...] = ()
    items: tuple[ArtifactItem, ...] = field(default=())


@dataclass(frozen=True, slots=True)
class PageCommitResult:
    inserted_count: int
    unchanged_count: int


class VectorWriteRepository(Protocol):
    def get_page(self, key: PageKey) -> PageReceipt | None: ...

    def get_artifact(
        self, organization_id: str, artifact_id: str, artifact_version: int
    ) -> VectorArtifactVersion | None: ...

    def get_profile(self, organization_id: str, profile_root: str) -> StoredProfile | None: ...

    def existing_chunks(
        self, organization_id: str, keys: tuple[ChunkKey, ...]
    ) -> frozenset[ChunkKey]: ...

    def commit_page(
        self,
        artifact: VectorArtifactVersion,
        receipt: PageReceipt,
        content: PageContent,
    ) -> PageCommitResult: ...

    def record_artifact_failure(
        self, artifact: VectorArtifactVersion, manifest: ManifestBinding
    ) -> None: ...


class ReconciliationRepository(Protocol):
    def get_artifact(
        self, organization_id: str, artifact_id: str, artifact_version: int
    ) -> VectorArtifactVersion | None: ...

    def list_page_receipts(self, key: ArtifactKey) -> tuple[PageReceipt, ...]: ...

    def list_artifact_items(self, key: ArtifactKey) -> tuple[ArtifactItem, ...]: ...

    def save_artifact_state(self, artifact: VectorArtifactVersion) -> None: ...


class VisibilityRepository(Protocol):
    def get_projection(
        self, organization_id: str, scope_key: str
    ) -> CurrentScopeProjection | None: ...

    def get_manifest(
        self, organization_id: str, manifest_id: str, manifest_version: int
    ) -> ManifestBinding | None: ...

    def manifest_artifact_states(
        self, organization_id: str, manifest_id: str, manifest_version: int
    ) -> tuple[str, ...]: ...

    def list_memberships(
        self, organization_id: str, scope_key: str
    ) -> tuple[VectorMembership, ...]: ...

    def apply_projection(
        self,
        projection: CurrentScopeProjection,
        memberships: tuple[VectorMembership, ...],
        *,
        expected_projection_version: int,
        command_id: str,
        command_checksum: str,
    ) -> None: ...

    def get_command(self, command_id: str) -> tuple[str, int] | None: ...


@dataclass(frozen=True, slots=True)
class HitMetadata:
    chunk_id: str
    chunk_version: int
    artifact_id: str
    artifact_version: int
    artifact_checksum: str
    classification: str
    asset_id: str | None
    document_id: str | None
    document_type: str | None
    citation_map_id: str
    citation_map_version: int
    citation_checksum: str
    evidence_reference_ids: tuple[str, ...]
    membership_state: str


@dataclass(frozen=True, slots=True)
class ChunkContentRow:
    """Masked rendered text and citation map of one visible chunk member."""

    chunk_id: str
    chunk_version: int
    artifact_id: str
    artifact_version: int
    classification: str
    asset_id: str | None
    document_id: str | None
    document_type: str | None
    text_masked: str
    text_checksum: str
    citation_map_id: str
    citation_map_version: int
    citation_checksum: str
    citation_map: dict[str, Any]


class SearchReadRepository(Protocol):
    def get_projection(
        self, organization_id: str, scope_key: str
    ) -> CurrentScopeProjection | None: ...

    def get_manifest(
        self, organization_id: str, manifest_id: str, manifest_version: int
    ) -> ManifestBinding | None: ...

    def get_profile(self, organization_id: str, profile_root: str) -> StoredProfile | None: ...

    def load_hit_metadata(
        self,
        organization_id: str,
        manifest_id: str,
        manifest_version: int,
        keys: tuple[ChunkKey, ...],
    ) -> dict[ChunkKey, HitMetadata]: ...

    def serving_profiles(
        self,
        organization_id: str,
        manifest_id: str,
        manifest_version: int,
        membership_states: tuple[str, ...],
    ) -> tuple[tuple[StoredProfile, int], ...]: ...

    def load_chunk_content(
        self,
        organization_id: str,
        manifest_id: str,
        manifest_version: int,
        membership_states: tuple[str, ...],
        keys: tuple[ChunkKey, ...],
    ) -> dict[ChunkKey, ChunkContentRow]: ...


__all__ = [
    "ArtifactItem",
    "ChunkContentRow",
    "HitMetadata",
    "PageCommitResult",
    "PageContent",
    "ReconciliationRepository",
    "SearchReadRepository",
    "StoredProfile",
    "VectorWriteRepository",
    "VisibilityRepository",
]
