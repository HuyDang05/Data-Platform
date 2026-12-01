"""Deterministic M04-side protocol fixture for sealed M03 output."""

from __future__ import annotations

from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReaderV1,
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionPageV1,
)


def consume_sealed_batch(
    reference: DocumentExtractionBatchReferenceV1,
    reader: DocumentExtractionBatchReaderV1,
) -> tuple[DocumentExtractionPageV1, ...]:
    """Read an exact sealed root and retain citation/provenance-bearing values."""
    cursor: str | None = None
    pages: list[DocumentExtractionPageV1] = []
    while True:
        page = reader.read_page(
            DocumentExtractionBatchReadRequestV1(
                organization_id=reference.organization_id,
                artifact_id=reference.artifact.artifact_id,
                artifact_checksum=reference.root_checksum,
                manifest_id=reference.manifest_id,
                manifest_version=reference.manifest_version,
                asset_id=reference.asset_id,
                document_version_id=reference.document_version_id,
                cursor=cursor,
            )
        )
        if page.artifact_checksum != reference.root_checksum:
            raise ValueError("M03 root checksum changed during read")
        pages.append(page)
        cursor = page.next_cursor
        if cursor is None:
            return tuple(pages)
