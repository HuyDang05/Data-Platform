"""Exact M07 V2 materialization reads over the owned store (consumer: L3-M02).

Every read is tenant-scoped through the store port, pins artifact identity/version/checksum and
re-derives the published collection root before returning anything.  Only the post-mask rendered
chunk text is opened; per-line source text and protected handles never leave M07.
"""

from __future__ import annotations

import base64
from collections import OrderedDict
from hashlib import sha256
from typing import Any

from ...ports.pipeline import StoreUnitOfWorkFactory
from ...public.v2.chunks import (
    ChunkMaterializationItemV2,
    ChunkMaterializationPageV2,
    chunk_set_root,
)
from ...public.v2.common import (
    MaterializationReadError,
    MaterializationRequestV2,
    decode_cursor,
    encode_cursor,
    page_checksum,
)
from ...public.v2.embeddings import (
    DENSE_MEDIA_TYPE,
    DENSE_ROOT_PROFILE,
    LEXICAL_ROOT_PROFILE,
    TEXT_MEDIA_TYPE,
    EmbeddingRowPageV2,
    EmbeddingRowV2,
    EmbeddingSetMaterializationV2,
    MaterializationPayloadV2,
    TermWeightV2,
    decode_float32_le,
    dense_collection_root,
    dense_row_checksum,
    lexical_collection_root,
    lexical_vector_checksum,
    verify_dense_values,
)
from ...public.v2.lexical import (
    LexicalProfileMaterializationV2,
    VocabularyTermV2,
    corpus_constants_root,
    lexical_profile_checksum,
    lexical_profile_root,
    term_checksum,
    vocabulary_root,
)
from ..commands.build_embedding_sets import lexical_shard_identity
from ..dense import dense_shard_identity

#: M07 publishes chunk sets and embedding sets only as immutable version 1 artifacts.
_ARTIFACT_VERSION = 1
_ROW_CACHE_LIMIT = 4


def _missing() -> MaterializationReadError:
    return MaterializationReadError("L2-M07-MATERIALIZATION-NOT-FOUND")


def _binding() -> MaterializationReadError:
    return MaterializationReadError("L2-M07-MATERIALIZATION-BINDING-MISMATCH")


