from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m03_document_extraction.infrastructure.content import (
    LocalDocumentArtifactStore,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    CitationLocatorV1,
    DocumentElementV1,
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionBatchResolveRequestV1,
    DocumentVersionV1,
    TxtLocationV1,
)


def test_complete_document_artifact_round_trip_is_paginated_and_immutable(
    tmp_path: Path,
) -> None:
    store = LocalDocumentArtifactStore(tmp_path)
    artifact_id = UUID(int=10)
    root = "d" * 64
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=artifact_id,
        artifact_kind="DOCUMENT_EXTRACTION_BATCH",
        artifact_version=1,
        checksum_sha256=root,
    )
    document_id = "a" * 64
    raw_sha = "b" * 64
    elements = tuple(
        DocumentElementV1(
            document_version_id=document_id,
            element_id=character * 64,
            kind="PARAGRAPH",
            parent_element_id=None,
            reading_order=ordinal,
            format_ordinal=ordinal,
            text=f"line {ordinal}",
            citation=CitationLocatorV1(
                locator_id=("e" if ordinal == 1 else "f") * 64,
                document_version_id=document_id,
                element_id=character * 64,
                raw_file_sha256=raw_sha,
                provider_version="v1",
                location=TxtLocationV1(
                    byte_start=ordinal - 1,
                    byte_end_exclusive=ordinal,
                    line_start=ordinal,
                    line_end=ordinal,
                    block_ordinal=ordinal,
                    paragraph_ordinal=ordinal,
                ),
            ),
            element_checksum=("1" if ordinal == 1 else "2") * 64,
        )
        for ordinal, character in ((1, "c"), (2, "9"))
    )
    document = DocumentVersionV1(
        document_version_id=document_id,
        organization_id="org",
        run_id=UUID(int=1),
        step_run_id=UUID(int=2),
        source_id=UUID(int=3),
        config_version_id=UUID(int=4),
        manifest_id=UUID(int=5),
        manifest_version=1,
        reference_id=UUID(int=6),
        asset_id="asset",
        adapter_pin={"key": "drive", "version": "1", "checksum": "3" * 64},
        provider_file_id="file",
        provider_version="v1",
        provider_modified_at=datetime(2026, 1, 1, tzinfo=UTC),
        mime_type="text/plain",
        validated_format="TXT",
        size_bytes=2,
        provider_checksum="4" * 32,
        raw_file_sha256=raw_sha,
        raw_file_reference=f"m03-raw://{raw_sha}",
        parser_name="m03-strict-utf8",
        parser_version="1",
        parser_config_checksum="5" * 64,
        extraction_policy_id="policy",
        extraction_policy_version="1",
        page_count=0,
        element_count=2,
        paragraph_count=2,
        table_count=0,
        cell_count=0,
        canonical_size_bytes=2,
        output_checksum="6" * 64,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        correlation_id=UUID(int=7),
        causation_id=UUID(int=8),
    )
    reference = DocumentExtractionBatchReferenceV1(
        organization_id="org",
        run_id=document.run_id,
        step_run_id=document.step_run_id,
        source_id=document.source_id,
        config_version_id=document.config_version_id,
        manifest_id=document.manifest_id,
        manifest_version=1,
        reference_id=document.reference_id,
        asset_id=document.asset_id,
        batch_reference_id=artifact_id,
        artifact=artifact,
        document_version_id=document_id,
        element_count=2,
        page_count=0,
        table_count=0,
        cell_count=0,
        canonical_size_bytes=2,
        output_checksum=document.output_checksum,
        root_checksum=root,
        terminal_checkpoint_reference_id=UUID(int=9),
    )

    store.seal(reference, document, elements)
    store.seal(reference, document, elements)
    assert (
        store.resolve(
            DocumentExtractionBatchResolveRequestV1(organization_id="org", artifact=artifact)
        )
        == reference
    )
    first = store.read_page(
        DocumentExtractionBatchReadRequestV1(
            organization_id="org",
            artifact_id=artifact_id,
            artifact_checksum=root,
            manifest_id=document.manifest_id,
            manifest_version=1,
            asset_id=document.asset_id,
            document_version_id=document_id,
            max_elements=1,
        )
    )
    second = store.read_page(
        DocumentExtractionBatchReadRequestV1(
            organization_id="org",
            artifact_id=artifact_id,
            artifact_checksum=root,
            manifest_id=document.manifest_id,
            manifest_version=1,
            asset_id=document.asset_id,
            document_version_id=document_id,
            cursor=first.next_cursor,
            max_elements=1,
        )
    )
    assert [first.elements[0].reading_order, second.elements[0].reading_order] == [1, 2]
    assert first.next_cursor == "1"
    assert second.next_cursor is None
