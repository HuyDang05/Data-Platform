"""Structure-aware chunker: section/table split, overlap policy, stable fingerprint."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.domain.chunking import (
    CHUNKER_PROFILE,
    StructureAwareChunker,
    StructureBlock,
)
from data_platform.layer1.domain.document_index import chunk_fingerprint


def _block(kind: str, text: str, heading: tuple[str, ...], ordinal: int) -> StructureBlock:
    return StructureBlock(
        ordinal=ordinal,
        kind=kind,
        heading_path=heading,
        location={
            "location_kind": "HEADING_BLOCK",
            "heading_path": list(heading),
            "block_ordinal": ordinal,
        },
        text=text,
        text_checksum="e" * 64,
    )


def test_table_continuation_keeps_header_and_stable_fingerprint() -> None:
    header = "field datatype"
    rows = [f"col_{index} STRING description-{index}" for index in range(80)]
    table = _block("table", "\n".join([header, *rows]), ("Payroll",), 0)
    chunker = StructureAwareChunker(target_tokens=40, overlap_tokens=8, max_tokens=50)
    version_id = uuid4()
    chunks = chunker.chunk(
        document_version_id=version_id,
        source_asset_id=uuid4(),
        source_asset_version=1,
        blocks=(table,),
        parser_profile="parser.docx-python-docx.v1",
    )
    assert chunker.profile_id == CHUNKER_PROFILE
    assert len(chunks) >= 2
    assert all(chunk.text.startswith("field datatype") for chunk in chunks)
    again = chunker.chunk(
        document_version_id=version_id,
        source_asset_id=chunks[0].source_asset_id,
        source_asset_version=1,
        blocks=(table,),
        parser_profile="parser.docx-python-docx.v1",
    )
    assert [chunk.fingerprint for chunk in chunks] == [chunk.fingerprint for chunk in again]
    first = chunks[0]
    expected = chunk_fingerprint(
        document_version_id=version_id,
        location=StructureAwareChunker.location_key(first.location),
        text_checksum=first.content_checksum,
        chunker_profile=CHUNKER_PROFILE,
        overlap_policy="8",
    )
    assert first.fingerprint == expected


def test_section_boundaries_are_preferred_over_a_single_blob() -> None:
    blocks = (
        _block("heading", "Intro", ("Intro",), 0),
        _block("paragraph", "alpha " * 20, ("Intro",), 1),
        _block("heading", "Next", ("Next",), 2),
        _block("paragraph", "beta " * 20, ("Next",), 3),
    )
    chunks = StructureAwareChunker(target_tokens=30, overlap_tokens=5, max_tokens=40).chunk(
        document_version_id=uuid4(),
        source_asset_id=uuid4(),
        source_asset_version=1,
        blocks=blocks,
        parser_profile="parser.markdown-txt.v1",
    )
    assert len(chunks) >= 2
    assert chunks[0].heading_path[0] == "Intro"
    assert any(chunk.heading_path[0] == "Next" for chunk in chunks)


def test_chunker_rejects_invalid_policy_and_splits_long_text() -> None:
    with pytest.raises(ValueError, match="token policy"):
        StructureAwareChunker(target_tokens=10, overlap_tokens=0, max_tokens=5)
    empty = _block("table", "\n\n", ("Empty",), 0)
    chunks = StructureAwareChunker().chunk(
        document_version_id=uuid4(),
        source_asset_id=uuid4(),
        source_asset_version=1,
        blocks=(empty,),
        parser_profile="parser.docx-python-docx.v1",
    )
    assert chunks == ()
    long_text = " ".join(f"token{index}" for index in range(40))
    paragraph = _block("paragraph", long_text, ("Body",), 1)
    split = StructureAwareChunker(target_tokens=8, overlap_tokens=2, max_tokens=10).chunk(
        document_version_id=uuid4(),
        source_asset_id=uuid4(),
        source_asset_version=1,
        blocks=(paragraph,),
        parser_profile="parser.markdown-txt.v1",
    )
    assert len(split) >= 4
