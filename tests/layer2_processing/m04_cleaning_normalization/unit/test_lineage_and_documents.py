from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    build_event,
    build_lineage,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    DocumentElementKind,
    FieldState,
    InputKind,
    LineageEdgeV1,
    NormalizationInputBindingV1,
    NormalizedArtifactV1,
    NormalizedDocumentElementV1,
    NormalizedFieldV1,
    NormalizedValueV1,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ValueKind,
)


def test_lineage_is_deterministic_and_body_free() -> None:
    event = build_event(
        field_id="a" * 64,
        rule_id="text",
        rule_version="1",
        reason_code="UNICODE_NFC",
        ordinal=0,
        before_checksum="b" * 64,
        after_checksum="c" * 64,
    )
    edge = LineageEdgeV1(
        source_node_id="source:path",
        target_node_id=event.event_id,
        edge_kind="SOURCE_TO_EVENT",
        ordinal=0,
    )
    first = build_lineage((event,), (edge,))
    second = build_lineage((event,), (edge,))
    assert first.lineage_root == second.lineage_root
    assert "raw" not in event.model_dump_json().lower()


def test_document_citation_hierarchy_and_table_cell_position_are_preserved() -> None:
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=10),
        artifact_kind="DOCUMENT_EXTRACTION_BATCH",
        artifact_version=1,
        checksum_sha256="a" * 64,
    )
    table_id, cell_id, locator_id = UUID(int=11), UUID(int=12), UUID(int=13)
    evidence = RawEvidenceReferenceV1(
        upstream_artifact=artifact,
        source_identity="document-element",
        source_path="elements[1].text",
        raw_value_checksum="b" * 64,
        document_element_id=cell_id,
        citation_locator_id=locator_id,
    )
    field = NormalizedFieldV1(
        field_id="c" * 64,
        canonical_path="document.table.cell.text",
        state=FieldState.VALID,
        value=NormalizedValueV1(kind=ValueKind.TEXT, value="preserved normalized text"),
        evidence=(evidence,),
        mapping_rule_id="document-text-v1",
        transformation_reason="UNICODE_NFC",
        field_checksum="d" * 64,
    )
    elements = (
        NormalizedDocumentElementV1(
            document_element_id=table_id,
            element_kind=DocumentElementKind.TABLE,
            reading_order=1,
            citation_locator_id=UUID(int=14),
            fields=(field,),
            element_checksum="e" * 64,
        ),
        NormalizedDocumentElementV1(
            document_element_id=cell_id,
            element_kind=DocumentElementKind.CELL,
            reading_order=2,
            citation_locator_id=locator_id,
            parent_element_id=table_id,
            table_row=0,
            table_column=1,
            fields=(field,),
            element_checksum="f" * 64,
        ),
    )
    binding = NormalizationInputBindingV1(
        organization_id="org",
        input_kind=InputKind.DOCUMENT_EXTRACTION_BATCH,
        artifact=artifact,
        source={
            "source_id": UUID(int=15),
            "config_version_id": UUID(int=16),
            "manifest_id": UUID(int=17),
            "manifest_version": 1,
            "reference_id": UUID(int=18),
            "asset_id": "drive-asset",
        },
        upstream_batch_checksum="a" * 64,
        document_version_id="1" * 64,
        parser_lineage_root="2" * 64,
        input_binding_digest="3" * 64,
    )
    policy = PolicyBindingV1(
        normalization_policy_id="norm",
        normalization_policy_version="1",
        normalization_policy_checksum="4" * 64,
        mapping_policy_id="map",
        mapping_policy_version="1",
        mapping_policy_checksum="5" * 64,
        binding_digest="6" * 64,
    )
    normalized = NormalizedArtifactV1(
        organization_id="org",
        run_id=UUID(int=19),
        step_run_id=UUID(int=20),
        output_id="7" * 64,
        output_version=1,
        input_binding=binding,
        policy_binding=policy,
        completeness=Completeness.COMPLETE,
        fields=(field,),
        lineage_root="8" * 64,
        observation_root="9" * 64,
        created_at=datetime(2026, 10, 28, tzinfo=UTC),
        output_checksum="0" * 64,
        document_version_id="1" * 64,
        elements=elements,
    )
    assert normalized.elements[1].citation_locator_id == locator_id
    assert normalized.elements[1].table_column == 1
    assert normalized.elements[1].fields[0].evidence[0].document_element_id == cell_id

    invalid_cell = elements[1].model_copy(update={"parent_element_id": UUID(int=99)})
    with pytest.raises(ValidationError, match="parent must exist"):
        NormalizedArtifactV1.model_validate(
            {**normalized.model_dump(), "elements": (elements[0], invalid_cell)}
        )
