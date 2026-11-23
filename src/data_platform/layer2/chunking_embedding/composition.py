"""Explicit M07 composition; importing the module performs no global mount."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .application.commands.build_embedding_sets import BuildEmbeddingSets
from .application.commands.execute_chunk_step import (
    ExecuteChunkStep,
    chunk_policy_ref,
    lexical_profile_ref,
)
from .application.queries.prepare_query import PrepareQuery
from .application.queries.read_results import ReadChunkingResults
from .application.queries.search_chunks import SearchChunks
from .infrastructure.materialization_reader import build_materialization_reader
from .infrastructure.policy_catalog import StaticM07PolicyCatalog
from .infrastructure.profile_registry import ProfileRegistration, ProfileRegistry
from .infrastructure.tokenizer import FakeTokenizer
from .infrastructure.tokenizer.unicode_word import UnicodeWordTokenizer
from .infrastructure.upstream import NormalizationChunkingAdapter, SemanticBatchAdapter
from .ports.pipeline import DenseEncoderPort, PolicyCatalogPort, StoreUnitOfWorkFactory
from .public.v1.registry import M07RegistryV1
from .public.v1.service import M07ServiceV1
from .public.v2.reader import AuthorizedMaterializationReaderV2


@dataclass(frozen=True, slots=True)
class M07Composition:
    service: M07ServiceV1
    registry: M07RegistryV1
    tokenizer: Any
    exact_contracts_composed: bool


def compose_m07(
    *,
    handlers: dict[str, Any] | None = None,
    registrations: tuple[ProfileRegistration, ...] = (),
    tokenizer: Any | None = None,
    exact_contracts_composed: bool = False,
) -> M07Composition:
    registry = ProfileRegistry(registrations)
    return M07Composition(
        M07ServiceV1(**(handlers or {})),
        M07RegistryV1(registry),
        tokenizer or FakeTokenizer(),
        exact_contracts_composed,
    )


@dataclass(frozen=True, slots=True)
class ChunkingEmbeddingRuntime:
    """End-to-end M07: step execution, corpus embedding sets, reads and search."""

    uow_factory: StoreUnitOfWorkFactory
    policies: PolicyCatalogPort
    tokenizer: Any
    execute: ExecuteChunkStep
    build_embedding_sets: BuildEmbeddingSets
    search: SearchChunks
    results: ReadChunkingResults
    query_preparation: PrepareQuery
    dense: DenseEncoderPort | None = None
    dense_unavailable_reason: str | None = None

    def pinned_inputs(self, organization_id: str) -> dict[str, Any]:
        """Current approved chunk policy and lexical analyzer (exact references)."""
        binding = self.policies.current(organization_id)
        document = self.policies.document(organization_id, binding.checksum)
        return {
            "policy": document,
            "chunk_policy_ref": chunk_policy_ref(organization_id, document, binding.checksum),
            "embedding_profile_ref": lexical_profile_ref(organization_id, document),
            "input_mode": str(document.get("input_mode", "SEMANTIC_TEXT")),
            "asset_scope": str(document.get("asset_scope", "DOCUMENTS_ONLY")),
        }

    def materialization_reader(self) -> AuthorizedMaterializationReaderV2:
        """M07 V2 reader for Layer 3 (L3-M02) over the same owned store; V1 is unchanged."""
        return build_materialization_reader(self.uow_factory)

    def profiles(self) -> dict[str, Any]:
        return {
            "lexical": {
                "execution_kind": "LEXICAL",
                "tokenizer": getattr(self.tokenizer, "tokenizer_id", None),
                "ready": True,
            },
            "dense": {
                "ready": False,
                "reason": self.dense_unavailable_reason or "DENSE_PROFILE_NOT_CONFIGURED",
            }
            if self.dense is None
            else {
                "execution_kind": self.dense.execution_kind,
                "profile_id": self.dense.profile_id,
                "fingerprint": self.dense.fingerprint,
                "dimension": self.dense.dimension,
                "ready": True,
                **(status() if callable(status := getattr(self.dense, "status", None)) else {}),
            },
        }


def build_chunking_embedding_runtime(
    *,
    uow_factory: StoreUnitOfWorkFactory,
    read_chunking_page: Callable[[Any], Any],
    semantic_reader: Any | None,
    policies: PolicyCatalogPort | None = None,
    tokenizer: Any | None = None,
    dense: DenseEncoderPort | None = None,
    dense_unavailable_reason: str | None = None,
    clock: Callable[[], datetime] | None = None,
) -> ChunkingEmbeddingRuntime:
    catalog = policies or StaticM07PolicyCatalog()
    counter = tokenizer or UnicodeWordTokenizer()
    return ChunkingEmbeddingRuntime(
        uow_factory=uow_factory,
        policies=catalog,
        tokenizer=counter,
        execute=ExecuteChunkStep(
            uow_factory,
            NormalizationChunkingAdapter(read_chunking_page),
            None if semantic_reader is None else SemanticBatchAdapter(semantic_reader),
            catalog,
            counter,
            dense=dense,
            clock=clock,
        ),
        build_embedding_sets=BuildEmbeddingSets(uow_factory, catalog, dense=dense, clock=clock),
        search=SearchChunks(uow_factory, catalog, dense=dense),
        results=ReadChunkingResults(uow_factory),
        query_preparation=PrepareQuery(uow_factory, catalog, dense=dense),
        dense=dense,
        dense_unavailable_reason=None if dense is not None else dense_unavailable_reason,
    )


__all__ = [
    "ChunkingEmbeddingRuntime",
    "M07Composition",
    "build_chunking_embedding_runtime",
    "compose_m07",
]
