"""Process-level M03-M05 executors mounted by the shared runtime.

The module intentionally composes owner-public readers and module use cases.  It does not
short-circuit module persistence or pass document/record bodies through M01 messages.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, replace
from datetime import UTC, datetime
from typing import Any, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from data_platform.layer1.contracts.v2 import FileAssetReadRequestV2
from data_platform.layer2.cleaning_normalization.domain import (
    canonical_bytes,
    input_binding_digest,
    policy_binding_digest,
)
from data_platform.layer2.cleaning_normalization.domain import (
    checksum as normalization_checksum,
)
from data_platform.layer2.cleaning_normalization.public.v1 import (
    Completeness,
    DocumentElementKind,
    EmptySubtype,
    FieldState,
    InputKind,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchResolveRequestV1,
    NormalizationInputBindingV1,
    NormalizedArtifactV1,
    NormalizedDocumentElementV1,
    NormalizedFieldV1,
    NormalizedRecordV1,
    NormalizedValueV1,
    OutputKind,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    SourceBindingV1,
    ValueKind,
)
from data_platform.layer2.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2.database_api_mcp_ingestion.public.v1 import (
    BsonValueV1,
    RawEnvelopeBatchReadRequestV1,
    RawEnvelopeBatchResolveRequestV1,
    RawEnvelopeCollectionPageRequestV1,
    RawEnvelopeCollectionResolveRequestV1,
)
from data_platform.layer2.document_extraction.application import UnitWork
from data_platform.layer2.document_extraction.domain import (
    CheckpointPosition,
    CompleteDocument,
    DocxCitation,
    ExtractionCheckpoint,
    ExtractionPolicy,
    ParserUnitInput,
    ParserUnitReceipt,
    PdfCitation,
    TxtCitation,
)
from data_platform.layer2.document_extraction.domain import (
    canonical_json as extraction_canonical_json,
)
from data_platform.layer2.document_extraction.domain.identifiers import (
    document_version_id,
    source_binding_id,
    unit_id,
)
from data_platform.layer2.document_extraction.infrastructure.content import (
    LocalDocumentArtifactStore,
)
from data_platform.layer2.document_extraction.public.v1 import (
    AdapterBindingV1 as DocumentAdapterBindingV1,
)
from data_platform.layer2.document_extraction.public.v1 import (
    CitationLocatorV1,
    DocumentElementV1,
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionBatchResolveRequestV1,
    DocumentVersionV1,
)
from data_platform.layer2.entity_resolution.application.commands.consume_step import (
    ConsumeResolutionStep,
)
from data_platform.layer2.entity_resolution.application.commands.seal_batch import SealBatch
from data_platform.layer2.entity_resolution.application.models import ResolutionCommand
from data_platform.layer2.entity_resolution.domain import digest as resolution_digest
from data_platform.layer2.entity_resolution.public.v1 import (
    CanonicalEntitySnapshotV1,
    EntityResolutionBatchPageV1,
    EntityType,
)
from data_platform.layer2.processing_workflow.public.v1 import (
    CheckpointReferenceV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)
from data_platform.layer2.processing_workflow.public.v1.common import ModuleId


def stable_uuid(domain: str, value: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"data-platform:{domain}:{value}")


def success_status(
    command: ProcessingStepCommandV1,
    *,
    producer_module: str,
    checkpoint_id: UUID,
    checkpoint_checksum: str,
    artifact_id: UUID,
    artifact_kind: str,
    artifact_checksum: str,
) -> ProcessingStepStatusV1:
    effect_receipt = hashlib.sha256(
        f"{command.semantic_effect_key}:{artifact_checksum}".encode()
    ).hexdigest()
    return ProcessingStepStatusV1.model_validate(
        {
            "status_id": stable_uuid("status", f"{command.command_id}:{artifact_checksum}"),
            "command_id": command.command_id,
            "organization_id": command.context.organization_id,
            "run_id": command.context.run_id,
            "step_run_id": command.context.step_run_id,
            "producer_module": producer_module,
            "state": "SUCCEEDED",
            "attempt": command.attempt,
            "fencing_token": command.fencing_token,
            "retryable": False,
            "reason_code": None,
            "checkpoint": CheckpointReferenceV1(
                checkpoint_reference_id=checkpoint_id,
                owner_module=cast(ModuleId, producer_module),
                checkpoint_version="1.0",
                checkpoint_id=str(checkpoint_id),
                checksum_sha256=checkpoint_checksum,
            ),
            "output_artifacts": (
                {
                    "artifact_id": artifact_id,
                    "artifact_kind": artifact_kind,
                    "artifact_version": 1,
                    "checksum_sha256": artifact_checksum,
                },
            ),
            "evidence": (),
            "effect_receipt_id": effect_receipt,
            "occurred_at": datetime.now(UTC),
            "correlation": command.context.correlation,
        }
    )


def failure_status(
    command: ProcessingStepCommandV1,
    *,
    producer_module: str,
    reason_code: str,
    retryable: bool = False,
) -> ProcessingStepStatusV1:
    return ProcessingStepStatusV1.model_validate(
        {
            "status_id": stable_uuid("failure", f"{command.command_id}:{reason_code}"),
            "command_id": command.command_id,
            "organization_id": command.context.organization_id,
            "run_id": command.context.run_id,
            "step_run_id": command.context.step_run_id,
            "producer_module": producer_module,
            "state": "RETRYABLE_FAILED" if retryable else "NON_RETRYABLE_FAILED",
            "attempt": command.attempt,
            "fencing_token": command.fencing_token,
            "retryable": retryable,
            "reason_code": reason_code,
            "checkpoint": None,
            "output_artifacts": (),
            "evidence": (),
            "effect_receipt_id": None,
            "occurred_at": datetime.now(UTC),
            "correlation": command.context.correlation,
        }
    )


def _citation_locator(element: Any) -> CitationLocatorV1:
    citation = element.citation
    location = citation.location
    if isinstance(location, PdfCitation):
        rendered_location: dict[str, object] = {
            "format": "PDF",
            "page": location.page,
            "block_ordinal": location.block,
        }
        if location.box is not None:
            rendered_location["box"] = {
                "x0": int(location.box[0] * 1000),
                "y0": int(location.box[1] * 1000),
                "x1": int(location.box[2] * 1000),
                "y1": int(location.box[3] * 1000),
            }
    elif isinstance(location, DocxCitation):
        rendered_location = {
            "format": "DOCX",
            "block_ordinal": location.block,
            "paragraph_ordinal": location.paragraph,
            "table_ordinal": location.table,
            "row_ordinal": location.row,
            "cell_ordinal": location.column,
        }
    elif isinstance(location, TxtCitation):
        rendered_location = {
            "format": "TXT",
            "byte_start": location.byte_start,
            "byte_end_exclusive": location.byte_end_exclusive,
            "line_start": location.line_start,
            "line_end": location.line_end,
            "block_ordinal": location.block,
            "paragraph_ordinal": location.paragraph,
        }
    else:  # pragma: no cover - closed citation union
        raise ValueError("L2-M03-CITATION-UNSUPPORTED")
    return CitationLocatorV1.model_validate(
        {
            "locator_id": citation.locator_id,
            "document_version_id": citation.document_version_id,
            "element_id": citation.element_id,
            "raw_file_sha256": citation.raw_file_sha256,
            "provider_version": citation.provider_version,
            "location": rendered_location,
        }
    )


class DocumentExtractionExecutor:
    """Materialize, route, parse, checkpoint and seal one immutable published file."""

    def __init__(
        self,
        extraction: Any,
        uow_factory: Any,
        artifacts: LocalDocumentArtifactStore,
    ) -> None:
        self.extraction = extraction
        self.uow_factory = uow_factory
        self.artifacts = artifacts

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        intake = self.extraction.consume_step(command)
        terminal_batch_id = stable_uuid("m03-batch", command.semantic_effect_key)
        if intake.session.state == "SUCCEEDED":
            reference = self.artifacts.get_reference(
                command.context.organization_id, terminal_batch_id
            )
            checkpoint_id = intake.session.checkpoint_reference_id
            if checkpoint_id is None:
                raise ValueError("L2-M03-CHECKPOINT-NOT-FOUND")
            return success_status(
                command,
                producer_module="L2-M03",
                checkpoint_id=checkpoint_id,
                checkpoint_checksum=hashlib.sha256(
                    f"{checkpoint_id}:{reference.root_checksum}".encode()
                ).hexdigest(),
                artifact_id=terminal_batch_id,
                artifact_kind="DOCUMENT_EXTRACTION_BATCH",
                artifact_checksum=reference.root_checksum,
            )
        handoff = command.source_handoff
        if handoff is None:
            raise ValueError("L2-M03-BINDING-MISMATCH")
        read_reference = handoff.read_reference
        asset = handoff.published_asset
        policy = ExtractionPolicy()
        request = FileAssetReadRequestV2(
            organization_id=command.context.organization_id,
            source_id=read_reference.source_id,
            config_version_id=read_reference.config_version_id,
            manifest_id=read_reference.manifest_id,
            manifest_version=read_reference.manifest_version,
            reference_id=read_reference.reference_id,
            asset_id=asset.asset_id,
            adapter_pin=read_reference.adapter_pin,
            read_policy_version="document-extraction-mvp-v1",
        )
        verified = self.extraction.materialize_file(request, policy)
        route = self.extraction.route_file(command.context.organization_id, verified, policy)
        source_digest = source_binding_id(
            {
                "organization_id": command.context.organization_id,
                "source_id": str(read_reference.source_id),
                "manifest_id": str(read_reference.manifest_id),
                "manifest_version": read_reference.manifest_version,
                "asset_id": asset.asset_id,
            }
        )
        raw_sha = verified.receipt.sealed_sha256
        if raw_sha is None:
            raise ValueError("L2-M03-IMMUTABLE-EVIDENCE-MISSING")
        document_id = document_version_id(
            {
                "source_binding": source_digest,
                "raw_file_sha256": raw_sha,
                "provider_version": verified.handle.descriptor.snapshot.provider_version,
                "parser_policy": policy.checksum,
            }
        )
        raw_checkpoint = ExtractionCheckpoint(
            reference_id=stable_uuid("m03-raw-checkpoint", command.semantic_effect_key),
            sequence=1,
            source_binding_digest=source_digest,
            phase="MATERIALIZING",
            position=CheckpointPosition("RAW_BYTES", verified.receipt.expected_size),
        )
        with self.uow_factory() as uow:
            persisted_checkpoint = uow.store.get_checkpoint(
                command.context.organization_id, intake.session.session_id
            )
            persisted_units = uow.store.list_units(
                command.context.organization_id, intake.session.session_id
            )
        if persisted_checkpoint is None:
            materializing = intake.session.transition(
                "MATERIALIZING",
                now=datetime.now(UTC),
                fencing_token=command.fencing_token,
                checkpoint_reference_id=raw_checkpoint.reference_id,
            )
            with self.uow_factory() as uow:
                uow.store.commit_raw(
                    materializing,
                    verified.receipt,
                    raw_checkpoint,
                    expected_revision=intake.session.revision,
                )
                uow.commit()
            parsing = materializing.transition(
                "PARSING",
                now=datetime.now(UTC),
                fencing_token=command.fencing_token,
            )
            elements_list: list[Any] = []
            receipts: list[ParserUnitReceipt] = []
            start_position = 0
            start_secondary = 0
            prior_checkpoint = raw_checkpoint
            current_session = parsing
            expected_revision = materializing.revision
            sequence = 2
        else:
            if (
                persisted_checkpoint.source_binding_digest != source_digest
                or persisted_checkpoint.raw_file_identity_digest not in {None, raw_sha}
                or persisted_checkpoint.parser_policy_digest not in {None, policy.checksum}
            ):
                raise ValueError("L2-M03-CHECKPOINT-MISMATCH")
            if persisted_checkpoint.phase == "TERMINAL":
                raise ValueError("L2-M03-TERMINAL-ARTIFACT-MISSING")
            elements_list = [
                element
                for receipt in persisted_units
                for element in self.artifacts.read_unit(
                    command.context.organization_id, receipt.unit_id
                )
            ]
            receipts = list(persisted_units)
            if persisted_checkpoint.phase == "MATERIALIZING":
                start_position, start_secondary = 0, 0
                parsing = intake.session.transition(
                    "PARSING",
                    now=datetime.now(UTC),
                    fencing_token=command.fencing_token,
                )
                current_session = parsing
                expected_revision = intake.session.revision
            else:
                start_secondary = persisted_checkpoint.position.secondary or 0
                start_position = persisted_checkpoint.position.primary
                current_session = intake.session
                expected_revision = intake.session.revision
            prior_checkpoint = persisted_checkpoint
            sequence = persisted_checkpoint.sequence + 1
        while True:
            parser_unit_id = unit_id(
                {
                    "document_version_id": document_id,
                    "format": route.format,
                    "start": start_position,
                    "secondary": start_secondary,
                    "policy": policy.checksum,
                }
            )
            parser_input = ParserUnitInput(
                unit_id=parser_unit_id,
                format=route.format,
                raw_file_reference=verified.raw_reference,
                raw_file_sha256=raw_sha,
                document_version_id=document_id,
                provider_version=verified.handle.descriptor.snapshot.provider_version,
                reading_order_start=len(elements_list) + 1,
                start_position=start_position,
                max_bytes=policy.max_unit_bytes,
                max_elements=policy.max_unit_elements,
                timeout_seconds=policy.parser_timeout_seconds,
                start_secondary=start_secondary,
            )
            checkpoint = ExtractionCheckpoint(
                reference_id=stable_uuid(
                    "m03-parser-checkpoint",
                    f"{command.semantic_effect_key}:{start_position}",
                ),
                sequence=sequence,
                prior_reference_id=prior_checkpoint.reference_id,
                source_binding_digest=source_digest,
                raw_file_identity_digest=raw_sha,
                parser_policy_digest=policy.checksum,
                phase="PARSING",
                position=CheckpointPosition(
                    route.format,
                    max(1, start_position) if route.format != "TXT" else start_position,
                    start_secondary or None,
                ),
            )
            current_session = replace(
                current_session,
                revision=expected_revision + 1,
                checkpoint_reference_id=checkpoint.reference_id,
            )
            commit = self.extraction.extract_next_unit(
                UnitWork(
                    session=current_session,
                    checkpoint=checkpoint,
                    parser_input=parser_input,
                )
            )
            committed_checkpoint = replace(
                checkpoint,
                position=CheckpointPosition(
                    route.format,
                    (
                        max(1, commit.next_position)
                        if route.format != "TXT"
                        else commit.next_position
                    ),
                    commit.next_secondary or None,
                ),
            )
            unit_elements = commit.elements
            receipt = ParserUnitReceipt(
                unit_id=parser_unit_id,
                sequence=sequence,
                first_reading_order=unit_elements[0].reading_order,
                last_reading_order=unit_elements[-1].reading_order,
                element_count=len(unit_elements),
                checksum=hashlib.sha256(extraction_canonical_json(unit_elements)).hexdigest(),
            )
            self.artifacts.stage_unit(
                command.context.organization_id, parser_unit_id, unit_elements
            )
            with self.uow_factory() as uow:
                uow.store.commit_unit(
                    current_session,
                    receipt,
                    committed_checkpoint,
                    expected_revision=expected_revision,
                )
                uow.commit()
            elements_list.extend(unit_elements)
            receipts.append(receipt)
            prior_checkpoint = committed_checkpoint
            expected_revision = current_session.revision
            sequence += 1
            if commit.complete:
                break
            progressed = commit.next_position > start_position or (
                commit.next_position == start_position
                and (
                    commit.next_secondary > start_secondary
                    or (start_secondary > 0 and commit.next_secondary == 0)
                )
            )
            if not progressed:
                raise ValueError("L2-M03-NON_PROGRESSING-CURSOR")
            start_position = commit.next_position
            start_secondary = commit.next_secondary

        elements = tuple(elements_list)

        output_checksum = hashlib.sha256(extraction_canonical_json(elements)).hexdigest()
        root_checksum = hashlib.sha256(
            b"L2-M03-SEALED-ROOT-V1\0"
            + extraction_canonical_json(
                {
                    "document_version_id": document_id,
                    "output_checksum": output_checksum,
                    "units": tuple(receipts),
                }
            )
        ).hexdigest()
        document = CompleteDocument(
            document_version_id=document_id,
            raw_file_sha256=raw_sha,
            parser_policy_digest=policy.checksum,
            elements=elements,
            units=tuple(receipts),
            output_checksum=output_checksum,
            root_checksum=root_checksum,
        )
        batch_id = stable_uuid("m03-batch", command.semantic_effect_key)
        terminal_checkpoint = ExtractionCheckpoint(
            reference_id=stable_uuid("m03-terminal-checkpoint", command.semantic_effect_key),
            sequence=sequence,
            prior_reference_id=prior_checkpoint.reference_id,
            source_binding_digest=source_digest,
            raw_file_identity_digest=raw_sha,
            parser_policy_digest=policy.checksum,
            phase="TERMINAL",
            position=CheckpointPosition("EOF", len(elements)),
            unit_batch_id=str(batch_id),
        )
        public_elements = tuple(
            DocumentElementV1(
                document_version_id=item.document_version_id,
                element_id=item.element_id,
                kind="TABLE_CELL" if item.kind == "CELL" else item.kind,
                parent_element_id=item.parent_element_id,
                reading_order=item.reading_order,
                format_ordinal=item.format_ordinal,
                text=item.text,
                citation=_citation_locator(item),
                element_checksum=item.element_checksum,
            )
            for item in elements
        )
        snapshot = verified.handle.descriptor.snapshot
        page_count = max(
            (
                item.citation.location.page
                for item in elements
                if isinstance(item.citation.location, PdfCitation)
            ),
            default=0,
        )
        canonical_size = len(
            extraction_canonical_json(
                tuple(item.model_dump(mode="json") for item in public_elements)
            )
        )
        public_document = DocumentVersionV1(
            document_version_id=document_id,
            organization_id=command.context.organization_id,
            run_id=command.context.run_id,
            step_run_id=command.context.step_run_id,
            source_id=snapshot.source_id,
            config_version_id=snapshot.config_version_id,
            manifest_id=snapshot.manifest_id,
            manifest_version=snapshot.manifest_version,
            reference_id=snapshot.reference_id,
            asset_id=snapshot.asset_id,
            adapter_pin=DocumentAdapterBindingV1(
                key=snapshot.adapter_pin.key,
                version=snapshot.adapter_pin.version,
                checksum=snapshot.adapter_pin.checksum,
            ),
            provider_file_id=snapshot.provider_file_id,
            provider_version=snapshot.provider_version,
            provider_modified_at=snapshot.provider_modified_at,
            mime_type=snapshot.mime_type,
            validated_format=route.format,
            size_bytes=snapshot.size,
            provider_checksum=snapshot.provider_checksum,
            etag=snapshot.etag,
            raw_file_sha256=raw_sha,
            raw_file_reference=verified.raw_reference,
            parser_name=route.parser_name,
            parser_version=route.parser_version,
            parser_config_checksum=policy.checksum,
            extraction_policy_id=policy.policy_id,
            extraction_policy_version=policy.version,
            page_count=page_count,
            element_count=len(public_elements),
            paragraph_count=sum(item.kind == "PARAGRAPH" for item in elements),
            table_count=sum(item.kind == "TABLE" for item in elements),
            cell_count=sum(item.kind == "CELL" for item in elements),
            canonical_size_bytes=canonical_size,
            output_checksum=output_checksum,
            created_at=datetime.now(UTC),
            correlation_id=command.context.correlation.correlation_id,
            causation_id=command.context.correlation.causation_id,
        )
        artifact = ImmutableArtifactReferenceV1(
            artifact_id=batch_id,
            artifact_kind="DOCUMENT_EXTRACTION_BATCH",
            artifact_version=1,
            checksum_sha256=root_checksum,
        )
        reference = DocumentExtractionBatchReferenceV1(
            organization_id=command.context.organization_id,
            run_id=command.context.run_id,
            step_run_id=command.context.step_run_id,
            source_id=snapshot.source_id,
            config_version_id=snapshot.config_version_id,
            manifest_id=snapshot.manifest_id,
            manifest_version=snapshot.manifest_version,
            reference_id=snapshot.reference_id,
            asset_id=snapshot.asset_id,
            batch_reference_id=batch_id,
            artifact=artifact,
            document_version_id=document_id,
            element_count=len(public_elements),
            page_count=page_count,
            table_count=public_document.table_count,
            cell_count=public_document.cell_count,
            canonical_size_bytes=canonical_size,
            output_checksum=output_checksum,
            root_checksum=root_checksum,
            terminal_checkpoint_reference_id=terminal_checkpoint.reference_id,
        )
        self.artifacts.seal(reference, public_document, public_elements)
        checkpoint_checksum = hashlib.sha256(
            extraction_canonical_json(asdict(terminal_checkpoint))
        ).hexdigest()
        status = success_status(
            command,
            producer_module="L2-M03",
            checkpoint_id=terminal_checkpoint.reference_id,
            checkpoint_checksum=checkpoint_checksum,
            artifact_id=batch_id,
            artifact_kind="DOCUMENT_EXTRACTION_BATCH",
            artifact_checksum=root_checksum,
        )
        sealing = current_session.transition(
            "SEALING", now=datetime.now(UTC), fencing_token=command.fencing_token
        )
        with self.uow_factory() as uow:
            uow.store.save_session(sealing, expected_revision=current_session.revision)
            uow.commit()
        succeeded = sealing.transition(
            "SUCCEEDED",
            now=datetime.now(UTC),
            fencing_token=command.fencing_token,
            checkpoint_reference_id=terminal_checkpoint.reference_id,
        )
        with self.uow_factory() as uow:
            uow.store.seal_document(
                succeeded,
                document,
                terminal_checkpoint,
                status.model_dump_json(exclude_none=False).encode(),
                expected_revision=sealing.revision,
            )
            uow.commit()
        return status


def _bson_value(
    value: BsonValueV1,
) -> tuple[FieldState, NormalizedValueV1 | None, EmptySubtype | None]:
    if value.type == "NULL":
        return FieldState.EXPLICIT_NULL, None, None
    if value.type == "BOOLEAN":
        return FieldState.VALID, NormalizedValueV1(kind=ValueKind.BOOLEAN, value=value.value), None
    if value.type in {"INT32", "INT64"}:
        return FieldState.VALID, NormalizedValueV1(kind=ValueKind.INTEGER, value=value.value), None
    if value.type == "STRING":
        text = str(value.value)
        if text == "":
            return FieldState.EMPTY, None, EmptySubtype.ZERO_LENGTH
        if text.isspace():
            return FieldState.EMPTY, None, EmptySubtype.WHITESPACE_ONLY
        return FieldState.VALID, NormalizedValueV1(kind=ValueKind.TEXT, value=text), None
    if value.type == "ARRAY":
        if not value.values:
            return FieldState.EMPTY, None, EmptySubtype.EMPTY_COLLECTION
        items = tuple(
            _bson_value(item)[1] or NormalizedValueV1(kind=ValueKind.TEXT, value=item.type)
            for item in value.values
        )
        return FieldState.VALID, NormalizedValueV1(kind=ValueKind.ARRAY, items=items), None
    if value.type == "DOCUMENT":
        if not value.entries:
            return FieldState.EMPTY, None, EmptySubtype.EMPTY_OBJECT
        entries = tuple(
            (
                item.key,
                _bson_value(item.value)[1]
                or NormalizedValueV1(kind=ValueKind.TEXT, value=item.value.type),
            )
            for item in value.entries
        )
        return FieldState.VALID, NormalizedValueV1(kind=ValueKind.OBJECT, entries=entries), None
    rendered = value.value or value.bits_hex or value.bid_hex or value.base64 or value.type
    return FieldState.VALID, NormalizedValueV1(kind=ValueKind.TEXT, value=str(rendered)), None


def _normalized_field(
    *,
    artifact: ImmutableArtifactReferenceV1,
    source_identity: str,
    path: str,
    raw: BsonValueV1,
) -> NormalizedFieldV1:
    raw_checksum = normalization_checksum("L2-M04-RAW-V1", raw.model_dump(mode="json"))
    field_id = normalization_checksum(
        "L2-M04-FIELD-ID-V1", {"source": source_identity, "path": path, "raw": raw_checksum}
    )
    state, value, empty = _bson_value(raw)
    material = {
        "field_id": field_id,
        "path": path,
        "state": state.value,
        "value": None if value is None else value.model_dump(mode="json", exclude_none=True),
        "raw": raw_checksum,
    }
    return NormalizedFieldV1(
        field_id=field_id,
        canonical_path=path,
        state=state,
        value=value,
        empty_subtype=empty,
        evidence=(
            RawEvidenceReferenceV1(
                upstream_artifact=artifact,
                source_identity=source_identity,
                source_path=path,
                raw_value_checksum=raw_checksum,
            ),
        ),
        mapping_rule_id="mongodb-pass-through-v1",
        transformation_reason="CANONICAL_REPRESENTATION",
        field_checksum=normalization_checksum("L2-M04-FIELD-V1", material),
    )


def _normalized_document_field(
    *,
    artifact: ImmutableArtifactReferenceV1,
    element: DocumentElementV1,
) -> NormalizedFieldV1:
    path = f"elements.{element.reading_order}.text"
    raw_checksum = element.element_checksum
    text = element.text if element.text is not None else element.kind
    value = NormalizedValueV1(kind=ValueKind.TEXT, value=text)
    material = {
        "element": element.element_id,
        "path": path,
        "raw": raw_checksum,
        "value": text,
    }
    return NormalizedFieldV1(
        field_id=normalization_checksum("L2-M04-DOCUMENT-FIELD-ID-V1", material),
        canonical_path=path,
        state=FieldState.VALID,
        value=value,
        evidence=(
            RawEvidenceReferenceV1(
                upstream_artifact=artifact,
                source_identity=element.element_id,
                source_path=path,
                raw_value_checksum=raw_checksum,
            ),
        ),
        mapping_rule_id="document-representation-v1",
        transformation_reason="CANONICAL_REPRESENTATION",
        field_checksum=normalization_checksum("L2-M04-DOCUMENT-FIELD-V1", material),
    )


class MongoNormalizationExecutor:
    """Resolve an M02 batch, preserve every top-level BSON field, and seal M04 output."""

    def __init__(
        self,
        ingestion: Any,
        normalization: Any,
        uow_factory: Any,
        documents: LocalDocumentArtifactStore,
    ) -> None:
        self.ingestion = ingestion
        self.normalization = normalization
        self.uow_factory = uow_factory
        self.documents = documents

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        intake = self.normalization.consume_step(command)
        artifact = command.input_artifacts[0]
        if artifact.artifact_kind == "DOCUMENT_EXTRACTION_BATCH":
            return self._normalize_document(command, intake.session_id, artifact)
        if artifact.artifact_kind not in {"RAW_ENVELOPE_BATCH", "RAW_ENVELOPE_COLLECTION"}:
            raise ValueError("L2-M04-INPUT-KIND-UNSUPPORTED")
        envelopes: list[Any] = []
        if artifact.artifact_kind == "RAW_ENVELOPE_COLLECTION":
            reference = self.ingestion.resolve_raw_collection_reference(
                RawEnvelopeCollectionResolveRequestV1(
                    organization_id=command.context.organization_id, artifact=artifact
                )
            )
            cursor: str | None = None
            consumed_pages = 0
            while True:
                collection_page = self.ingestion.read_raw_collection_page(
                    RawEnvelopeCollectionPageRequestV1(
                        organization_id=command.context.organization_id,
                        root_reference_id=reference.root_reference_id,
                        root_checksum=reference.ordered_page_root_checksum,
                        cursor=cursor,
                    )
                )
                for descriptor in collection_page.pages:
                    batch = self.ingestion.read_raw_batch(
                        RawEnvelopeBatchReadRequestV1(
                            organization_id=command.context.organization_id,
                            artifact_id=descriptor.artifact.artifact_id,
                            artifact_checksum=descriptor.batch_checksum,
                            manifest_id=descriptor.manifest_id,
                            manifest_version=descriptor.manifest_version,
                            asset_id=descriptor.asset_id,
                        )
                    )
                    if len(batch.envelopes) != descriptor.record_count:
                        raise ValueError("L2-M04-UPSTREAM-COUNT-MISMATCH")
                    envelopes.extend(batch.envelopes)
                    consumed_pages += 1
                cursor = collection_page.next_cursor
                if cursor is None:
                    break
            if (
                consumed_pages != reference.page_count
                or len(envelopes) != reference.total_record_count
            ):
                raise ValueError("L2-M04-UPSTREAM-COUNT-MISMATCH")
        else:
            reference = self.ingestion.resolve_raw_batch_reference(
                RawEnvelopeBatchResolveRequestV1(
                    organization_id=command.context.organization_id, artifact=artifact
                )
            )
            batch = self.ingestion.read_raw_batch(
                RawEnvelopeBatchReadRequestV1(
                    organization_id=command.context.organization_id,
                    artifact_id=artifact.artifact_id,
                    artifact_checksum=artifact.checksum_sha256,
                    manifest_id=reference.manifest_id,
                    manifest_version=reference.manifest_version,
                    asset_id=reference.asset_id,
                )
            )
            envelopes.extend(batch.envelopes)
        source = SourceBindingV1(
            source_id=reference.source_id,
            config_version_id=reference.config_version_id,
            manifest_id=reference.manifest_id,
            manifest_version=reference.manifest_version,
            reference_id=reference.reference_id,
            asset_id=reference.asset_id,
        )
        binding_data = {
            "organization_id": command.context.organization_id,
            "input_kind": artifact.artifact_kind,
            "artifact": artifact,
            "source": source,
            "upstream_batch_checksum": artifact.checksum_sha256,
        }
        binding = NormalizationInputBindingV1.model_validate(
            {**binding_data, "input_binding_digest": "0" * 64}
        )
        binding = binding.model_copy(
            update={"input_binding_digest": input_binding_digest(binding)}
        )
        policy_data = {
            "normalization_policy_id": "mongodb-lossless-v1",
            "normalization_policy_version": "1.0",
            "normalization_policy_checksum": normalization_checksum(
                "L2-M04-POLICY-V1", {"kind": "mongodb-lossless"}
            ),
            "mapping_policy_id": "mongodb-pass-through-v1",
            "mapping_policy_version": "1.0",
            "mapping_policy_checksum": normalization_checksum(
                "L2-M04-MAPPING-V1", {"kind": "top-level-pass-through"}
            ),
            "canonicalization_version": "L2-M04-CANONICAL-JSON-V1",
        }
        policy = PolicyBindingV1.model_validate(
            {**policy_data, "binding_digest": "0" * 64}
        )
        policy = policy.model_copy(
            update={"binding_digest": policy_binding_digest(policy)}
        )
        if input_binding_digest(binding) != binding.input_binding_digest:
            raise ValueError("L2-M04-BINDING-MISMATCH")
        if policy_binding_digest(policy) != policy.binding_digest:
            raise ValueError("L2-M04-BINDING-MISMATCH")

        outputs: list[NormalizedRecordV1] = []
        for envelope in batch.envelopes:
            entries = envelope.raw_document.entries or ()
            fields = tuple(
                _normalized_field(
                    artifact=artifact,
                    source_identity=envelope.record_id,
                    path=item.key,
                    raw=item.value,
                )
                for item in entries
            )
            if not fields:
                continue
            lineage_root = normalization_checksum(
                "L2-M04-LINEAGE-V1", [item.field_checksum for item in fields]
            )
            observation_root = normalization_checksum("L2-M04-OBSERVATIONS-V1", [])
            output_id = normalization_checksum(
                "L2-M04-OUTPUT-ID-V1",
                {"record": envelope.record_id, "policy": policy.binding_digest},
            )
            material = {
                "output_id": output_id,
                "input": binding.input_binding_digest,
                "policy": policy.binding_digest,
                "fields": [item.field_checksum for item in fields],
            }
            outputs.append(
                NormalizedRecordV1(
                    organization_id=command.context.organization_id,
                    run_id=command.context.run_id,
                    step_run_id=command.context.step_run_id,
                    output_id=output_id,
                    output_version=1,
                    input_binding=binding,
                    policy_binding=policy,
                    completeness=Completeness.COMPLETE,
                    fields=fields,
                    lineage_root=lineage_root,
                    observation_root=observation_root,
                    created_at=envelope.ingested_at,
                    output_checksum=normalization_checksum("L2-M04-OUTPUT-V1", material),
                    source_record_id=envelope.record_id,
                )
            )
        checkpoint_id = stable_uuid("m04-checkpoint", command.semantic_effect_key)
        batch_id = stable_uuid("m04-batch", command.semantic_effect_key)
        payload = canonical_bytes([item.model_dump(mode="json") for item in outputs])
        lineage_root = normalization_checksum(
            "L2-M04-BATCH-LINEAGE-V1", [item.lineage_root for item in outputs]
        )
        observation_root = normalization_checksum(
            "L2-M04-BATCH-OBSERVATIONS-V1", [item.observation_root for item in outputs]
        )
        if outputs:
            self.normalization.normalize_next_unit(
                organization_id=command.context.organization_id,
                session_id=intake.session_id,
                checkpoint_id=stable_uuid("m04-unit-checkpoint", command.semantic_effect_key),
                policy_binding_digest=policy.binding_digest,
                input_checksum=artifact.checksum_sha256,
                position=0,
                canonical_payload=payload,
                lineage_root=lineage_root,
                observation_root=observation_root,
            )
        seal = self.normalization.seal_batch(
            organization_id=command.context.organization_id,
            session_id=intake.session_id,
            batch_id=batch_id,
            checkpoint_id=checkpoint_id,
            output_kind=OutputKind.NORMALIZED_RECORD,
            output_count=len(outputs),
            input_checksum=artifact.checksum_sha256,
            policy_binding_digest=policy.binding_digest,
            root_material={
                "outputs": [item.output_checksum for item in outputs],
                "policy": policy.binding_digest,
            },
            status_payload=b"M04_TERMINAL",
        )
        page_material = {
            "batch_id": str(batch_id),
            "root": seal.root_checksum,
            "outputs": [item.output_checksum for item in outputs],
        }
        page = NormalizationBatchPageV1(
            organization_id=command.context.organization_id,
            batch_id=batch_id,
            root_checksum=seal.root_checksum,
            outputs=tuple(outputs),
            next_cursor=None,
            page_checksum=normalization_checksum("L2-M04-PAGE-V1", page_material),
        )
        with self.uow_factory() as uow:
            uow.store.put_page(page)
            uow.commit()
        return success_status(
            command,
            producer_module="L2-M04",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=normalization_checksum(
                "L2-M04-TERMINAL-CHECKPOINT-V1", {"root": seal.root_checksum}
            ),
            artifact_id=batch_id,
            artifact_kind="NORMALIZATION_BATCH",
            artifact_checksum=seal.root_checksum,
        )

    def _normalize_document(
        self,
        command: ProcessingStepCommandV1,
        session_id: UUID,
        artifact: ImmutableArtifactReferenceV1,
    ) -> ProcessingStepStatusV1:
        reference = self.documents.resolve(
            DocumentExtractionBatchResolveRequestV1(
                organization_id=command.context.organization_id,
                artifact=artifact,
            )
        )
        elements: list[DocumentElementV1] = []
        cursor: str | None = None
        document: DocumentVersionV1 | None = None
        while True:
            page = self.documents.read_page(
                DocumentExtractionBatchReadRequestV1(
                    organization_id=command.context.organization_id,
                    artifact_id=artifact.artifact_id,
                    artifact_checksum=artifact.checksum_sha256,
                    manifest_id=reference.manifest_id,
                    manifest_version=reference.manifest_version,
                    asset_id=reference.asset_id,
                    document_version_id=reference.document_version_id,
                    cursor=cursor,
                )
            )
            document = page.document
            elements.extend(page.elements)
            cursor = page.next_cursor
            if cursor is None:
                break
        if document is None or not elements:
            raise ValueError("L2-M04-DOCUMENT-EMPTY")
        source = SourceBindingV1(
            source_id=reference.source_id,
            config_version_id=reference.config_version_id,
            manifest_id=reference.manifest_id,
            manifest_version=reference.manifest_version,
            reference_id=reference.reference_id,
            asset_id=reference.asset_id,
        )
        parser_lineage = normalization_checksum(
            "L2-M04-PARSER-LINEAGE-V1",
            {
                "parser": document.parser_name,
                "version": document.parser_version,
                "config": document.parser_config_checksum,
                "raw": document.raw_file_sha256,
            },
        )
        binding = NormalizationInputBindingV1(
            organization_id=command.context.organization_id,
            input_kind=InputKind.DOCUMENT_EXTRACTION_BATCH,
            artifact=artifact,
            source=source,
            upstream_batch_checksum=artifact.checksum_sha256,
            document_version_id=document.document_version_id,
            parser_lineage_root=parser_lineage,
            input_binding_digest="0" * 64,
        )
        binding = binding.model_copy(
            update={"input_binding_digest": input_binding_digest(binding)}
        )
        policy = PolicyBindingV1(
            normalization_policy_id="document-representation-v1",
            normalization_policy_version="1.0",
            normalization_policy_checksum=normalization_checksum(
                "L2-M04-POLICY-V1", {"kind": "document-representation"}
            ),
            mapping_policy_id="document-element-pass-through-v1",
            mapping_policy_version="1.0",
            mapping_policy_checksum=normalization_checksum(
                "L2-M04-MAPPING-V1", {"kind": "document-elements"}
            ),
            binding_digest="0" * 64,
        )
        policy = policy.model_copy(update={"binding_digest": policy_binding_digest(policy)})
        normalized_elements: list[NormalizedDocumentElementV1] = []
        aggregate_fields: list[NormalizedFieldV1] = []
        for element in elements:
            field = _normalized_document_field(artifact=artifact, element=element)
            aggregate_fields.append(field)
            location = element.citation.location
            row = getattr(location, "row_ordinal", None)
            column = getattr(location, "cell_ordinal", None)
            kind = (
                DocumentElementKind.CELL
                if element.kind == "TABLE_CELL"
                else DocumentElementKind(element.kind)
            )
            normalized_elements.append(
                NormalizedDocumentElementV1(
                    document_element_id=stable_uuid("m04-element", element.element_id),
                    element_kind=kind,
                    reading_order=element.reading_order,
                    citation_locator_id=stable_uuid(
                        "m04-citation", element.citation.locator_id
                    ),
                    extracted_text_checksum=(
                        normalization_checksum("L2-M04-TEXT-V1", element.text)
                        if element.text is not None
                        else None
                    ),
                    parent_element_id=(
                        stable_uuid("m04-element", element.parent_element_id)
                        if element.parent_element_id is not None
                        else None
                    ),
                    table_row=(row - 1 if row is not None else None),
                    table_column=(column - 1 if column is not None else None),
                    fields=(field,),
                    element_checksum=normalization_checksum(
                        "L2-M04-DOCUMENT-ELEMENT-V1",
                        {
                            "source": element.element_checksum,
                            "field": field.field_checksum,
                        },
                    ),
                )
            )
        lineage_root = normalization_checksum(
            "L2-M04-LINEAGE-V1", [item.field_checksum for item in aggregate_fields]
        )
        observation_root = normalization_checksum("L2-M04-OBSERVATIONS-V1", [])
        output_id = normalization_checksum(
            "L2-M04-OUTPUT-ID-V1",
            {"document": document.document_version_id, "policy": policy.binding_digest},
        )
        output = NormalizedArtifactV1(
            organization_id=command.context.organization_id,
            run_id=command.context.run_id,
            step_run_id=command.context.step_run_id,
            output_id=output_id,
            output_version=1,
            input_binding=binding,
            policy_binding=policy,
            completeness=Completeness.COMPLETE,
            fields=tuple(aggregate_fields),
            lineage_root=lineage_root,
            observation_root=observation_root,
            created_at=datetime.now(UTC),
            output_checksum=normalization_checksum(
                "L2-M04-OUTPUT-V1",
                {
                    "output": output_id,
                    "elements": [item.element_checksum for item in normalized_elements],
                },
            ),
            document_version_id=document.document_version_id,
            elements=tuple(normalized_elements),
        )
        checkpoint_id = stable_uuid("m04-checkpoint", command.semantic_effect_key)
        batch_id = stable_uuid("m04-batch", command.semantic_effect_key)
        payload = canonical_bytes(output.model_dump(mode="json"))
        self.normalization.normalize_next_unit(
            organization_id=command.context.organization_id,
            session_id=session_id,
            checkpoint_id=stable_uuid("m04-unit-checkpoint", command.semantic_effect_key),
            policy_binding_digest=policy.binding_digest,
            input_checksum=artifact.checksum_sha256,
            position=0,
            canonical_payload=payload,
            lineage_root=lineage_root,
            observation_root=observation_root,
        )
        seal = self.normalization.seal_batch(
            organization_id=command.context.organization_id,
            session_id=session_id,
            batch_id=batch_id,
            checkpoint_id=checkpoint_id,
            output_kind=OutputKind.NORMALIZED_ARTIFACT,
            output_count=1,
            input_checksum=artifact.checksum_sha256,
            policy_binding_digest=policy.binding_digest,
            root_material={
                "outputs": [output.output_checksum],
                "policy": policy.binding_digest,
            },
            status_payload=b"M04_TERMINAL",
        )
        normalization_page = NormalizationBatchPageV1(
            organization_id=command.context.organization_id,
            batch_id=batch_id,
            root_checksum=seal.root_checksum,
            outputs=(output,),
            next_cursor=None,
            page_checksum=normalization_checksum(
                "L2-M04-PAGE-V1",
                {
                    "batch_id": str(batch_id),
                    "root": seal.root_checksum,
                    "outputs": [output.output_checksum],
                },
            ),
        )
        with self.uow_factory() as uow:
            uow.store.put_page(normalization_page)
            uow.commit()
        return success_status(
            command,
            producer_module="L2-M04",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=normalization_checksum(
                "L2-M04-TERMINAL-CHECKPOINT-V1", {"root": seal.root_checksum}
            ),
            artifact_id=batch_id,
            artifact_kind="NORMALIZATION_BATCH",
            artifact_checksum=seal.root_checksum,
        )


class EntityResolutionExecutor:
    """Create deterministic singleton entities and a sealed M05 batch.

    Pair linking remains evidence-gated.  With no configured/gold-promoted linkage policy, the
    correct deterministic result is one canonical singleton per normalized record, never a guessed
    merge.
    """

    def __init__(self, normalization: Any, uow_factory: Any) -> None:
        self.normalization = normalization
        self.uow_factory = uow_factory
        self.consume = ConsumeResolutionStep(uow_factory)
        self.seal = SealBatch()

    @staticmethod
    def _entity_type(
        output: NormalizedRecordV1 | NormalizedArtifactV1,
    ) -> EntityType:
        if isinstance(output, NormalizedArtifactV1):
            return EntityType.DOCUMENT_MENTION
        paths = {field.canonical_path.casefold() for field in output.fields}
        if paths & {"order_number", "order_id", "orderid"}:
            return EntityType.ORDER
        if paths & {"ticket_number", "complaint_id", "ticket_id"}:
            return EntityType.TICKET_COMPLAINT
        return EntityType.CUSTOMER

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        artifact = command.input_artifacts[0]
        result = self.consume(
            ResolutionCommand(
                organization_id=command.context.organization_id,
                command_id=str(command.command_id),
                input_artifact_id=str(artifact.artifact_id),
                input_root=artifact.checksum_sha256,
                semantic_effect_key=command.semantic_effect_key,
                fencing_token=command.fencing_token,
            )
        )
        reference = self.normalization.resolve_normalization_batch_reference(
            NormalizationBatchResolveRequestV1(
                organization_id=command.context.organization_id, artifact=artifact
            )
        )
        normalized_outputs: list[NormalizedRecordV1 | NormalizedArtifactV1] = []
        cursor: str | None = None
        while True:
            page = self.normalization.read_normalized_page(
                NormalizationBatchReadRequestV1(
                    organization_id=command.context.organization_id,
                    consumer_module="L2-M05",
                    batch_id=reference.batch_id,
                    root_checksum=reference.root_checksum,
                    cursor=cursor,
                    page_size=500,
                )
            )
            normalized_outputs.extend(
                output
                for output in page.outputs
                if isinstance(output, (NormalizedRecordV1, NormalizedArtifactV1))
            )
            cursor = page.next_cursor
            if cursor is None:
                break
        if len(normalized_outputs) != reference.output_count:
            raise ValueError("L2-M05-UPSTREAM-COUNT-MISMATCH")
        policy_checksum = resolution_digest("runtime-policy", ["singleton-safe", "1.0"])
        snapshots: list[CanonicalEntitySnapshotV1] = []
        for output in page.outputs:
            if not isinstance(output, (NormalizedRecordV1, NormalizedArtifactV1)):
                continue
            member_id = resolution_digest(
                "member-version", [output.output_id, output.output_checksum]
            )
            entity_digest = resolution_digest(
                "entity-id", [command.context.organization_id, member_id]
            )
            entity_id = f"ent_{entity_digest[:32]}"
            snapshot_id = resolution_digest("snapshot-id", [entity_id, member_id, policy_checksum])
            snapshot_checksum = resolution_digest(
                "snapshot", [snapshot_id, member_id, policy_checksum]
            )
            snapshots.append(
                CanonicalEntitySnapshotV1(
                    organization_id=command.context.organization_id,
                    entity_id=entity_id,
                    entity_type=self._entity_type(output),
                    snapshot_id=snapshot_id,
                    snapshot_version=1,
                    member_version_ids=(member_id,),
                    policy_checksum=policy_checksum,
                    snapshot_checksum=snapshot_checksum,
                )
            )
        batch_id = stable_uuid("m05-batch", command.semantic_effect_key)
        checkpoint_id = stable_uuid("m05-checkpoint", command.semantic_effect_key)
        batch = self.seal(
            command.context.organization_id,
            batch_id,
            checkpoint_id,
            (),
            tuple(item.snapshot_checksum for item in snapshots),
            (),
        )
        page_material = {
            "batch": str(batch_id),
            "root": batch.root_checksum,
            "snapshots": [item.snapshot_checksum for item in snapshots],
        }
        output_page = EntityResolutionBatchPageV1(
            organization_id=command.context.organization_id,
            batch_id=batch_id,
            root_checksum=batch.root_checksum,
            decisions=(),
            snapshots=tuple(snapshots),
            relations=(),
            transitions=(),
            evaluations=(),
            next_cursor=None,
            page_checksum=resolution_digest("batch-page", page_material),
        )
        with self.uow_factory() as uow:
            store = uow.store
            for snapshot in snapshots:
                store.append(
                    "snapshots", command.context.organization_id, snapshot.snapshot_id, snapshot
                )
            put_batch = getattr(store, "put_batch", None)
            put_page = getattr(store, "put_page", None)
            if not callable(put_batch) or not callable(put_page):
                raise ValueError("L2-M05-PERSISTENCE-NOT-AVAILABLE")
            put_batch(batch)
            put_page(output_page)
            store.append(
                "effects",
                command.context.organization_id,
                f"{command.semantic_effect_key}:terminal",
                {
                    "state": "SEALED",
                    "batch_id": str(batch_id),
                    "root": batch.root_checksum,
                    "intake": result.reference_id,
                },
            )
            uow.commit()
        return success_status(
            command,
            producer_module="L2-M05",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=resolution_digest(
                "terminal-checkpoint", [str(checkpoint_id), batch.root_checksum]
            ),
            artifact_id=batch_id,
            artifact_kind="ENTITY_RESOLUTION_BATCH",
            artifact_checksum=batch.root_checksum,
        )


__all__ = [
    "DocumentExtractionExecutor",
    "EntityResolutionExecutor",
    "MongoNormalizationExecutor",
    "failure_status",
    "stable_uuid",
    "success_status",
]
