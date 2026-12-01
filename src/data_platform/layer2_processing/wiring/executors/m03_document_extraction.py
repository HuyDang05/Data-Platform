"""M01 step executor adapter for L2-M03."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, replace
from datetime import UTC, datetime
from typing import Any, Protocol

from data_platform.layer1_integration.contracts.v2 import FileAssetReadRequestV2
from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)
from data_platform.layer2_processing.m03_document_extraction.application import UnitWork
from data_platform.layer2_processing.m03_document_extraction.domain import (
    CheckpointPosition,
    CompleteDocument,
    DocumentElement,
    DocxCitation,
    ExtractionCheckpoint,
    ExtractionPolicy,
    ParserUnitInput,
    ParserUnitReceipt,
    PdfCitation,
    TxtCitation,
)
from data_platform.layer2_processing.m03_document_extraction.domain import (
    canonical_json as extraction_canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.domain.identifiers import (
    document_version_id,
    source_binding_id,
    unit_id,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    AdapterBindingV1 as DocumentAdapterBindingV1,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    CitationLocatorV1,
    DocumentElementV1,
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionBatchResolveRequestV1,
    DocumentVersionV1,
)

from .common import stable_uuid, success_status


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


class DocumentArtifactStore(Protocol):
    def stage_unit(
        self, organization_id: str, unit_id: str, elements: tuple[DocumentElement, ...]
    ) -> None: ...

    def read_unit(self, organization_id: str, unit_id: str) -> tuple[DocumentElement, ...]: ...

    def get_reference(
        self, organization_id: str, artifact_id: object
    ) -> DocumentExtractionBatchReferenceV1: ...

    def seal(
        self,
        reference: DocumentExtractionBatchReferenceV1,
        document: DocumentVersionV1,
        elements: tuple[DocumentElementV1, ...],
    ) -> None: ...

    def resolve(
        self, request: DocumentExtractionBatchResolveRequestV1
    ) -> DocumentExtractionBatchReferenceV1: ...

    def read_page(self, request: DocumentExtractionBatchReadRequestV1) -> Any: ...


class DocumentExtractionExecutor:
    """Materialize, route, parse, checkpoint and seal one immutable published file."""

    def __init__(
        self,
        extraction: Any,
        uow_factory: Any,
        artifacts: DocumentArtifactStore,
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
                    # A replay may resume an asset whose previous session
                    # committed a parser unit but never sealed the document.
                    # Unit receipts are keyed by organization + unit_id, so
                    # bind the unit to this semantic execution to prevent a
                    # healthy replay colliding with the abandoned receipt.
                    "semantic_effect_key": command.semantic_effect_key,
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
