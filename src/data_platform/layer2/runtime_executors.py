"""Process-level M03-M05 executors mounted by the shared runtime.

The module intentionally composes owner-public readers and module use cases.  It does not
short-circuit module persistence or pass document/record bodies through M01 messages.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import pickle
import tempfile
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from typing import Any, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from data_platform.layer1.contracts.v2 import FileAssetReadRequestV2
from data_platform.layer2.cleaning_normalization.domain import (
    DuplicateCandidate,
    build_lineage,
    canonical_bytes,
    group_candidates,
    input_binding_digest,
    normalize_field,
    policy_binding_digest,
)
from data_platform.layer2.cleaning_normalization.domain import (
    checksum as normalization_checksum,
)
from data_platform.layer2.cleaning_normalization.ports import (
    DuplicateEvidence,
    NormalizationEvidence,
    OutputVersionReceipt,
    PolicyCatalog,
    RejectedRecordEvidence,
)
from data_platform.layer2.cleaning_normalization.public.v1 import (
    Completeness,
    DocumentElementKind,
    InputKind,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchResolveRequestV1,
    NormalizationInputBindingV1,
    NormalizedArtifactV1,
    NormalizedDocumentElementV1,
    NormalizedFieldV1,
    NormalizedRecordV1,
    ObservationCode,
    ObservationSeverity,
    OutputKind,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ReviewReasonV1,
    SourceBindingV1,
    ValidationObservationV1,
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
    DocumentElement,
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
from data_platform.layer2.entity_resolution.application.runtime_engine import (
    ResolutionRuntimeEngine,
    ResolutionRuntimeResult,
)
from data_platform.layer2.entity_resolution.domain import digest as resolution_digest
from data_platform.layer2.entity_resolution.infrastructure import (
    InMemoryPolicyCatalog as InMemoryResolutionPolicyCatalog,
)
from data_platform.layer2.entity_resolution.infrastructure import (
    LocalBlockingIndex,
    seed_development_resolution_catalog,
)
from data_platform.layer2.entity_resolution.infrastructure import (
    LocalContentStore as LocalResolutionContentStore,
)
from data_platform.layer2.entity_resolution.public.v1 import (
    EntityResolutionBatchPageV1,
)
from data_platform.layer2.processing_workflow.public.v1 import (
    CheckpointReferenceV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)
from data_platform.layer2.processing_workflow.public.v1.common import ModuleId

#: Records normalized and committed as one evidence transaction.  Bounds worker
#: memory and WAN transaction size independently of the collection size.
M04_SLICE_RECORDS = 2_000
#: Public NORMALIZATION_BATCH page size (unchanged M04 -> M05 contract shape).
M04_PAGE_RECORDS = 500
#: Pages (with their output-version receipts) committed per transaction.
M04_PAGES_PER_TRANSACTION = 10


def stable_uuid(domain: str, value: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"data-platform:{domain}:{value}")


def _pointer_token(value: str) -> str:
    return value.replace("~1", "/").replace("~0", "~")


def _bson_pointer(root: BsonValueV1, pointer: str, *, max_depth: int) -> BsonValueV1 | None:
    if pointer == "":
        return root
    if not pointer.startswith("/"):
        raise ValueError("L2-M04-JSON-POINTER-INVALID")
    tokens = tuple(_pointer_token(item) for item in pointer[1:].split("/"))
    if len(tokens) > max_depth:
        raise ValueError("L2-M04-MAX-FIELD-DEPTH")
    current = root
    for token in tokens:
        if current.type == "DOCUMENT":
            entry = next((item for item in current.entries or () if item.key == token), None)
            if entry is None:
                return None
            current = entry.value
        elif current.type == "ARRAY":
            if not token.isdigit():
                raise ValueError("L2-M04-ARRAY-POINTER-INVALID")
            index = int(token)
            values = current.values or ()
            if index >= len(values):
                return None
            current = values[index]
        else:
            return None
    return current


#: Duplicate-group roles.  The first copy in source order of an exact duplicate
#: is the primary (kept complete); later identical copies are replays; members
#: whose content differs under the same duplicate key are conflicts.
DUPLICATE_PRIMARY = "DUPLICATE_PRIMARY"
DUPLICATE_REPLAY = "DUPLICATE_REPLAY"
DUPLICATE_KEY_CONFLICT = "DUPLICATE_KEY_CONFLICT"


@dataclass(frozen=True, slots=True)
class _DuplicateRole:
    code: str
    related_record_id: str | None
    related_business_id: str | None


def _review_reasons(
    observations: Sequence[ValidationObservationV1], rules: Sequence[Any]
) -> tuple[ReviewReasonV1, ...]:
    """Turn the observations that force review into specific, sorted reasons."""
    canonical_by_source = {rule.source_paths[0]: rule.canonical_path for rule in rules}
    unique: dict[tuple[str, str, str], ReviewReasonV1] = {}
    for item in observations:
        reason = ReviewReasonV1(
            code=item.code.value,
            canonical_path=canonical_by_source.get(item.source_path),
            source_path=item.source_path,
            expected_type=item.expected_type,
        )
        unique[(reason.code, reason.canonical_path or "", reason.source_path or "")] = reason
    return tuple(unique[key] for key in sorted(unique))


def _duplicate_content_fingerprint(output: NormalizedRecordV1) -> str:
    """Checksum of every normalized field except the per-copy source identity."""
    return normalization_checksum(
        "L2-M04-DUPLICATE-CONTENT-V1",
        [
            [
                item.canonical_path,
                item.state.value,
                None if item.value is None else item.value.model_dump(mode="json"),
            ]
            for item in output.fields
            if item.canonical_path != "/source_id"
        ],
    )


def _business_identifier(output: NormalizedRecordV1) -> str | None:
    return next(
        (
            str(item.value.value)
            for item in output.fields
            if item.canonical_path == "/source_id"
            and item.value is not None
            and item.value.value is not None
        ),
        None,
    )


def _classify_duplicate_members(
    groups: Sequence[Any], profiles: dict[str, tuple[int, str, str | None]]
) -> dict[str, _DuplicateRole]:
    """Assign primary / replay / conflict roles to duplicate-group members."""
    severity = {DUPLICATE_PRIMARY: 0, DUPLICATE_REPLAY: 1, DUPLICATE_KEY_CONFLICT: 2}
    roles: dict[str, _DuplicateRole] = {}
    for group in groups:
        members = sorted(
            (member for member in group.member_ids if member in profiles),
            key=lambda member: (profiles[member][0], member),
        )
        if len(members) < 2:
            continue
        primary = members[0]
        _, primary_content, primary_business = profiles[primary]
        identical = all(profiles[member][1] == primary_content for member in members)
        for member in members:
            if not identical:
                role = _DuplicateRole(
                    DUPLICATE_KEY_CONFLICT,
                    None if member == primary else primary,
                    None if member == primary else primary_business,
                )
            elif member == primary:
                role = _DuplicateRole(DUPLICATE_PRIMARY, None, None)
            else:
                role = _DuplicateRole(DUPLICATE_REPLAY, primary, primary_business)
            current = roles.get(member)
            if current is None or severity[role.code] > severity[current.code]:
                roles[member] = role
    return roles


def _collection_name(provider_asset_id: str | None) -> str | None:
    """Return the collection of a ``database.collection`` provider asset id."""
    if not provider_asset_id:
        return None
    return provider_asset_id.split(".", 1)[-1]


def _bson_leaf_paths(
    value: BsonValueV1, *, path: str = "", depth: int = 0, max_depth: int
) -> tuple[tuple[str, BsonValueV1], ...]:
    if depth > max_depth:
        raise ValueError("L2-M04-MAX-FIELD-DEPTH")
    if value.type == "DOCUMENT" and value.entries:
        return tuple(
            pair
            for entry in value.entries
            for pair in _bson_leaf_paths(
                entry.value,
                path=(f"{path}/{entry.key.replace('~', '~0').replace('/', '~1')}"),
                depth=depth + 1,
                max_depth=max_depth,
            )
        )
    if value.type == "ARRAY" and value.values:
        return tuple(
            pair
            for index, item in enumerate(value.values)
            for pair in _bson_leaf_paths(
                item,
                path=f"{path}/{index}",
                depth=depth + 1,
                max_depth=max_depth,
            )
        )
    return ((path or "", value),)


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
    quarantined: bool = False,
) -> ProcessingStepStatusV1:
    return ProcessingStepStatusV1.model_validate(
        {
            "status_id": stable_uuid("failure", f"{command.command_id}:{reason_code}"),
            "command_id": command.command_id,
            "organization_id": command.context.organization_id,
            "run_id": command.context.run_id,
            "step_run_id": command.context.step_run_id,
            "producer_module": producer_module,
            "state": (
                "QUARANTINED"
                if quarantined
                else "RETRYABLE_FAILED"
                if retryable
                else "NON_RETRYABLE_FAILED"
            ),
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


class MongoNormalizationExecutor:
    """Resolve complete upstream roots and apply an immutable assigned normalization policy."""

    def __init__(
        self,
        ingestion: Any,
        normalization: Any,
        uow_factory: Any,
        documents: DocumentArtifactStore,
        policy_catalog: PolicyCatalog,
        heartbeat: Callable[[ProcessingStepCommandV1], None] | None = None,
    ) -> None:
        self.ingestion = ingestion
        self.normalization = normalization
        self.uow_factory = uow_factory
        self.documents = documents
        self.policy_catalog = policy_catalog
        self.heartbeat = heartbeat

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        with self.uow_factory.execution_lock(
            command.context.organization_id, command.semantic_effect_key
        ):
            return self._execute_locked(command)

    def _execute_locked(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        intake = self.normalization.consume_step(command)
        with self.uow_factory() as session_uow:
            session = session_uow.store.get_session(
                command.context.organization_id, intake.session_id
            )
        artifact = command.input_artifacts[0]
        sealed = (
            session is not None
            and session.state.value == "SUCCEEDED"
            and session.checkpoint_id is not None
            and session.output_id is not None
        )
        if (
            sealed
            and session is not None
            and session.checkpoint_id is not None
            and (
                artifact.artifact_kind == "DOCUMENT_EXTRACTION_BATCH"
                or self._batch_pages_complete(command)
            )
        ):
            return success_status(
                command,
                producer_module="L2-M04",
                checkpoint_id=session.checkpoint_id,
                checkpoint_checksum=normalization_checksum(
                    "L2-M04-TERMINAL-CHECKPOINT-V1", {"root": session.output_id}
                ),
                artifact_id=stable_uuid("m04-batch", command.semantic_effect_key),
                artifact_kind="NORMALIZATION_BATCH",
                artifact_checksum=cast(str, session.output_id),
            )
        if artifact.artifact_kind == "DOCUMENT_EXTRACTION_BATCH":
            return self._normalize_document(command, intake.session_id, artifact)
        if artifact.artifact_kind not in {"RAW_ENVELOPE_BATCH", "RAW_ENVELOPE_COLLECTION"}:
            raise ValueError("L2-M04-INPUT-KIND-UNSUPPORTED")
        return self._normalize_envelopes(
            command,
            intake.session_id,
            artifact,
            sealed_root=cast(str, session.output_id) if sealed and session else None,
        )

    def _batch_pages_complete(self, command: ProcessingStepCommandV1) -> bool:
        """A sealed batch is reusable only when every public page was committed."""

        batch_id = stable_uuid("m04-batch", command.semantic_effect_key)
        with self.uow_factory() as uow:
            reference = uow.store.get_batch(command.context.organization_id, batch_id)
            count_pages = getattr(uow.store, "count_batch_pages", None)
            if reference is None:
                return False
            if not callable(count_pages):
                return True
            committed = int(count_pages(command.context.organization_id, batch_id))
        expected = max(1, math.ceil(int(reference.output_count) / M04_PAGE_RECORDS))
        return bool(committed >= expected)

    def _iter_envelope_pages(
        self, command: ProcessingStepCommandV1, artifact: Any
    ) -> tuple[Any, Iterator[tuple[Any, ...]]]:
        """Resolve the upstream root, then stream its ordered raw pages lazily."""

        organization_id = command.context.organization_id
        if artifact.artifact_kind == "RAW_ENVELOPE_COLLECTION":
            reference = self.ingestion.resolve_raw_collection_reference(
                RawEnvelopeCollectionResolveRequestV1(
                    organization_id=organization_id, artifact=artifact
                )
            )

            def collection_pages() -> Iterator[tuple[Any, ...]]:
                cursor: str | None = None
                consumed_pages = 0
                consumed_records = 0
                while True:
                    collection_page = self.ingestion.read_raw_collection_page(
                        RawEnvelopeCollectionPageRequestV1(
                            organization_id=organization_id,
                            root_reference_id=reference.root_reference_id,
                            root_checksum=reference.ordered_page_root_checksum,
                            cursor=cursor,
                        )
                    )
                    for descriptor in collection_page.pages:
                        batch = self.ingestion.read_raw_batch(
                            RawEnvelopeBatchReadRequestV1(
                                organization_id=organization_id,
                                artifact_id=descriptor.artifact.artifact_id,
                                artifact_checksum=descriptor.batch_checksum,
                                manifest_id=descriptor.manifest_id,
                                manifest_version=descriptor.manifest_version,
                                asset_id=descriptor.asset_id,
                            )
                        )
                        if len(batch.envelopes) != descriptor.record_count:
                            raise ValueError("L2-M04-UPSTREAM-COUNT-MISMATCH")
                        consumed_pages += 1
                        consumed_records += len(batch.envelopes)
                        yield tuple(batch.envelopes)
                    cursor = collection_page.next_cursor
                    if cursor is None:
                        break
                if (
                    consumed_pages != reference.page_count
                    or consumed_records != reference.total_record_count
                ):
                    raise ValueError("L2-M04-UPSTREAM-COUNT-MISMATCH")

            return reference, collection_pages()
        reference = self.ingestion.resolve_raw_batch_reference(
            RawEnvelopeBatchResolveRequestV1(organization_id=organization_id, artifact=artifact)
        )

        def single_page() -> Iterator[tuple[Any, ...]]:
            batch = self.ingestion.read_raw_batch(
                RawEnvelopeBatchReadRequestV1(
                    organization_id=organization_id,
                    artifact_id=artifact.artifact_id,
                    artifact_checksum=artifact.checksum_sha256,
                    manifest_id=reference.manifest_id,
                    manifest_version=reference.manifest_version,
                    asset_id=reference.asset_id,
                )
            )
            yield tuple(batch.envelopes)

        return reference, single_page()

    def _normalize_envelopes(
        self,
        command: ProcessingStepCommandV1,
        session_id: UUID,
        artifact: Any,
        *,
        sealed_root: str | None,
    ) -> ProcessingStepStatusV1:
        """Normalize a raw record collection in bounded slices.

        Large NoSQL collections (100k+ records) previously materialized every
        envelope, normalized record and evidence row in memory and then wrote
        all evidence, output versions and pages in a single WAN transaction.
        That exhausted batch-wide limits, worker memory and the operational
        database.  The semantics are unchanged: records are processed in source
        order, duplicate detection still spans the whole collection, units are
        cut with the same size/field rules and pages hold the same 500 outputs.
        Intermediate outputs are spilled to a private temporary file and every
        durable write is an idempotent, bounded transaction.
        """

        organization_id = command.context.organization_id
        reference, envelope_pages = self._iter_envelope_pages(command, artifact)
        # The mapping policy is selected per provider asset (Mongo collection),
        # whose name is carried by the envelopes, so peek at the first page.
        first_page = next(envelope_pages, ())
        envelope_pages = itertools.chain((first_page,), envelope_pages)
        asset_name = next(
            (
                _collection_name(getattr(envelope.provider, "provider_asset_id", None))
                for envelope in first_page
            ),
            None,
        )
        source = SourceBindingV1(
            source_id=reference.source_id,
            config_version_id=reference.config_version_id,
            manifest_id=reference.manifest_id,
            manifest_version=reference.manifest_version,
            reference_id=reference.reference_id,
            asset_id=reference.asset_id,
        )
        binding_data = {
            "organization_id": organization_id,
            "input_kind": artifact.artifact_kind,
            "artifact": artifact,
            "source": source,
            "upstream_batch_checksum": artifact.checksum_sha256,
        }
        binding = NormalizationInputBindingV1.model_validate(
            {**binding_data, "input_binding_digest": "0" * 64}
        )
        binding = binding.model_copy(update={"input_binding_digest": input_binding_digest(binding)})
        assignment = self.policy_catalog.resolve(
            organization_id,
            command.context.policy_id,
            command.context.policy_version,
            str(reference.source_id),
            reference.asset_id,
            artifact.artifact_kind,
            asset_name=asset_name,
        )
        policy_data = {
            "normalization_policy_id": assignment.normalization.policy_id,
            "normalization_policy_version": assignment.normalization.policy_version,
            "normalization_policy_checksum": assignment.normalization.policy_checksum,
            "mapping_policy_id": assignment.mapping.policy_id,
            "mapping_policy_version": assignment.mapping.policy_version,
            "mapping_policy_checksum": assignment.mapping.policy_checksum,
            "canonicalization_version": "L2-M04-CANONICAL-JSON-V1",
        }
        policy = PolicyBindingV1.model_validate({**policy_data, "binding_digest": "0" * 64})
        policy = policy.model_copy(update={"binding_digest": policy_binding_digest(policy)})
        if input_binding_digest(binding) != binding.input_binding_digest:
            raise ValueError("L2-M04-BINDING-MISMATCH")
        if policy_binding_digest(policy) != policy.binding_digest:
            raise ValueError("L2-M04-BINDING-MISMATCH")
        limits = assignment.normalization.limits
        duplicate_rules = tuple(
            sorted(
                (
                    rule
                    for rule in assignment.mapping.rules
                    if rule.duplicate_key_options.participates
                ),
                key=lambda item: item.duplicate_key_options.ordinal,
            )
        )
        shapes: dict[frozenset[tuple[str, str]], dict[str, str]] = {}
        shape_sequence: list[dict[str, str]] = []
        lineage_by_record: dict[str, str] = {}
        duplicate_candidates: list[DuplicateCandidate] = []
        duplicate_key_by_member: dict[str, str] = {}
        # member -> (source position, content fingerprint, business identifier)
        duplicate_profile_by_member: dict[str, tuple[int, str, str | None]] = {}
        record_count = 0

        with tempfile.TemporaryFile() as normalized_spill:
            # Pass 1: normalize source-ordered slices and persist their evidence.
            pending: list[Any] = []

            def flush(slice_envelopes: list[Any]) -> None:
                nonlocal record_count
                if not slice_envelopes:
                    return
                lineage_keys = {
                    envelope.record_id: normalization_checksum(
                        "L2-M04-OUTPUT-LINEAGE-V1",
                        {
                            "input": binding.input_binding_digest,
                            "source": str(reference.source_id),
                            "asset": reference.asset_id,
                            "record": envelope.record_id,
                            "schema": (
                                assignment.mapping.canonical_schema_id,
                                assignment.mapping.canonical_schema_version,
                            ),
                        },
                    )
                    for envelope in slice_envelopes
                }
                if len(lineage_keys) != len(slice_envelopes) or any(
                    record_id in lineage_by_record for record_id in lineage_keys
                ):
                    raise ValueError("L2-M04-UPSTREAM-COUNT-MISMATCH")
                lineage_by_record.update(lineage_keys)
                with self.uow_factory() as version_uow:
                    versions = version_uow.store.resolve_output_versions(
                        organization_id, lineage_keys, policy.binding_digest
                    )
                outputs: list[NormalizedRecordV1] = []
                events: list[Any] = []
                edges: list[Any] = []
                observations: list[Any] = []
                rejected_records: list[RejectedRecordEvidence] = []
                for envelope in slice_envelopes:
                    shape: dict[str, str] = {
                        path: str(value.type)
                        for path, value in _bson_leaf_paths(
                            envelope.raw_document, max_depth=limits.max_field_depth
                        )
                    }
                    shape_sequence.append(shapes.setdefault(frozenset(shape.items()), shape))
                    output, record_events, record_edges, record_observations, rejected = (
                        self._normalize_envelope(
                            command,
                            envelope,
                            reference=reference,
                            artifact=artifact,
                            binding=binding,
                            policy=policy,
                            assignment=assignment,
                            lineage_key=lineage_keys[envelope.record_id],
                            version=versions[envelope.record_id],
                        )
                    )
                    outputs.append(output)
                    events.extend(record_events)
                    edges.extend(record_edges)
                    observations.extend(record_observations)
                    if rejected is not None:
                        rejected_records.append(rejected)
                    if duplicate_rules and not output.rejected:
                        by_path = {field.canonical_path: field for field in output.fields}
                        key_fields = tuple(
                            by_path.get(rule.canonical_path) for rule in duplicate_rules
                        )
                        if all(
                            field is not None and field.value is not None for field in key_fields
                        ):
                            key_checksum = normalization_checksum(
                                "L2-M04-DUPLICATE-KEY-V1",
                                [
                                    field.value.model_dump(mode="json")
                                    for field in key_fields
                                    if field is not None and field.value is not None
                                ],
                            )
                            duplicate_candidates.append(
                                DuplicateCandidate(
                                    organization_id=organization_id,
                                    source_id=str(reference.source_id),
                                    asset_id=reference.asset_id,
                                    member_id=output.source_record_id,
                                    key_checksum=key_checksum,
                                )
                            )
                            duplicate_key_by_member[output.source_record_id] = key_checksum
                            duplicate_profile_by_member[output.source_record_id] = (
                                record_count + len(outputs) - 1,
                                _duplicate_content_fingerprint(output),
                                _business_identifier(output),
                            )
                            if len(duplicate_candidates) > limits.max_duplicate_candidates:
                                raise ValueError("L2-M04-DUPLICATE-CANDIDATE-LIMIT")
                # Limits bound one committed evidence slice, which is the unit
                # of memory and transaction size in the streaming executor.
                if len(events) > limits.max_events_per_batch:
                    raise ValueError("L2-M04-TRANSFORMATION-EVENT-LIMIT")
                if len(observations) > limits.max_observations_per_batch:
                    raise ValueError("L2-M04-VALIDATION-OBSERVATION-LIMIT")
                with self.uow_factory() as uow:
                    uow.store.put_evidence(
                        NormalizationEvidence(
                            organization_id=organization_id,
                            session_id=session_id,
                            run_id=command.context.run_id,
                            source_id=str(reference.source_id),
                            asset_id=reference.asset_id,
                            events=tuple(events),
                            edges=tuple(edges),
                            observations=tuple(observations),
                            rejected_records=tuple(rejected_records),
                        )
                    )
                    uow.commit()
                pickle.dump(outputs, normalized_spill, protocol=pickle.HIGHEST_PROTOCOL)
                record_count += len(outputs)
                if self.heartbeat is not None:
                    self.heartbeat(command)

            for envelope_page in envelope_pages:
                pending.extend(envelope_page)
                while len(pending) >= M04_SLICE_RECORDS:
                    flush(pending[:M04_SLICE_RECORDS])
                    del pending[:M04_SLICE_RECORDS]
            flush(pending)
            pending.clear()
            self.policy_catalog.record_schema_observation(
                organization_id,
                str(command.context.run_id),
                str(reference.source_id),
                reference.asset_id,
                tuple(shape_sequence),
            )
            shape_sequence.clear()
            shapes.clear()

            duplicate_groups = group_candidates(tuple(duplicate_candidates))
            groups_by_member: dict[str, list[str]] = {}
            group_sizes: dict[str, int] = {}
            for group in duplicate_groups:
                group_sizes[group.group_id] = len(group.member_ids)
                for member_id in group.member_ids:
                    if member_id in duplicate_key_by_member:
                        groups_by_member.setdefault(member_id, []).append(group.group_id)
            duplicate_roles = _classify_duplicate_members(
                duplicate_groups, duplicate_profile_by_member
            )
            duplicate_profile_by_member.clear()
            duplicate_candidates.clear()

            # Pass 2: apply collection-wide duplicate evidence, cut units with
            # the original size/field rules and spill the final outputs.
            output_checksums: list[str] = []
            duplicate_observations: list[ValidationObservationV1] = []
            unit_selected: list[NormalizedRecordV1] = []
            unit_field_count = 0
            unit_size = 2
            unit_position = 0

            def emit_unit() -> None:
                nonlocal unit_selected, unit_field_count, unit_size, unit_position
                if not unit_selected:
                    return
                if sealed_root is None:
                    if unit_position and unit_position % 10 == 0 and self.heartbeat is not None:
                        self.heartbeat(command)
                    self.normalization.normalize_next_unit(
                        organization_id=organization_id,
                        session_id=session_id,
                        checkpoint_id=stable_uuid(
                            "m04-unit-checkpoint",
                            f"{command.semantic_effect_key}:{unit_position}",
                        ),
                        policy_binding_digest=policy.binding_digest,
                        input_checksum=artifact.checksum_sha256,
                        position=unit_position,
                        canonical_payload=canonical_bytes(
                            [item.model_dump(mode="json") for item in unit_selected]
                        ),
                        lineage_root=normalization_checksum(
                            "L2-M04-UNIT-LINEAGE-V1",
                            [item.lineage_root for item in unit_selected],
                        ),
                        observation_root=normalization_checksum(
                            "L2-M04-UNIT-OBSERVATIONS-V1",
                            [item.observation_root for item in unit_selected],
                        ),
                    )
                unit_position += 1
                unit_selected = []
                unit_field_count = 0
                unit_size = 2

            with tempfile.TemporaryFile() as final_spill:
                normalized_spill.seek(0)
                while True:
                    try:
                        slice_outputs = cast(
                            list[NormalizedRecordV1],
                            pickle.load(normalized_spill),  # noqa: S301
                        )
                    except EOFError:
                        break
                    final_outputs: list[NormalizedRecordV1] = []
                    for output in slice_outputs:
                        group_ids = tuple(groups_by_member.get(output.source_record_id, ()))
                        if group_ids:
                            role = duplicate_roles.get(
                                output.source_record_id,
                                _DuplicateRole(DUPLICATE_KEY_CONFLICT, None, None),
                            )
                            is_primary = role.code == DUPLICATE_PRIMARY
                            material = {
                                "record": output.source_record_id,
                                "groups": group_ids,
                                "key": duplicate_key_by_member[output.source_record_id],
                                "role": role.code,
                            }
                            # The first copy (in source order) of an exact
                            # duplicate stays complete; the evidence is kept
                            # as an informational observation for audit.
                            observation = ValidationObservationV1(
                                observation_id=normalization_checksum(
                                    "L2-M04-DUPLICATE-OBSERVATION-ID-V1", material
                                ),
                                code=ObservationCode.DUPLICATE_CANDIDATE,
                                severity=(
                                    ObservationSeverity.INFO
                                    if is_primary
                                    else ObservationSeverity.WARNING
                                ),
                                review_required=not is_primary,
                                source_path="/",
                                observed_type=role.code,
                                affected_count=sum(group_sizes[group_id] for group_id in group_ids),
                                evidence_checksum=duplicate_key_by_member[output.source_record_id],
                                observation_checksum=normalization_checksum(
                                    "L2-M04-DUPLICATE-OBSERVATION-V1", material
                                ),
                            )
                            duplicate_observations.append(observation)
                            new_observation_root = normalization_checksum(
                                "L2-M04-OBSERVATIONS-V1",
                                [output.observation_root, observation.observation_checksum],
                            )
                            reasons = output.review_reasons + (
                                ()
                                if is_primary
                                else (
                                    ReviewReasonV1(
                                        code=role.code,
                                        canonical_path="/",
                                        related_source_record_id=role.related_record_id,
                                        related_source_id=role.related_business_id,
                                    ),
                                )
                            )
                            checksum_material: dict[str, Any] = {
                                "output_id": output.output_id,
                                "output_version": output.output_version,
                                "predecessor_output_id": (output.predecessor_output_id),
                                "input": binding.input_binding_digest,
                                "policy": policy.binding_digest,
                                "fields": [item.field_checksum for item in output.fields],
                                "observations": new_observation_root,
                                "duplicate_groups": group_ids,
                            }
                            if reasons:
                                checksum_material["review_reasons"] = [
                                    item.model_dump(mode="json") for item in reasons
                                ]
                            output = output.model_copy(
                                update={
                                    "duplicate_group_ids": group_ids,
                                    "observation_root": new_observation_root,
                                    "completeness": (
                                        Completeness.REVIEW_REQUIRED
                                        if reasons
                                        else Completeness.COMPLETE
                                    ),
                                    "review_reasons": reasons,
                                    "output_checksum": normalization_checksum(
                                        "L2-M04-OUTPUT-V1", checksum_material
                                    ),
                                }
                            )
                        output_size = len(canonical_bytes(output.model_dump(mode="json"))) + 1
                        output_fields = len(output.fields)
                        if (
                            output_size > limits.max_canonical_bytes_per_unit
                            or output_fields > limits.max_fields_per_unit
                        ):
                            raise ValueError("L2-M04-NORMALIZATION-UNIT-LIMIT")
                        if unit_selected and (
                            unit_field_count + output_fields > limits.max_fields_per_unit
                            or unit_size + output_size > limits.max_canonical_bytes_per_unit
                        ):
                            emit_unit()
                        unit_selected.append(output)
                        unit_field_count += output_fields
                        unit_size += output_size
                        output_checksums.append(output.output_checksum)
                        final_outputs.append(output)
                    pickle.dump(final_outputs, final_spill, protocol=pickle.HIGHEST_PROTOCOL)
                emit_unit()
                normalized_spill.close()
                if len(output_checksums) != record_count:
                    raise ValueError("L2-M04-UPSTREAM-COUNT-MISMATCH")
                for start in range(0, max(len(duplicate_observations), 1), M04_SLICE_RECORDS):
                    chunk = duplicate_observations[start : start + M04_SLICE_RECORDS]
                    if len(chunk) > limits.max_observations_per_batch:
                        raise ValueError("L2-M04-VALIDATION-OBSERVATION-LIMIT")
                    with self.uow_factory() as uow:
                        uow.store.put_evidence(
                            NormalizationEvidence(
                                organization_id=organization_id,
                                session_id=session_id,
                                run_id=command.context.run_id,
                                source_id=str(reference.source_id),
                                asset_id=reference.asset_id,
                                observations=tuple(chunk),
                                duplicate_groups=(
                                    tuple(
                                        DuplicateEvidence(group.group_id, group.member_ids)
                                        for group in duplicate_groups
                                    )
                                    if start == 0
                                    else ()
                                ),
                            )
                        )
                        uow.commit()
                duplicate_observations.clear()

                checkpoint_id = stable_uuid("m04-checkpoint", command.semantic_effect_key)
                batch_id = stable_uuid("m04-batch", command.semantic_effect_key)
                root_material = {"outputs": output_checksums, "policy": policy.binding_digest}
                if sealed_root is not None:
                    # Resume after a seal whose public pages were not committed.
                    if normalization_checksum("L2-M04-BATCH-ROOT-V1", root_material) != sealed_root:
                        raise ValueError("L2-M04-SEALED-ROOT-MISMATCH")
                    root_checksum = sealed_root
                else:
                    seal = self.normalization.seal_batch(
                        organization_id=organization_id,
                        session_id=session_id,
                        batch_id=batch_id,
                        checkpoint_id=checkpoint_id,
                        output_kind=OutputKind.NORMALIZED_RECORD,
                        output_count=record_count,
                        input_checksum=artifact.checksum_sha256,
                        policy_binding_digest=policy.binding_digest,
                        root_material=root_material,
                        status_payload=b"M04_TERMINAL",
                    )
                    root_checksum = seal.root_checksum

                # Pass 3: expose pages and output versions in bounded transactions.
                final_spill.seek(0)
                page_buffer: list[NormalizedRecordV1] = []
                page_start = 0
                pages_in_transaction: list[
                    tuple[NormalizationBatchPageV1, str | None, tuple[NormalizedRecordV1, ...]]
                ] = []

                def write_pages() -> None:
                    if not pages_in_transaction:
                        return
                    with self.uow_factory() as uow:
                        for page, cursor, page_outputs in pages_in_transaction:
                            uow.store.put_output_versions(
                                tuple(
                                    OutputVersionReceipt(
                                        organization_id=organization_id,
                                        lineage_key=lineage_by_record[item.source_record_id],
                                        output_id=item.output_id,
                                        output_version=item.output_version,
                                        policy_binding_digest=policy.binding_digest,
                                        output_checksum=item.output_checksum,
                                        predecessor_output_id=item.predecessor_output_id,
                                    )
                                    for item in page_outputs
                                )
                            )
                            uow.store.put_page(page, cursor=cursor)
                        uow.commit()
                    pages_in_transaction.clear()
                    if self.heartbeat is not None:
                        self.heartbeat(command)

                def add_page(page_outputs: tuple[NormalizedRecordV1, ...]) -> None:
                    nonlocal page_start
                    end = page_start + M04_PAGE_RECORDS
                    next_cursor = str(end) if end < record_count else None
                    page = NormalizationBatchPageV1(
                        organization_id=organization_id,
                        batch_id=batch_id,
                        root_checksum=root_checksum,
                        outputs=page_outputs,
                        next_cursor=next_cursor,
                        page_checksum=normalization_checksum(
                            "L2-M04-PAGE-V1",
                            {
                                "batch_id": str(batch_id),
                                "root": root_checksum,
                                "cursor": page_start,
                                "outputs": [item.output_checksum for item in page_outputs],
                            },
                        ),
                    )
                    pages_in_transaction.append(
                        (page, None if page_start == 0 else str(page_start), page_outputs)
                    )
                    page_start = end
                    if len(pages_in_transaction) >= M04_PAGES_PER_TRANSACTION:
                        write_pages()

                while True:
                    try:
                        page_buffer.extend(
                            cast(list[NormalizedRecordV1], pickle.load(final_spill))  # noqa: S301
                        )
                    except EOFError:
                        break
                    while len(page_buffer) >= M04_PAGE_RECORDS:
                        add_page(tuple(page_buffer[:M04_PAGE_RECORDS]))
                        del page_buffer[:M04_PAGE_RECORDS]
                if page_buffer or record_count == 0:
                    add_page(tuple(page_buffer))
                write_pages()
        return success_status(
            command,
            producer_module="L2-M04",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=normalization_checksum(
                "L2-M04-TERMINAL-CHECKPOINT-V1", {"root": root_checksum}
            ),
            artifact_id=batch_id,
            artifact_kind="NORMALIZATION_BATCH",
            artifact_checksum=root_checksum,
        )

    def _normalize_envelope(
        self,
        command: ProcessingStepCommandV1,
        envelope: Any,
        *,
        reference: Any,
        artifact: Any,
        binding: NormalizationInputBindingV1,
        policy: PolicyBindingV1,
        assignment: Any,
        lineage_key: str,
        version: tuple[int, str | None],
    ) -> tuple[
        NormalizedRecordV1,
        tuple[Any, ...],
        tuple[Any, ...],
        tuple[ValidationObservationV1, ...],
        RejectedRecordEvidence | None,
    ]:
        max_depth = assignment.normalization.limits.max_field_depth
        entries = dict(_bson_leaf_paths(envelope.raw_document, max_depth=max_depth))
        results = []
        for rule in assignment.mapping.rules:
            raw = next(
                (
                    resolved
                    for path in rule.source_paths
                    for resolved in (
                        _bson_pointer(envelope.raw_document, path, max_depth=max_depth),
                    )
                    if resolved is not None
                ),
                None,
            )
            results.append(
                normalize_field(
                    organization_id=command.context.organization_id,
                    scope=f"{reference.source_id}:{reference.asset_id}",
                    source_identity=envelope.record_id,
                    source_path=rule.source_paths[0],
                    raw=raw,
                    rule=rule,
                    policy=assignment.normalization,
                    policy_binding_checksum=policy.binding_digest,
                    evidence=RawEvidenceReferenceV1(
                        upstream_artifact=artifact,
                        source_identity=envelope.record_id,
                        source_path=rule.source_paths[0],
                        raw_value_checksum=(
                            None
                            if raw is None
                            else normalization_checksum(
                                "L2-M04-RAW-V1", raw.model_dump(mode="json")
                            )
                        ),
                    ),
                )
            )
        fields = tuple(result.field for result in results)
        if not fields:
            raise ValueError("L2-M04-UNREPRESENTABLE-RECORD")
        events = tuple(event for result in results for event in result.events)
        edges = tuple(edge for result in results for edge in result.edges)
        mapped_paths = {path for rule in assignment.mapping.rules for path in rule.source_paths}
        unknown_observations: list[ValidationObservationV1] = []
        for source_path, raw_value in sorted(entries.items()):
            if any(
                source_path == mapped_path or source_path.startswith(f"{mapped_path}/")
                for mapped_path in mapped_paths
            ):
                continue
            if assignment.mapping.unknown_field_action.value == "IGNORE":
                continue
            evidence_checksum = normalization_checksum(
                "L2-M04-RAW-V1", raw_value.model_dump(mode="json")
            )
            unknown_material = {
                "scope": f"{reference.source_id}:{reference.asset_id}",
                "record": envelope.record_id,
                "path": source_path,
                "type": raw_value.type,
                "evidence": evidence_checksum,
                "policy": policy.binding_digest,
            }
            unknown_observations.append(
                ValidationObservationV1(
                    observation_id=normalization_checksum(
                        "L2-M04-UNKNOWN-OBSERVATION-ID-V1", unknown_material
                    ),
                    code=ObservationCode.UNMAPPED_FIELD,
                    severity=(
                        ObservationSeverity.ERROR
                        if assignment.mapping.unknown_field_action.value == "REJECT"
                        else ObservationSeverity.WARNING
                    ),
                    review_required=True,
                    source_path=source_path,
                    observed_type=raw_value.type,
                    evidence_checksum=evidence_checksum,
                    observation_checksum=normalization_checksum(
                        "L2-M04-UNKNOWN-OBSERVATION-V1", unknown_material
                    ),
                )
            )
        observations = tuple(item for result in results for item in result.observations) + tuple(
            unknown_observations
        )
        hard_error_codes = tuple(
            sorted(
                {
                    item.code.value
                    for item in observations
                    if item.severity == ObservationSeverity.ERROR
                }
                | {"INVALID_FIELD" for field in fields if field.state.value == "INVALID"}
            )
        )
        if hard_error_codes and assignment.normalization.invalid_value_action.value == "FAIL_BATCH":
            raise ValueError("L2-M04-POLICY-INVALID-VALUE-FAIL-BATCH")
        rejection_codes = tuple(
            sorted(
                set(hard_error_codes)
                | (
                    {"UNMAPPED_FIELD"}
                    if unknown_observations
                    and assignment.mapping.unknown_field_action.value == "REJECT"
                    else set()
                )
            )
        )
        rejected = bool(rejection_codes) and (
            assignment.normalization.invalid_value_action.value == "REJECT_RECORD"
            or assignment.mapping.unknown_field_action.value == "REJECT"
        )
        rejected_evidence = (
            RejectedRecordEvidence(
                record_id=envelope.record_id,
                reason_codes=rejection_codes,
                evidence_checksum=envelope.record_checksum,
            )
            if rejected
            else None
        )
        lineage_root = build_lineage(events, edges).lineage_root
        observation_root = normalization_checksum(
            "L2-M04-OBSERVATIONS-V1",
            [item.observation_checksum for item in observations],
        )
        output_id = normalization_checksum(
            "L2-M04-OUTPUT-ID-V2",
            {
                "lineage": lineage_key,
                "policy": policy.binding_digest,
                "canonicalization": policy.canonicalization_version,
            },
        )
        output_version, predecessor_output_id = version
        reasons = _review_reasons(observations, assignment.mapping.rules)
        material: dict[str, Any] = {
            "output_id": output_id,
            "output_version": output_version,
            "predecessor_output_id": predecessor_output_id,
            "input": binding.input_binding_digest,
            "policy": policy.binding_digest,
            "fields": [item.field_checksum for item in fields],
        }
        if reasons:
            material["review_reasons"] = [item.model_dump(mode="json") for item in reasons]
        output = NormalizedRecordV1(
            organization_id=command.context.organization_id,
            run_id=command.context.run_id,
            step_run_id=command.context.step_run_id,
            output_id=output_id,
            output_version=output_version,
            input_binding=binding,
            policy_binding=policy,
            completeness=(Completeness.REVIEW_REQUIRED if observations else Completeness.COMPLETE),
            review_reasons=reasons,
            fields=fields,
            lineage_root=lineage_root,
            observation_root=observation_root,
            predecessor_output_id=predecessor_output_id,
            created_at=envelope.ingested_at,
            output_checksum=normalization_checksum("L2-M04-OUTPUT-V1", material),
            source_record_id=envelope.record_id,
            rejected=rejected,
            rejection_codes=rejection_codes if rejected else (),
        )
        return output, events, edges, observations, rejected_evidence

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
        binding = binding.model_copy(update={"input_binding_digest": input_binding_digest(binding)})
        assignment = self.policy_catalog.resolve(
            command.context.organization_id,
            command.context.policy_id,
            command.context.policy_version,
            str(reference.source_id),
            reference.asset_id,
            InputKind.DOCUMENT_EXTRACTION_BATCH.value,
        )
        self.policy_catalog.record_schema_observation(
            command.context.organization_id,
            str(command.context.run_id),
            str(reference.source_id),
            reference.asset_id,
            tuple({"/text": "STRING", "/kind": element.kind} for element in elements),
        )
        policy = PolicyBindingV1(
            normalization_policy_id=assignment.normalization.policy_id,
            normalization_policy_version=assignment.normalization.policy_version,
            normalization_policy_checksum=assignment.normalization.policy_checksum,
            mapping_policy_id=assignment.mapping.policy_id,
            mapping_policy_version=assignment.mapping.policy_version,
            mapping_policy_checksum=assignment.mapping.policy_checksum,
            binding_digest="0" * 64,
        )
        policy = policy.model_copy(update={"binding_digest": policy_binding_digest(policy)})
        normalized_elements: list[NormalizedDocumentElementV1] = []
        aggregate_fields: list[NormalizedFieldV1] = []
        aggregate_events: list[Any] = []
        aggregate_edges: list[Any] = []
        aggregate_observations: list[Any] = []
        document_rule = next(
            (rule for rule in assignment.mapping.rules if rule.rule_id == "document-text"),
            None,
        )
        if document_rule is None:
            raise ValueError("L2-M04-DOCUMENT-MAPPING-NOT-FOUND")
        for element in elements:
            result = normalize_field(
                organization_id=command.context.organization_id,
                scope=f"{reference.source_id}:{reference.asset_id}",
                source_identity=element.element_id,
                source_path="/text",
                raw=BsonValueV1(type="STRING", value=element.text or ""),
                rule=document_rule,
                policy=assignment.normalization,
                policy_binding_checksum=policy.binding_digest,
                evidence=RawEvidenceReferenceV1(
                    upstream_artifact=artifact,
                    source_identity=element.element_id,
                    source_path="/text",
                    raw_value_checksum=element.element_checksum,
                    document_element_id=stable_uuid("m04-element", element.element_id),
                    citation_locator_id=stable_uuid("m04-citation", element.citation.locator_id),
                ),
            )
            field = result.field
            aggregate_fields.append(field)
            aggregate_events.extend(result.events)
            aggregate_edges.extend(result.edges)
            aggregate_observations.extend(result.observations)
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
                    source_document_element_id=element.element_id,
                    element_kind=kind,
                    reading_order=element.reading_order,
                    citation_locator_id=stable_uuid("m04-citation", element.citation.locator_id),
                    source_citation_locator_id=element.citation.locator_id,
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
                    table_row=(
                        row - 1 if kind == DocumentElementKind.CELL and row is not None else None
                    ),
                    table_column=(
                        column - 1
                        if kind == DocumentElementKind.CELL and column is not None
                        else None
                    ),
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
        lineage_root = build_lineage(tuple(aggregate_events), tuple(aggregate_edges)).lineage_root
        observation_root = normalization_checksum(
            "L2-M04-OBSERVATIONS-V1",
            [item.observation_checksum for item in aggregate_observations],
        )
        output_lineage_key = normalization_checksum(
            "L2-M04-OUTPUT-LINEAGE-V1",
            {
                "input": binding.input_binding_digest,
                "source": str(reference.source_id),
                "asset": reference.asset_id,
                "document": document.document_version_id,
                "schema": (
                    assignment.mapping.canonical_schema_id,
                    assignment.mapping.canonical_schema_version,
                ),
            },
        )
        output_id = normalization_checksum(
            "L2-M04-OUTPUT-ID-V2",
            {
                "lineage": output_lineage_key,
                "policy": policy.binding_digest,
                "canonicalization": policy.canonicalization_version,
            },
        )
        with self.uow_factory() as version_uow:
            output_version, predecessor_output_id = version_uow.store.resolve_output_version(
                command.context.organization_id, output_lineage_key, policy.binding_digest
            )
        document_reasons = _review_reasons(aggregate_observations, (document_rule,))
        output = NormalizedArtifactV1(
            organization_id=command.context.organization_id,
            run_id=command.context.run_id,
            step_run_id=command.context.step_run_id,
            output_id=output_id,
            output_version=output_version,
            input_binding=binding,
            policy_binding=policy,
            completeness=(
                Completeness.REVIEW_REQUIRED if aggregate_observations else Completeness.COMPLETE
            ),
            fields=tuple(aggregate_fields),
            lineage_root=lineage_root,
            observation_root=observation_root,
            predecessor_output_id=predecessor_output_id,
            created_at=datetime.now(UTC),
            output_checksum=normalization_checksum(
                "L2-M04-OUTPUT-V1",
                {
                    "output": output_id,
                    "output_version": output_version,
                    "predecessor_output_id": predecessor_output_id,
                    "elements": [item.element_checksum for item in normalized_elements],
                    **(
                        {
                            "review_reasons": [
                                item.model_dump(mode="json") for item in document_reasons
                            ]
                        }
                        if document_reasons
                        else {}
                    ),
                },
            ),
            review_reasons=document_reasons,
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
            uow.store.put_evidence(
                NormalizationEvidence(
                    organization_id=command.context.organization_id,
                    session_id=session_id,
                    run_id=command.context.run_id,
                    source_id=str(reference.source_id),
                    asset_id=reference.asset_id,
                    events=tuple(aggregate_events),
                    edges=tuple(aggregate_edges),
                    observations=tuple(aggregate_observations),
                )
            )
            uow.store.put_output_version(
                OutputVersionReceipt(
                    organization_id=command.context.organization_id,
                    lineage_key=output_lineage_key,
                    output_id=output.output_id,
                    output_version=output.output_version,
                    policy_binding_digest=policy.binding_digest,
                    output_checksum=output.output_checksum,
                    predecessor_output_id=output.predecessor_output_id,
                )
            )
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
    """Run the registered, persistent and evidence-bound M05 resolution engine."""

    def __init__(
        self,
        normalization: Any,
        runtime_or_uow: Any,
        heartbeat: Callable[[ProcessingStepCommandV1], None] | None = None,
    ) -> None:
        self.normalization = normalization
        # Large collections take longer than one execution lease; renew it per
        # page like M02/M04 so a healthy step is never recovered as lost.
        self.heartbeat = heartbeat
        if hasattr(runtime_or_uow, "engine") and hasattr(runtime_or_uow, "uow_factory"):
            self.runtime = runtime_or_uow
            self.uow_factory = runtime_or_uow.uow_factory
            self.engine = runtime_or_uow.engine
            self._development_catalog = None
        else:
            self.runtime = None
            self.uow_factory = runtime_or_uow
            catalog = InMemoryResolutionPolicyCatalog()
            self._development_catalog = catalog
            self.engine = ResolutionRuntimeEngine(
                policy_catalog=catalog,
                block_index=LocalBlockingIndex(),
                content_store=LocalResolutionContentStore(),
                uow_factory=runtime_or_uow,
            )
        self.consume = ConsumeResolutionStep(self.uow_factory)
        self.seal = SealBatch()

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        artifact = command.input_artifacts[0]
        if self._development_catalog is not None:
            seed_development_resolution_catalog(
                self._development_catalog, command.context.organization_id
            )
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
        decisions: list[Any] = []
        snapshots: list[Any] = []
        relations: list[Any] = []
        transitions: list[Any] = []
        evaluations: dict[str, Any] = {}
        policy_checksums: set[str] = set()
        normalized_output_count = 0
        member_count = 0
        out_of_scope: dict[str, int] = {}
        purged_blocks: dict[str, int] = {}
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
            page_outputs = tuple(
                output
                for output in page.outputs
                if isinstance(output, (NormalizedRecordV1, NormalizedArtifactV1))
            )
            normalized_output_count += len(page_outputs)
            if page_outputs:
                page_result = self.engine.execute(page_outputs, reference.root_checksum)
                # The engine durably stores member/candidate/feature evidence.
                # Holding those potentially combinatorial collections for all
                # pages caused large Mongo batches to exhaust the solo worker.
                decisions.extend(page_result.decisions)
                snapshots.extend(page_result.snapshots)
                relations.extend(page_result.relations)
                transitions.extend(page_result.transitions)
                evaluations.update(
                    {item.evaluation_checksum: item for item in page_result.evaluations}
                )
                policy_checksums.update(page_result.policy_checksums)
                member_count += len(page_result.members)
                for reason, count in page_result.out_of_scope.items():
                    out_of_scope[reason] = out_of_scope.get(reason, 0) + count
                for code, count in page_result.purged_blocks.items():
                    purged_blocks[code] = purged_blocks.get(code, 0) + count
            if self.heartbeat is not None:
                self.heartbeat(command)
            cursor = page.next_cursor
            if cursor is None:
                break
        if normalized_output_count != reference.output_count:
            raise ValueError("L2-M05-UPSTREAM-COUNT-MISMATCH")
        runtime_result = ResolutionRuntimeResult(
            members=(),
            candidates=(),
            feature_vectors=(),
            decisions=tuple(decisions),
            review_requirements=(),
            snapshots=tuple(snapshots),
            relations=tuple(relations),
            transitions=tuple(transitions),
            evaluations=tuple(evaluations.values()),
            policy_checksums=tuple(sorted(policy_checksums)),
        )
        batch_id = stable_uuid("m05-batch", command.semantic_effect_key)
        checkpoint_id = stable_uuid("m05-checkpoint", command.semantic_effect_key)
        batch = self.seal(
            command.context.organization_id,
            batch_id,
            checkpoint_id,
            tuple(item.decision_checksum for item in runtime_result.decisions),
            tuple(item.snapshot_checksum for item in runtime_result.snapshots),
            tuple(item.relation_checksum for item in runtime_result.relations),
            tuple(item.transition_checksum for item in runtime_result.transitions),
            tuple(item.evaluation_checksum for item in runtime_result.evaluations),
        )
        with self.uow_factory() as uow:
            store = uow.store
            put_batch = getattr(store, "put_batch", None)
            put_page = getattr(store, "put_page", None)
            if not callable(put_batch) or not callable(put_page):
                raise ValueError("L2-M05-PERSISTENCE-NOT-AVAILABLE")
            put_batch(batch)
            page_size = 500
            total = max(
                len(runtime_result.decisions),
                len(runtime_result.snapshots),
                len(runtime_result.relations),
                len(runtime_result.transitions),
                len(runtime_result.evaluations),
                1,
            )
            for start in range(0, total, page_size):
                page_decisions = runtime_result.decisions[start : start + page_size]
                page_snapshots = runtime_result.snapshots[start : start + page_size]
                page_relations = runtime_result.relations[start : start + page_size]
                page_transitions = runtime_result.transitions[start : start + page_size]
                page_evaluations = runtime_result.evaluations[start : start + page_size]
                next_cursor = str(start + page_size) if start + page_size < total else None
                page_material = {
                    "batch": str(batch_id),
                    "root": batch.root_checksum,
                    "cursor": start,
                    "decisions": [item.decision_checksum for item in page_decisions],
                    "snapshots": [item.snapshot_checksum for item in page_snapshots],
                    "relations": [item.relation_checksum for item in page_relations],
                    "transitions": [item.transition_checksum for item in page_transitions],
                    "evaluations": [item.evaluation_checksum for item in page_evaluations],
                }
                output_page = EntityResolutionBatchPageV1(
                    organization_id=command.context.organization_id,
                    batch_id=batch_id,
                    root_checksum=batch.root_checksum,
                    decisions=page_decisions,
                    snapshots=page_snapshots,
                    relations=page_relations,
                    transitions=page_transitions,
                    evaluations=page_evaluations,
                    next_cursor=next_cursor,
                    page_checksum=resolution_digest("batch-page", page_material),
                )
                put_page(output_page, cursor=None if start == 0 else str(start))
            store.append(
                "effects",
                command.context.organization_id,
                f"{command.semantic_effect_key}:terminal",
                {
                    "state": "SEALED",
                    "batch_id": str(batch_id),
                    "root": batch.root_checksum,
                    "intake": result.reference_id,
                    "policy_checksums": runtime_result.policy_checksums,
                    # Safe counters for operators: why a step produced no
                    # entities (outside the entity model) and what was purged.
                    "normalized_outputs": normalized_output_count,
                    "members": member_count,
                    "out_of_scope": out_of_scope,
                    "purged_blocks": purged_blocks,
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


class SemanticEnrichmentExecutor:
    """Consume only the role-bound M01 V2 command through the M06 facade."""

    def __init__(self, consume: Any) -> None:
        self._consume = consume

    def __call__(self, payload: dict[str, object]) -> object:
        from data_platform.layer2.semantic_enrichment.public.v1 import SemanticStepCommandV1

        command = SemanticStepCommandV1.model_validate(payload)
        return self._consume(command)


class SemanticEnrichmentStepExecutor:
    """Translate an M01 step command into an exact, role-bound M06 RULE_ONLY step.

    The M01 command carries the predecessor artifacts (the asset's M04
    normalization batch and M05 entity-resolution batch).  M06 additionally
    pins the currently approved context, policy and schema bindings, so the
    step input root covers exactly the rules that produced its output.
    """

    _REGISTRY_ROLES = (
        ("context", "CONTEXT_SET"),
        ("policy", "POLICY_BUNDLE"),
        ("schema", "SCHEMA_ASSIGNMENT"),
    )

    def __init__(
        self,
        runtime: Any,
        registry: Any,
        *,
        ensure_registry: Callable[[str], None] | None = None,
        heartbeat: Callable[[ProcessingStepCommandV1], None] | None = None,
        mode: str = "RULE_ONLY",
        model_profile: Callable[[str], tuple[str, Any]] | None = None,
    ) -> None:
        if getattr(runtime, "execute", None) is None:
            raise ValueError("L2-M06-EXECUTION-NOT-COMPOSED")
        if mode != "RULE_ONLY" and model_profile is None:
            raise ValueError("L2-M06-MODEL-PROFILE-REQUIRED")
        self.runtime = runtime
        self.registry = registry
        self.ensure_registry = ensure_registry
        self.heartbeat = heartbeat
        self.mode = mode
        #: organization -> (profile checksum, ModelProfile) pinned for the step.
        self.model_profile = model_profile

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        from data_platform.layer2.processing_workflow.public.v2.references import (
            ExactRefV1,
            InputRole,
            ModuleInputBundleV1,
            RoleBoundRefV1,
        )
        from data_platform.layer2.semantic_enrichment.public.v1 import (
            SemanticExecutionMode,
            SemanticStepCommandV1,
        )

        organization_id = command.context.organization_id
        if self.ensure_registry is not None:
            self.ensure_registry(organization_id)
        by_kind = {item.artifact_kind: item for item in command.input_artifacts}
        normalization = by_kind.get("NORMALIZATION_BATCH")
        if normalization is None:
            raise ValueError("L2-M06-NORMALIZATION-INPUT-MISSING")
        entity_batch = by_kind.get("ENTITY_RESOLUTION_BATCH")
        inputs = [
            RoleBoundRefV1(
                role=InputRole.NORMALIZATION_BATCH,
                reference=ExactRefV1(
                    owner="L2-M04",
                    kind="NORMALIZATION_BATCH",
                    organization_id=organization_id,
                    object_id=str(normalization.artifact_id),
                    version=normalization.artifact_version,
                    schema_name="data-platform.l2.m04.normalization-batch",
                    schema_version="1.0",
                    checksum=normalization.checksum_sha256,
                ),
            )
        ]
        if entity_batch is not None:
            inputs.append(
                RoleBoundRefV1(
                    role=InputRole.ENTITY_RESOLUTION_BATCH,
                    reference=ExactRefV1(
                        owner="L2-M05",
                        kind="ENTITY_RESOLUTION_BATCH",
                        organization_id=organization_id,
                        object_id=str(entity_batch.artifact_id),
                        version=entity_batch.artifact_version,
                        schema_name="data-platform.l2.m05.entity-resolution-batch",
                        schema_version="1.0",
                        checksum=entity_batch.checksum_sha256,
                    ),
                )
            )
        roots: dict[str, str] = {}
        for kind, role in self._REGISTRY_ROLES:
            binding = self.registry.current(kind, organization_id)
            if binding is None or binding.state != "APPROVED":
                raise ValueError("L2-M06-CONFIGURATION-NOT-APPROVED")
            roots[kind] = binding.checksum
            inputs.append(
                RoleBoundRefV1(
                    role=InputRole(role),
                    reference=ExactRefV1(
                        owner="L2-M06",
                        kind=role,
                        organization_id=organization_id,
                        object_id=binding.object_id[:128],
                        version=binding.version,
                        schema_name=f"data-platform.l2.m06.{kind}",
                        schema_version="1.0",
                        checksum=binding.checksum,
                    ),
                )
            )
        if self.mode != "RULE_ONLY" and self.model_profile is not None:
            profile_checksum, profile = self.model_profile(organization_id)
            self.registry.register_profile(profile_checksum, profile)
            inputs.append(
                RoleBoundRefV1(
                    role=InputRole.MODEL_PROFILE,
                    reference=ExactRefV1(
                        owner="L2-M06",
                        kind="MODEL_PROFILE",
                        organization_id=organization_id,
                        object_id=str(profile.profile_id)[:128],
                        version=1,
                        schema_name="data-platform.l2.m06.model-profile",
                        schema_version="1.0",
                        checksum=profile_checksum,
                    ),
                )
            )
        input_root = hashlib.sha256(
            json.dumps(
                [item.model_dump(mode="json") for item in inputs],
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        bundle = ModuleInputBundleV1(
            organization_id=organization_id,
            run_id=command.context.run_id,
            step_id=command.context.step_run_id,
            generation=0,
            snapshot_id=command.context.snapshot_id,
            inputs=tuple(inputs),
            context_root=roots["context"],
            policy_root=roots["policy"],
            input_root=input_root,
        )
        semantic_command = SemanticStepCommandV1(
            command_id=command.command_id,
            input_bundle=bundle,
            mode=SemanticExecutionMode(self.mode),
            fencing_token=command.fencing_token,
            idempotency_key=command.idempotency_key,
            effect_key=command.semantic_effect_key,
            deadline_at=command.context.deadline_at,
        )
        heartbeat = self.heartbeat
        result = self.runtime.execute(
            semantic_command,
            heartbeat=(None if heartbeat is None else (lambda: heartbeat(command))),
        )
        batch = result.batch
        checkpoint_id = stable_uuid("m06-checkpoint", command.semantic_effect_key)
        return success_status(
            command,
            producer_module="L2-M06",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=hashlib.sha256(
                f"m06-terminal:{checkpoint_id}:{batch.collection_root}".encode()
            ).hexdigest(),
            artifact_id=UUID(str(batch.batch_id)),
            artifact_kind="SEMANTIC_BATCH",
            artifact_checksum=batch.collection_root,
        )


class ChunkingEmbeddingExecutor:
    """Consume only an exact M07 V1 step request through the M07 facade."""

    def __init__(self, plan: Any) -> None:
        self._plan = plan

    def __call__(self, payload: dict[str, object]) -> object:
        from data_platform.layer2.chunking_embedding.public.v1 import M07StepRequestV1

        command = M07StepRequestV1.model_validate(payload)
        return self._plan(command)


class ChunkingEmbeddingStepExecutor:
    """Translate an M01 step command into an exact, role-bound M07 chunk step.

    The M01 command carries the predecessor artifacts (the asset's M04
    normalization batch and, for SEMANTIC_TEXT, its accepted-view M06 batch).
    M07 additionally pins the currently approved chunk policy and lexical
    analyzer profile, so the step input root covers exactly what produced the
    chunk set.
    """

    def __init__(
        self,
        runtime: Any,
        *,
        heartbeat: Callable[[ProcessingStepCommandV1], None] | None = None,
        heartbeat_interval_seconds: float = 60.0,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if getattr(runtime, "execute", None) is None or not callable(
            getattr(runtime, "pinned_inputs", None)
        ):
            raise ValueError("L2-M07-EXECUTION-NOT-COMPOSED")
        self.runtime = runtime
        self.heartbeat = heartbeat
        self.heartbeat_interval_seconds = heartbeat_interval_seconds
        self._monotonic = monotonic

    def _throttled_heartbeat(self, command: ProcessingStepCommandV1) -> Callable[[], None] | None:
        """Renew the M01 lease only when a step actually runs long.

        Every heartbeat is a durable M01 status write; most M07 steps finish in
        seconds, far inside the lease, so per-phase heartbeats only cost
        round trips.  A heartbeat is sent at most once per interval.
        """
        heartbeat = self.heartbeat
        if heartbeat is None:
            return None
        last = [self._monotonic()]

        def beat() -> None:
            now = self._monotonic()
            if now - last[0] >= self.heartbeat_interval_seconds:
                heartbeat(command)
                last[0] = now

        return beat

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        from data_platform.layer2.chunking_embedding.public.v1.common import InputMode
        from data_platform.layer2.chunking_embedding.public.v1.pipeline import (
            M07ChunkStepCommandV1,
        )
        from data_platform.layer2.processing_workflow.public.v2.references import (
            ExactRefV1,
            InputRole,
            ModuleInputBundleV1,
            RoleBoundRefV1,
        )

        organization_id = command.context.organization_id
        by_kind = {item.artifact_kind: item for item in command.input_artifacts}
        normalization = by_kind.get("NORMALIZATION_BATCH")
        if normalization is None:
            raise ValueError("L2-M07-NORMALIZATION-INPUT-MISSING")
        pinned = self.runtime.pinned_inputs(organization_id)
        input_mode = InputMode(pinned["input_mode"])
        semantic = by_kind.get("SEMANTIC_BATCH")
        if input_mode == InputMode.SEMANTIC_TEXT and semantic is None:
            raise ValueError("L2-M07-SEMANTIC-INPUT-MISSING")
        inputs = [
            RoleBoundRefV1(
                role=InputRole.NORMALIZATION_BATCH,
                reference=ExactRefV1(
                    owner="L2-M04",
                    kind="NORMALIZATION_BATCH",
                    organization_id=organization_id,
                    object_id=str(normalization.artifact_id),
                    version=normalization.artifact_version,
                    schema_name="data-platform.l2.m04.normalization-batch",
                    schema_version="1.0",
                    checksum=normalization.checksum_sha256,
                ),
            )
        ]
        if semantic is not None and input_mode == InputMode.SEMANTIC_TEXT:
            inputs.append(
                RoleBoundRefV1(
                    role=InputRole.SEMANTIC_BATCH,
                    reference=ExactRefV1(
                        owner="L2-M06",
                        kind="SEMANTIC_BATCH",
                        organization_id=organization_id,
                        object_id=str(semantic.artifact_id),
                        version=semantic.artifact_version,
                        schema_name="data-platform.l2.m06.semantic-batch",
                        schema_version="1.0",
                        checksum=semantic.checksum_sha256,
                    ),
                )
            )
        inputs.extend(
            (
                RoleBoundRefV1(role=InputRole.CHUNK_POLICY, reference=pinned["chunk_policy_ref"]),
                RoleBoundRefV1(
                    role=InputRole.EMBEDDING_PROFILE, reference=pinned["embedding_profile_ref"]
                ),
            )
        )
        input_root = hashlib.sha256(
            json.dumps(
                [item.model_dump(mode="json") for item in inputs],
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        bundle = ModuleInputBundleV1(
            organization_id=organization_id,
            run_id=command.context.run_id,
            step_id=command.context.step_run_id,
            generation=0,
            snapshot_id=command.context.snapshot_id,
            inputs=tuple(inputs),
            context_root=None if semantic is None else semantic.checksum_sha256,
            policy_root=pinned["chunk_policy_ref"].checksum,
            input_root=input_root,
        )
        step = M07ChunkStepCommandV1(
            command_id=command.command_id,
            input_bundle=bundle,
            input_mode=input_mode,
            fencing_token=command.fencing_token,
            idempotency_key=command.idempotency_key,
            effect_key=command.semantic_effect_key,
            deadline_at=command.context.deadline_at,
        )
        result = self.runtime.execute(step, heartbeat=self._throttled_heartbeat(command))
        checkpoint_id = stable_uuid("m07-checkpoint", command.semantic_effect_key)
        return success_status(
            command,
            producer_module="L2-M07",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=hashlib.sha256(
                f"m07-terminal:{checkpoint_id}:{result.collection_root}".encode()
            ).hexdigest(),
            artifact_id=result.chunk_set_id,
            artifact_kind="CHUNK_SET",
            artifact_checksum=result.collection_root,
        )


class QualityReviewStepExecutor:
    """Translate the run-level M01 ``run:quality`` command into one M08 evaluation.

    The command carries exactly one ``RUN_OUTPUT_SET`` reference (the digest of
    every predecessor output).  M08 re-derives it from the run before reading,
    evaluates the rule bundle and publishes the accepted-view manifest; the
    step output is that ``FINAL_MANIFEST``, which lets M01 complete the run by
    FINAL_PUBLISH.  A failed quality gate is a non-retryable step failure.
    """

    def __init__(
        self,
        runtime: Any,
        *,
        heartbeat: Callable[[ProcessingStepCommandV1], None] | None = None,
        heartbeat_interval_seconds: float = 60.0,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if getattr(runtime, "evaluate", None) is None:
            raise ValueError("L2-M08-EXECUTION-NOT-COMPOSED")
        self.runtime = runtime
        self.heartbeat = heartbeat
        self.heartbeat_interval_seconds = heartbeat_interval_seconds
        self._monotonic = monotonic

    def _throttled_heartbeat(self, command: ProcessingStepCommandV1) -> Callable[[], None]:
        heartbeat = self.heartbeat
        last = [self._monotonic()]

        def beat() -> None:
            now = self._monotonic()
            if heartbeat is not None and now - last[0] >= self.heartbeat_interval_seconds:
                heartbeat(command)
                last[0] = now

        return beat

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        from data_platform.layer2.processing_workflow.public.v1.run_outputs import (
            RUN_OUTPUT_SET_KIND,
        )
        from data_platform.layer2.quality_review.public.v1.thesis import QualityRunCommandV1

        output_set = next(
            (item for item in command.input_artifacts if item.artifact_kind == RUN_OUTPUT_SET_KIND),
            None,
        )
        if output_set is None:
            return failure_status(
                command, producer_module="L2-M08", reason_code="L2-M08-RUN-OUTPUT-SET-MISSING"
            )
        result = self.runtime.evaluate(
            QualityRunCommandV1(
                organization_id=command.context.organization_id,
                run_id=command.context.run_id,
                step_run_id=command.context.step_run_id,
                snapshot_id=command.context.snapshot_id,
                effect_key=command.semantic_effect_key,
                output_set_id=output_set.artifact_id,
                output_set_checksum=output_set.checksum_sha256,
            ),
            heartbeat=self._throttled_heartbeat(command),
        )
        if result.gate == "FAIL" or result.manifest_id is None or result.manifest_checksum is None:
            return failure_status(
                command,
                producer_module="L2-M08",
                reason_code=result.reason_code or "L2-M08-QUALITY-GATE-FAILED",
            )
        checkpoint_id = stable_uuid("m08-checkpoint", command.semantic_effect_key)
        return success_status(
            command,
            producer_module="L2-M08",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=hashlib.sha256(
                f"m08-terminal:{checkpoint_id}:{result.report_id}".encode()
            ).hexdigest(),
            artifact_id=UUID(result.manifest_id),
            artifact_kind="FINAL_MANIFEST",
            artifact_checksum=result.manifest_checksum,
        )


__all__ = [
    "ChunkingEmbeddingExecutor",
    "ChunkingEmbeddingStepExecutor",
    "DocumentExtractionExecutor",
    "EntityResolutionExecutor",
    "MongoNormalizationExecutor",
    "QualityReviewStepExecutor",
    "SemanticEnrichmentExecutor",
    "SemanticEnrichmentStepExecutor",
    "failure_status",
    "stable_uuid",
    "success_status",
]