class ReadMaterialization:
    """The six V2 operations; one bounded store read per call, rows cached by sealed root."""

    def __init__(self, uow_factory: StoreUnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory
        self._rows: OrderedDict[tuple[str, str, str], tuple[dict[str, Any], ...]] = OrderedDict()

    # -- chunk sets ---------------------------------------------------------------
    def _chunk_set(self, request: MaterializationRequestV2) -> dict[str, Any]:
        if request.artifact_version != _ARTIFACT_VERSION:
            raise _missing()
        with self._uow_factory() as uow:
            row = uow.store.get("chunk_sets", request.organization_id, request.artifact_id)
        if not isinstance(row, dict) or row.get("state") != "COMMITTED":
            raise _missing()
        root = str(row["manifest"]["collection_root"])
        if root != request.expected_artifact_checksum:
            raise _binding()
        if (
            request.expected_collection_root is not None
            and root != request.expected_collection_root
        ):
            raise _binding()
        return row

    def _verified_chunks(
        self, request: MaterializationRequestV2, chunk_set: dict[str, Any]
    ) -> dict[str, Any]:
        chunk_ids = [str(item) for item in chunk_set["chunk_ids"]]
        organization_id = request.organization_id
        with self._uow_factory() as uow:
            chunks = uow.store.get_many("chunks", organization_id, chunk_ids)
            exclusions = uow.store.list_prefixed(
                "exclusions", organization_id, f"{request.artifact_id}:"
            )
        if len(chunks) != len(chunk_ids):
            raise MaterializationReadError("L2-M07-MATERIALIZATION-ROOT-MISMATCH")
        excluded = sorted(
            exclusions.items(), key=lambda item: (int(item[1].get("line_number", 0)), item[0])
        )
        root = chunk_set_root(
            [str(chunks[item]["chunk"]["content_checksum"]) for item in chunk_ids],
            [identity for identity, _ in excluded],
        )
        if root != request.expected_artifact_checksum:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-ROOT-MISMATCH")
        return chunks

    @staticmethod
    def _chunk_item(row: dict[str, Any]) -> ChunkMaterializationItemV2:
        chunk = row["chunk"]
        citation = row["citation_map"]
        document = row.get("document") or {}
        labels = row.get("labels") or {}
        text = str(row["text"])
        if sha256(text.encode("utf-8")).hexdigest() != chunk["text_checksum"]:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-ROOT-MISMATCH")
        document_type = labels.get("document_type")
        return ChunkMaterializationItemV2(
            chunk_id=str(chunk["artifact_id"]),
            chunk_version=int(chunk["version"]),
            chunk_checksum=str(chunk["content_checksum"]),
            ordinal=int(chunk["ordinal"]),
            masked_text_ref=str(chunk["text"]["payload_ref"]),
            text_checksum=str(chunk["text_checksum"]),
            citation_map_id=str(citation["citation_map_id"]),
            citation_checksum=str(citation["checksum"]),
            citation_map=citation,
            asset_id=document.get("asset_id") or None,
            document_id=document.get("output_id") or None,
            document_type=str(document_type) if document_type else None,
            classification=str(chunk["sensitivity"]),  # type: ignore[arg-type]
        )

    def read_chunk_page(self, request: MaterializationRequestV2) -> ChunkMaterializationPageV2:
        chunk_set = self._chunk_set(request)
        chunks = self._verified_chunks(request, chunk_set)
        order = [str(item) for item in chunk_set["chunk_ids"]]
        binding = (
            request.organization_id,
            "CHUNK_SET",
            request.artifact_id,
            request.expected_artifact_checksum,
        )
        offset = decode_cursor(request.cursor, binding)
        if offset > len(order):
            raise MaterializationReadError("L2-M07-MATERIALIZATION-CURSOR-INVALID")
        selected = order[offset : offset + request.limit]
        items = tuple(self._chunk_item(chunks[item]) for item in selected)
        end = offset + len(selected)
        return ChunkMaterializationPageV2(
            organization_id=request.organization_id,
            artifact_id=request.artifact_id,
            artifact_version=_ARTIFACT_VERSION,
            artifact_checksum=request.expected_artifact_checksum,
            collection_root=request.expected_artifact_checksum,
            page_checksum=page_checksum([item.model_dump(mode="json") for item in items]),
            items=items,
            next_cursor=encode_cursor(binding, end) if end < len(order) else None,
        )

    def open_masked_text(self, request: MaterializationRequestV2) -> MaterializationPayloadV2:
        chunk_set = self._chunk_set(request)
        chunk_id = str(request.chunk_id)
        if chunk_id not in {str(item) for item in chunk_set["chunk_ids"]}:
            raise _missing()
        with self._uow_factory() as uow:
            row = uow.store.get("chunks", request.organization_id, chunk_id)
        if not isinstance(row, dict) or row["chunk"]["text"]["payload_ref"] != request.payload_ref:
            raise _missing()
        raw = str(row["text"]).encode("utf-8")
        checksum = sha256(raw).hexdigest()
        if checksum != row["chunk"]["text_checksum"]:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-ROOT-MISMATCH")
        return MaterializationPayloadV2(
            organization_id=request.organization_id,
            payload_kind="MASKED_UTF8",
            payload_checksum=checksum,
            media_type=TEXT_MEDIA_TYPE,
            byte_length=len(raw),
            payload_base64=base64.b64encode(raw).decode("ascii"),
        )

    # -- embedding sets -------------------------------------------------------------
    def _descriptor(self, request: MaterializationRequestV2) -> dict[str, Any]:
        if request.artifact_version != _ARTIFACT_VERSION:
            raise _missing()
        with self._uow_factory() as uow:
            row = uow.store.get(
                "descriptors", request.organization_id, f"embedding-set:{request.artifact_id}"
            )
        if not isinstance(row, dict) or row.get("state") != "SEALED":
            raise _missing()
        descriptor = dict(row["descriptor"])
        if descriptor["organization_id"] != request.organization_id:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-TENANT-MISMATCH")
        root = str(descriptor["collection_root"])
        if root != request.expected_artifact_checksum:
            raise _binding()
        if (
            request.expected_collection_root is not None
            and root != request.expected_collection_root
        ):
            raise _binding()
        if (
            request.expected_profile_root is not None
            and descriptor["profile_fingerprint"] != request.expected_profile_root
        ):
            raise _binding()
        return descriptor

    def _ordered_rows(
        self, request: MaterializationRequestV2, descriptor: dict[str, Any]
    ) -> tuple[dict[str, Any], ...]:
        key = (request.organization_id, request.artifact_id, str(descriptor["collection_root"]))
        cached = self._rows.get(key)
        if cached is not None:
            self._rows.move_to_end(key)
            return cached
        organization_id = request.organization_id
        set_ids = [str(item) for item in descriptor["chunk_set_ids"]]
        fingerprint = str(descriptor["profile_fingerprint"])
        rows: list[dict[str, Any]] = []
        if descriptor["representation"] == "SPARSE_BM25":
            with self._uow_factory() as uow:
                sets = uow.store.get_many("chunk_sets", organization_id, set_ids)
                shards = uow.store.get_many(
                    "shards",
                    organization_id,
                    [lexical_shard_identity(request.artifact_id, item) for item in set_ids],
                )
            for set_id in sorted(set_ids):
                shard = shards.get(lexical_shard_identity(request.artifact_id, set_id))
                chunk_set = sets.get(set_id)
                if shard is None or chunk_set is None:
                    raise MaterializationReadError("L2-M07-MATERIALIZATION-ROOT-MISMATCH")
                vectors = shard["vectors"]
                for chunk_id in (str(item) for item in chunk_set["chunk_ids"]):
                    if chunk_id not in vectors:
                        continue
                    pairs = [(int(index), float(weight)) for index, weight in vectors[chunk_id]]
                    checksum = lexical_vector_checksum(pairs)
                    rows.append(
                        {
                            "chunk_id": chunk_id,
                            "chunk_set_id": set_id,
                            "pairs": pairs,
                            "row_checksum": checksum,
                            "vector_checksum": checksum,
                            "payload_ref": f"m07-lexical:{request.artifact_id}:{chunk_id}",
                        }
                    )
            root = lexical_collection_root([row["row_checksum"] for row in rows])
        else:
            identities = [dense_shard_identity(fingerprint, item) for item in sorted(set_ids)]
            with self._uow_factory() as uow:
                shards = uow.store.get_many("shards", organization_id, identities)
            for set_id, identity in zip(sorted(set_ids), identities, strict=True):
                shard = shards.get(identity)
                if shard is None:
                    continue
                for chunk_id, payload in sorted(shard["vectors"].items()):
                    raw = base64.b64decode(str(payload))
                    rows.append(
                        {
                            "chunk_id": str(chunk_id),
                            "chunk_set_id": set_id,
                            "payload": str(payload),
                            "row_checksum": dense_row_checksum(str(chunk_id), str(payload)),
                            "vector_checksum": sha256(raw).hexdigest(),
                            "payload_ref": f"m07-dense:{request.artifact_id}:{chunk_id}",
                        }
                    )
            root = dense_collection_root([row["row_checksum"] for row in rows])
        if root != descriptor["collection_root"] or len(rows) != int(descriptor["vector_count"]):
            raise MaterializationReadError("L2-M07-MATERIALIZATION-ROOT-MISMATCH")
        value = tuple(rows)
        self._rows[key] = value
        while len(self._rows) > _ROW_CACHE_LIMIT:
            self._rows.popitem(last=False)
        return value

    def resolve_embedding_set(
        self, request: MaterializationRequestV2
    ) -> EmbeddingSetMaterializationV2:
        descriptor = self._descriptor(request)
        self._ordered_rows(request, descriptor)
        dense = descriptor["representation"] == "DENSE_FLOAT32_L2"
        return EmbeddingSetMaterializationV2(
            organization_id=request.organization_id,
            embedding_set_id=request.artifact_id,
            artifact_version=_ARTIFACT_VERSION,
            artifact_checksum=str(descriptor["collection_root"]),
            kind="DENSE" if dense else "LEXICAL",
            representation=descriptor["representation"],
            profile_root=str(descriptor["profile_fingerprint"]),
            dimension=int(descriptor["dimension"]),
            vector_count=int(descriptor["vector_count"]),
            collection_root=str(descriptor["collection_root"]),
            root_profile=DENSE_ROOT_PROFILE if dense else LEXICAL_ROOT_PROFILE,
            profile_id=str(descriptor["profile_id"]),
            execution_kind=str(descriptor["execution_kind"]),
        )

    def read_embedding_page(self, request: MaterializationRequestV2) -> EmbeddingRowPageV2:
        descriptor = self._descriptor(request)
        rows = self._ordered_rows(request, descriptor)
        binding = (
            request.organization_id,
            "EMBEDDING_SET",
            request.artifact_id,
            request.expected_artifact_checksum,
        )
        offset = decode_cursor(request.cursor, binding)
        if offset > len(rows):
            raise MaterializationReadError("L2-M07-MATERIALIZATION-CURSOR-INVALID")
        selected = rows[offset : offset + request.limit]
        with self._uow_factory() as uow:
            chunks = uow.store.get_many(
                "chunks", request.organization_id, [row["chunk_id"] for row in selected]
            )
        if len(chunks) != len(selected):
            raise MaterializationReadError("L2-M07-MATERIALIZATION-ROOT-MISMATCH")
        profile_root = str(descriptor["profile_fingerprint"])
        items = tuple(
            EmbeddingRowV2(
                chunk_id=row["chunk_id"],
                chunk_version=int(chunks[row["chunk_id"]]["chunk"]["version"]),
                chunk_set_id=row["chunk_set_id"],
                profile_root=profile_root,
                row_checksum=row["row_checksum"],
                vector_checksum=row["vector_checksum"],
                payload_ref=row["payload_ref"],
                nonzero_count=len(row["pairs"]) if "pairs" in row else None,
                term_weights=(
                    tuple(TermWeightV2(term_id=index, weight=w) for index, w in row["pairs"])
                    if "pairs" in row
                    else None
                ),
            )
            for row in selected
        )
        end = offset + len(selected)
        return EmbeddingRowPageV2(
            organization_id=request.organization_id,
            embedding_set_id=request.artifact_id,
            profile_root=profile_root,
            collection_root=str(descriptor["collection_root"]),
            page_checksum=page_checksum([item.model_dump(mode="json") for item in items]),
            items=items,
            next_cursor=encode_cursor(binding, end) if end < len(rows) else None,
        )

    def open_dense_payload(self, request: MaterializationRequestV2) -> MaterializationPayloadV2:
        descriptor = self._descriptor(request)
        if descriptor["representation"] != "DENSE_FLOAT32_L2":
            raise _binding()
        row = next(
            (
                item
                for item in self._ordered_rows(request, descriptor)
                if item["chunk_id"] == request.chunk_id
            ),
            None,
        )
        if row is None or row["payload_ref"] != request.payload_ref:
            raise _missing()
        raw = base64.b64decode(row["payload"])
        dimension = int(descriptor["dimension"])
        verify_dense_values(decode_float32_le(raw, dimension), dimension)
        return MaterializationPayloadV2(
            organization_id=request.organization_id,
            payload_kind="DENSE_FLOAT32_LE",
            payload_checksum=sha256(raw).hexdigest(),
            media_type=DENSE_MEDIA_TYPE,
            byte_length=len(raw),
            dimension=dimension,
            payload_base64=base64.b64encode(raw).decode("ascii"),
        )

    # -- lexical profile ----------------------------------------------------------------
    def read_lexical_profile(
        self, request: MaterializationRequestV2
    ) -> LexicalProfileMaterializationV2:
        descriptor = self._descriptor(request)
        if descriptor["representation"] != "SPARSE_BM25":
            raise _binding()
        fingerprint = str(descriptor["profile_fingerprint"])
        with self._uow_factory() as uow:
            row = uow.store.get(
                "descriptors", request.organization_id, f"lexical-profile:{fingerprint}"
            )
        if not isinstance(row, dict):
            raise _missing()
        tokens = [str(item) for item in row["terms"]]
        frequencies = [int(item) for item in row["document_frequency"]]
        k1, b = float(row["k1"]), float(row["b"])
        count, average = int(row["document_count"]), float(row["average_length"])
        vocabulary = vocabulary_root(tokens, frequencies)
        profile_root = lexical_profile_root(
            analyzer_root=str(row["analyzer_root"]),
            k1=k1,
            b=b,
            document_count=count,
            average_length=average,
            vocabulary_root_value=vocabulary,
        )
        if profile_root != fingerprint:
            raise MaterializationReadError("L2-M07-MATERIALIZATION-ROOT-MISMATCH")
        constants = corpus_constants_root(k1=k1, b=b, document_count=count, average_length=average)
        terms = tuple(
            VocabularyTermV2(
                term_id=index,
                token=token,
                document_frequency=df,
                term_checksum=term_checksum(index, token, df),
            )
            for index, (token, df) in enumerate(zip(tokens, frequencies, strict=True))
        )
        return LexicalProfileMaterializationV2(
            organization_id=request.organization_id,
            profile_root=profile_root,
            vocabulary_root=vocabulary,
            corpus_constants_root=constants,
            analyzer_root=str(row["analyzer_root"]),
            k1=k1,
            b=b,
            document_count=count,
            average_length=average,
            terms=terms,
            profile_checksum=lexical_profile_checksum(
                profile_root=profile_root,
                vocabulary_root_value=vocabulary,
                corpus_constants_root_value=constants,
                analyzer_root=str(row["analyzer_root"]),
                term_checksums=[item.term_checksum for item in terms],
            ),
        )


__all__ = ["ReadMaterialization"]
