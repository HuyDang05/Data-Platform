"""Compose L3-M02 use cases and adapters behind the exact public ports.

No business HTTP route is created. Writes/visibility use the writer session; search uses the
reader session. Authority (references, checkpoint, completed receipt) comes from L3-M04 ports.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from data_platform.layer3_storage.m02_vector_index.application import (
    ApplyVectorVisibility,
    DescribeServingProfiles,
    ReadChunkContent,
    ReconcileArtifact,
    SearchContext,
    SearchDense,
    SearchLexical,
    WriteVectorPage,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.audit import SqlAuditSink
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.dense_exact import (
    SqlExactDenseSearch,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.dense_hnsw import (
    SqlHnswDenseSearch,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.lexical_search import (
    SqlLexicalSearch,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.membership import (
    SqlVisibilityRepository,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.repositories import (
    SqlVectorRepository,
)
from data_platform.layer3_storage.m02_vector_index.ports import (
    CapabilityState,
    CheckpointPort,
    CompletedReceiptPort,
    OwnerRootVerifier,
    ReferenceValidationPort,
    VectorPageSource,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    ChunkContentRequestV1,
    ChunkContentResultV1,
    ServingProfilesRequestV1,
    ServingProfilesResultV1,
    VectorSearchRequestV1,
    VectorSearchResponseV1,
    VectorVisibilityCommandV1,
    VectorVisibilityResultV1,
    VectorWriteRequestV1,
    VectorWriteResultV1,
)
from data_platform.layer3_storage.m02_vector_index.workers.tasks import VectorArtifactMaterializer

SessionFactory = Callable[[], Session]


class _WriteAdapter:
    def __init__(
        self,
        sessions: SessionFactory,
        references: ReferenceValidationPort,
        owner_roots: OwnerRootVerifier,
    ) -> None:
        self._sessions = sessions
        self._references = references
        self._owner_roots = owner_roots

    def write(self, request: VectorWriteRequestV1) -> VectorWriteResultV1:
        with self._sessions() as session:
            repository = SqlVectorRepository(session)
            return WriteVectorPage(
                repository,
                self._references,
                SqlAuditSink(session),
                ReconcileArtifact(repository, self._owner_roots),
            ).execute(request)


class _VisibilityAdapter:
    def __init__(self, sessions: SessionFactory, receipts: CompletedReceiptPort) -> None:
        self._sessions = sessions
        self._receipts = receipts

    def apply(self, command: VectorVisibilityCommandV1) -> VectorVisibilityResultV1:
        with self._sessions() as session:
            return ApplyVectorVisibility(
                SqlVisibilityRepository(session), self._receipts, SqlAuditSink(session)
            ).execute(command)


class _SearchAdapter:
    def __init__(
        self, sessions: SessionFactory, capability: CapabilityState, *, ef_search: int = 100
    ) -> None:
        self._sessions = sessions
        self._capability = capability
        self._ef_search = ef_search

    def search(self, request: VectorSearchRequestV1) -> VectorSearchResponseV1:
        with self._sessions() as session:
            context = SearchContext(
                SqlVectorRepository(session), self._capability, SqlAuditSink(session)
            )
            if request.query.mode == "LEXICAL":
                return SearchLexical(context, SqlLexicalSearch(session)).execute(request)
            approximate = None
            if self._capability.hnsw_parity_gate_passed:
                approximate = SqlHnswDenseSearch(
                    session,
                    ef_search=self._ef_search,
                    strict_iterative=self._capability.dense_mode == "HNSW_STRICT_ITERATIVE",
                )
            return SearchDense(context, SqlExactDenseSearch(session), approximate).execute(request)

    def describe(self, request: ServingProfilesRequestV1) -> ServingProfilesResultV1:
        """``VectorProfileCatalogPortV1``: serving profiles of one visible manifest."""
        with self._sessions() as session:
            context = SearchContext(
                SqlVectorRepository(session), self._capability, SqlAuditSink(session)
            )
            return DescribeServingProfiles(context).execute(request)

    def read_content(self, request: ChunkContentRequestV1) -> ChunkContentResultV1:
        """``ChunkContentPortV1``: masked source spans of exact, visible chunks."""
        with self._sessions() as session:
            context = SearchContext(
                SqlVectorRepository(session), self._capability, SqlAuditSink(session)
            )
            return ReadChunkContent(context).execute(request)


@dataclass(frozen=True, slots=True)
class VectorIndexComposition:
    write: _WriteAdapter
    visibility: _VisibilityAdapter
    search: _SearchAdapter
    capability: CapabilityState
    materializer: VectorArtifactMaterializer | None = None


def compose_vector_index(
    *,
    writer_sessions: SessionFactory,
    reader_sessions: SessionFactory,
    reference_validation: ReferenceValidationPort,
    completed_receipts: CompletedReceiptPort,
    owner_roots: OwnerRootVerifier,
    capability: CapabilityState,
    page_source: VectorPageSource | None = None,
    checkpoint: CheckpointPort | None = None,
    hnsw_ef_search: int = 100,
) -> VectorIndexComposition:
    write = _WriteAdapter(writer_sessions, reference_validation, owner_roots)
    materializer = (
        VectorArtifactMaterializer(page_source, write, checkpoint)
        if page_source is not None and checkpoint is not None
        else None
    )
    return VectorIndexComposition(
        write=write,
        visibility=_VisibilityAdapter(writer_sessions, completed_receipts),
        search=_SearchAdapter(reader_sessions, capability, ef_search=hnsw_ef_search),
        capability=capability,
        materializer=materializer,
    )


__all__ = ["VectorIndexComposition", "compose_vector_index"]
