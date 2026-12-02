"""M01 step executor adapter for L2-M04."""

from __future__ import annotations

import itertools
import math
import pickle
import tempfile
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)
from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    BsonValueV1,
    RawEnvelopeBatchReadRequestV1,
    RawEnvelopeBatchResolveRequestV1,
    RawEnvelopeCollectionPageRequestV1,
    RawEnvelopeCollectionResolveRequestV1,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentElementV1,
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchResolveRequestV1,
    DocumentVersionV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    DuplicateCandidate,
    build_lineage,
    canonical_bytes,
    group_candidates,
    input_binding_digest,
    normalize_field,
    policy_binding_digest,
)
from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    checksum as normalization_checksum,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import (
    DuplicateEvidence,
    NormalizationEvidence,
    OutputVersionReceipt,
    PolicyCatalog,
    RejectedRecordEvidence,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    DocumentElementKind,
    InputKind,
    NormalizationBatchPageV1,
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

from .common import stable_uuid, success_status
from .m03_document_extraction import DocumentArtifactStore

#: Records normalized and committed as one evidence transaction.  Bounds worker
#: memory and WAN transaction size independently of the collection size.
M04_SLICE_RECORDS = 2_000


#: Public NORMALIZATION_BATCH page size (unchanged M04 -> M05 contract shape).
M04_PAGE_RECORDS = 500


#: Pages (with their output-version receipts) committed per transaction.
M04_PAGES_PER_TRANSACTION = 10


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
                            pickle.load(normalized_spill),  # noqa: S301  # nosec B301  # own TemporaryFile spill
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
                            cast(list[NormalizedRecordV1], pickle.load(final_spill))  # noqa: S301  # nosec B301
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
