"""Seal corpus-level embedding sets over the *current* chunk set of every document.

LEXICAL: BM25 needs corpus statistics, so the vocabulary and IDF are built from
exactly the current chunk corpus and pinned as a profile (fingerprint).  The
same corpus always yields the same fingerprint, the same embedding set id and
byte-identical sparse vectors; a changed corpus yields a new profile version.

DENSE: assembled from the per-chunk-set dense shards written by the steps
(missing shards are embedded here when a pinned encoder is composed).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ...domain.canonicalization import collection_root, domain_hash
from ...domain.lexical import AnalyzedText, build_profile, document_vector
from ...ports.pipeline import DenseEncoderPort, PolicyCatalogPort, StoreUnitOfWorkFactory
from ...public.v1.pipeline import EmbeddingSetDescriptorV1
from ..dense import dense_shard_identity, embed_chunk_rows
from .execute_chunk_step import analyzer_from_policy

CURRENT_DOC = "current-doc:"
CURRENT_SET = "current-embedding-set:"


def lexical_shard_identity(embedding_set_id: str, chunk_set_id: str) -> str:
    return f"lexical:{embedding_set_id}:{chunk_set_id}"


class BuildEmbeddingSets:
    def __init__(
        self,
        uow_factory: StoreUnitOfWorkFactory,
        policies: PolicyCatalogPort,
        *,
        dense: DenseEncoderPort | None = None,
        clock: Callable[[], datetime] | None = None,
        heartbeat: Callable[[], None] | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._policies = policies
        self._dense = dense
        self._clock = clock or (lambda: datetime.now(UTC))
        self._heartbeat = heartbeat or (lambda: None)

    def __call__(self, organization_id: str) -> dict[str, Any]:
        corpus = self._corpus(organization_id)
        lexical = self.lexical(organization_id, corpus=corpus)
        dense = self.dense(organization_id, corpus=corpus) if self._dense is not None else None
        return {
            "documents": len(corpus["pointers"]),
            "chunk_sets": len(corpus["chunk_sets"]),
            "chunks": len(corpus["chunks"]),
            "stale_chunk_sets": corpus["stale"],
            "lexical": None if lexical is None else lexical.model_dump(mode="json"),
            "dense": None if dense is None else dense.model_dump(mode="json"),
            "dense_configured": self._dense is not None,
        }

    # -- corpus -----------------------------------------------------------------
    def _corpus(self, organization_id: str) -> dict[str, Any]:
        binding = self._policies.current(organization_id)
        policy = self._policies.document(organization_id, binding.checksum)
        analyzer_root = analyzer_from_policy(policy).root
        with self._uow_factory() as uow:
            pointers = uow.store.list_prefixed("checkpoints", organization_id, CURRENT_DOC)
            set_ids = sorted({str(value["chunk_set_id"]) for value in pointers.values()})
            sets = uow.store.get_many("chunk_sets", organization_id, set_ids)
        # Only chunk sets analysed by the current analyzer share one vector space.
        current = {
            key: value
            for key, value in sets.items()
            if value.get("analyzer_root") == analyzer_root
            and value.get("policy_checksum") == binding.checksum
        }
        chunk_ids = [identity for key in sorted(current) for identity in current[key]["chunk_ids"]]
        chunks: dict[str, Any] = {}
        with self._uow_factory() as uow:
            for start in range(0, len(chunk_ids), 1_000):
                chunks.update(
                    uow.store.get_many("chunks", organization_id, chunk_ids[start : start + 1_000])
                )
                self._heartbeat()
        return {
            "policy": policy,
            "policy_checksum": binding.checksum,
            "analyzer_root": analyzer_root,
            "pointers": pointers,
            "chunk_sets": current,
            "chunks": chunks,
            "order": chunk_ids,
            "stale": len(sets) - len(current),
        }

    # -- lexical --------------------------------------------------------------
    def lexical(
        self, organization_id: str, *, corpus: dict[str, Any] | None = None
    ) -> EmbeddingSetDescriptorV1 | None:
        corpus = corpus or self._corpus(organization_id)
        order: list[str] = [item for item in corpus["order"] if item in corpus["chunks"]]
        if not order:
            return None
        lexical_config = corpus["policy"].get("lexical", {})
        documents = [
            AnalyzedText(
                Counter(corpus["chunks"][identity]["lexical"]["terms"]),
                int(corpus["chunks"][identity]["lexical"]["length"]),
            )
            for identity in order
        ]
        profile = build_profile(
            corpus["analyzer_root"],
            documents,
            k1=float(lexical_config.get("k1", 1.2)),
            b=float(lexical_config.get("b", 0.75)),
        )
        fingerprint = profile.fingerprint
        chunk_set_ids = sorted(corpus["chunk_sets"])
        embedding_set_id = str(
            UUID(
                hex=domain_hash(
                    "embedding-set-id:v1",
                    {"kind": "LEXICAL", "profile": fingerprint, "chunk_sets": chunk_set_ids},
                )[:32]
            )
        )
        descriptor_key = f"embedding-set:{embedding_set_id}"
        with self._uow_factory() as uow:
            existing = uow.store.get("descriptors", organization_id, descriptor_key)
        if isinstance(existing, dict):
            descriptor = EmbeddingSetDescriptorV1.model_validate(existing["descriptor"])
            self._point(organization_id, "LEXICAL", descriptor)
            return descriptor
        index = profile.index()
        by_set: dict[str, dict[str, list[list[float]]]] = {}
        checksums: list[str] = []
        for identity, document in zip(order, documents, strict=True):
            vector = document_vector(profile, document, index=index)
            chunk_set_id = str(corpus["chunks"][identity]["chunk_set_id"])
            by_set.setdefault(chunk_set_id, {})[identity] = vector.as_pairs()
            checksums.append(vector.checksum)
        self._heartbeat()
        descriptor = EmbeddingSetDescriptorV1(
            organization_id=organization_id,
            embedding_set_id=UUID(embedding_set_id),
            execution_kind="LEXICAL",  # type: ignore[arg-type]
            profile_id=f"lexical-bm25:{lexical_config.get('analyzer_version', 'v1')}"[:128],
            profile_fingerprint=fingerprint,
            representation="SPARSE_BM25",
            dimension=max(1, len(profile.terms)),
            chunk_set_ids=tuple(UUID(item) for item in chunk_set_ids),
            vector_count=len(order),
            collection_root=collection_root("lexical-vectors", checksums),
            sealed_at=self._clock(),
        )
        profile_row = {
            "aggregate_id": embedding_set_id,
            "kind": "LEXICAL_PROFILE",
            "fingerprint": fingerprint,
            "analyzer_root": profile.analyzer_root,
            "policy_checksum": corpus["policy_checksum"],
            "k1": profile.k1,
            "b": profile.b,
            "document_count": profile.document_count,
            "average_length": profile.average_length,
            "terms": list(profile.terms),
            "document_frequency": list(profile.document_frequency),
        }
        with self._uow_factory() as uow:
            uow.store.upsert_many(
                "shards",
                organization_id,
                [
                    (
                        lexical_shard_identity(embedding_set_id, chunk_set_id),
                        {
                            "aggregate_id": embedding_set_id,
                            "chunk_set_id": chunk_set_id,
                            "vectors": vectors,
                        },
                    )
                    for chunk_set_id, vectors in sorted(by_set.items())
                ],
            )
            uow.store.upsert(
                "descriptors", organization_id, f"lexical-profile:{fingerprint}", profile_row
            )
            uow.store.upsert(
                "descriptors",
                organization_id,
                descriptor_key,
                {
                    "aggregate_id": embedding_set_id,
                    "state": "SEALED",
                    "descriptor": descriptor.model_dump(mode="json"),
                    "terms": len(profile.terms),
                },
            )
            uow.commit()
        self._point(organization_id, "LEXICAL", descriptor)
        return descriptor

    # -- dense ----------------------------------------------------------------
    def dense(
        self, organization_id: str, *, corpus: dict[str, Any] | None = None
    ) -> EmbeddingSetDescriptorV1 | None:
        encoder = self._dense
        if encoder is None:
            return None
        corpus = corpus or self._corpus(organization_id)
        chunk_set_ids = sorted(corpus["chunk_sets"])
        if not chunk_set_ids:
            return None
        identities = [dense_shard_identity(encoder.fingerprint, item) for item in chunk_set_ids]
        with self._uow_factory() as uow:
            shards = uow.store.get_many("shards", organization_id, identities)
        for chunk_set_id, identity in zip(chunk_set_ids, identities, strict=True):
            if identity in shards:
                continue
            rows = [
                (chunk_id, corpus["chunks"][chunk_id])
                for chunk_id in corpus["chunk_sets"][chunk_set_id]["chunk_ids"]
                if chunk_id in corpus["chunks"]
            ]
            shard = embed_chunk_rows(
                self._uow_factory,
                encoder,
                organization_id,
                chunk_set_id,
                rows,
                heartbeat=self._heartbeat,
            )
            if shard is not None:
                with self._uow_factory() as uow:
                    uow.store.upsert("shards", organization_id, shard[0], shard[1])
                    uow.commit()
                shards[shard[0]] = shard[1]
        checksums = [
            domain_hash("dense-row:v1", [chunk_id, payload])
            for identity in identities
            if identity in shards
            for chunk_id, payload in sorted(shards[identity]["vectors"].items())
        ]
        embedding_set_id = str(
            UUID(
                hex=domain_hash(
                    "embedding-set-id:v1",
                    {
                        "kind": "DENSE",
                        "profile": encoder.fingerprint,
                        "chunk_sets": chunk_set_ids,
                        "root": collection_root("dense-vectors", checksums),
                    },
                )[:32]
            )
        )
        descriptor = EmbeddingSetDescriptorV1(
            organization_id=organization_id,
            embedding_set_id=UUID(embedding_set_id),
            execution_kind=encoder.execution_kind,  # type: ignore[arg-type]
            profile_id=encoder.profile_id[:128],
            profile_fingerprint=encoder.fingerprint,
            representation="DENSE_FLOAT32_L2",
            dimension=encoder.dimension,
            chunk_set_ids=tuple(UUID(item) for item in chunk_set_ids),
            vector_count=len(checksums),
            collection_root=collection_root("dense-vectors", checksums),
            sealed_at=self._clock(),
        )
        with self._uow_factory() as uow:
            uow.store.upsert(
                "descriptors",
                organization_id,
                f"embedding-set:{embedding_set_id}",
                {
                    "aggregate_id": embedding_set_id,
                    "state": "SEALED",
                    "descriptor": descriptor.model_dump(mode="json"),
                    "shards": identities,
                },
            )
            uow.commit()
        self._point(organization_id, "DENSE", descriptor)
        return descriptor

    def _point(self, organization_id: str, kind: str, descriptor: EmbeddingSetDescriptorV1) -> None:
        with self._uow_factory() as uow:
            uow.store.upsert(
                "checkpoints",
                organization_id,
                f"{CURRENT_SET}{kind}",
                {
                    "aggregate_id": str(descriptor.embedding_set_id),
                    "embedding_set_id": str(descriptor.embedding_set_id),
                    "profile_fingerprint": descriptor.profile_fingerprint,
                    "representation": descriptor.representation,
                },
            )
            uow.commit()


__all__ = ["CURRENT_DOC", "CURRENT_SET", "BuildEmbeddingSets", "lexical_shard_identity"]
