from __future__ import annotations

from hashlib import sha256

import pytest
from sqlalchemy import select

from data_platform.layer3_storage.m02_vector_index.domain import (
    ChunkKey,
    ChunkVersion,
    CitationMap,
    IntegrityConflict,
    ReferenceGap,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import CHUNK_VERSIONS
from tests.layer2_processing.m07_chunking_embedding.contract.materialization_fixtures import (
    SECRET_PII,
)
from tests.layer3_storage.support.vector_index_support import ORG, build_pipeline

TEXT = "Đổi cỡ 🙂 cho khách [EMAIL]."


def _citation(text: str, **overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "citation_map_id": "cm-1",
        "version": 1,
        "checksum": "c" * 64,
        "rendered_text_checksum": sha256(text.encode()).hexdigest(),
        "rendered_length_cp": len(text),
        "segments": [
            {
                "render_start_cp": 0,
                "render_end_cp_exclusive": 7,
                "kind": "SOURCE",
                "source_span_ref": {"object_id": "ev-1"},
            },
            {"render_start_cp": 7, "render_end_cp_exclusive": 8, "kind": "GENERATED_SEPARATOR"},
            {
                "render_start_cp": 8,
                "render_end_cp_exclusive": len(text),
                "kind": "MASK_TOKEN",
                "source_span_ref": {"object_id": "ev-2"},
            },
        ],
    }
    value.update(overrides)
    return value


def _chunk(
    text: str = TEXT, citation: dict[str, object] | None = None, **overrides: object
) -> ChunkVersion:
    data: dict[str, object] = {
        "key": ChunkKey("org-a", "c-1", 1),
        "chunk_checksum": "a" * 64,
        "chunk_set_id": "cs-1",
        "ordinal": 0,
        "text": text,
        "text_checksum": sha256(text.encode()).hexdigest(),
        "citation": CitationMap.from_owner(citation or _citation(text)),
        "classification": "INTERNAL",
        "evidence_reference_ids": ("ev-1", "ev-2"),
        "source_reference_ids": ("asset-1",),
    }
    data.update(overrides)
    return ChunkVersion(**data)  # type: ignore[arg-type]


@pytest.mark.unit
def test_unicode_code_point_spans_and_masked_text_round_trip() -> None:
    chunk = _chunk()
    assert chunk.citation.rendered_length_cp == len(TEXT)  # code points, not UTF-8 bytes
    assert len(TEXT.encode()) > len(TEXT)
    assert chunk.citation.source_reference_ids == ("ev-1", "ev-2")


@pytest.mark.unit
def test_pre_mask_or_unbound_text_and_bad_spans_are_rejected() -> None:
    with pytest.raises(IntegrityConflict):
        _chunk(text_checksum=sha256(b"unmasked linh.mai@example.com").hexdigest())
    with pytest.raises(IntegrityConflict):
        _chunk(citation=_citation(TEXT, rendered_length_cp=len(TEXT) + 1))
    overlapping = _citation(TEXT)
    overlapping["segments"] = [
        {
            "render_start_cp": 0,
            "render_end_cp_exclusive": 9,
            "kind": "SOURCE",
            "source_span_ref": {"object_id": "ev-1"},
        },
        {
            "render_start_cp": 5,
            "render_end_cp_exclusive": 10,
            "kind": "SOURCE",
            "source_span_ref": {"object_id": "ev-1"},
        },
    ]
    with pytest.raises(IntegrityConflict):
        _chunk(citation=overlapping)
    generated_with_source = _citation(TEXT)
    generated_with_source["segments"] = [
        {
            "render_start_cp": 0,
            "render_end_cp_exclusive": 3,
            "kind": "GENERATED_LABEL",
            "source_span_ref": {"object_id": "ev-1"},
        }
    ]
    with pytest.raises(IntegrityConflict):
        _chunk(citation=generated_with_source)
    with pytest.raises(IntegrityConflict):
        _chunk(classification="SECRET")
    with pytest.raises(ReferenceGap):
        _chunk(evidence_reference_ids=("ev-1",))


@pytest.mark.unit
def test_materialized_chunks_equal_m07_post_mask_payload_and_citation() -> None:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1, embeddings=False)
    store = pipeline.run.uow.store
    with pipeline.sessions() as session:
        rows = session.execute(select(CHUNK_VERSIONS)).mappings().all()
    assert len(rows) == len(pipeline.run.chunk_sets)
    for row in rows:
        owner = store.get("chunks", ORG, row["chunk_id"])
        assert row["text_masked"] == owner["text"]
        assert row["text_checksum"] == owner["chunk"]["text_checksum"]
        assert row["citation_checksum"] == owner["citation_map"]["checksum"]
        assert row["chunk_checksum"] == owner["chunk"]["content_checksum"]
        assert len(row["citation_map"]["segments"]) == len(owner["citation_map"]["segments"])
        assert row["classification"] == owner["chunk"]["sensitivity"]
        assert not any(secret in row["text_masked"] for secret in SECRET_PII)
