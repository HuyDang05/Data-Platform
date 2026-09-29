"""Preflight + keyset extract with checkpoint/resume. Does not normalize."""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from json import dumps, loads
from uuid import UUID, uuid4

from data_platform.layer2.application.ports.artifact_staging import ArtifactStagingPort
from data_platform.layer2.application.ports.controlled_data_access import ControlledDataAccessPort
from data_platform.layer2.application.ports.intake_store import IntakeStore
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.checkpoint import (
    assert_checkpoint_compatible,
    checkpoint_from_mapping,
    next_batch_sequence,
    resume_cursor,
)
from data_platform.layer2.domain.normalization import normalize_customer_record, records_to_ndjson
from data_platform.layer2.domain.preflight import run_preflight
from data_platform.layer2.domain.routing import STRUCTURED_EXTRACTION
from data_platform.layer2.domain.run_states import (
    ProcessingPhase,
    ProcessingRunStatus,
    StepRunStatus,
    assert_f009_run_status,
)
from data_platform.layer2.infrastructure.intake.extraction_profile import FileExtractionProfileCatalog
from data_platform.layer2.infrastructure.postgres.bindings import FileSourceBindingCatalog
from data_platform.layer2.infrastructure.postgres.keyset import assert_query_does_not_use_raw_reference
from data_platform.layer2.infrastructure.staging.memory import MemoryArtifactStaging
from data_platform.shared.kernel.clock import Clock

_EXTRACT_COMPLETE = frozenset(
    {
        StepRunStatus.CHECKPOINTED.value,
        StepRunStatus.SUCCEEDED.value,
        StepRunStatus.SUCCEEDED_WITH_WARNINGS.value,
    }
)


@dataclass(frozen=True, slots=True)
class ProcessStructuredRunResult:
    run_id: UUID
    status: str
    step_status: str
    error_code: str | None
    batch_count: int


class ProcessStructuredRun:
    def __init__(
        self,
        store: IntakeStore,
        access: ControlledDataAccessPort,
        clock: Clock,
        *,
        profiles: FileExtractionProfileCatalog | None = None,
        bindings: FileSourceBindingCatalog | None = None,
        staging: ArtifactStagingPort | None = None,
        halt_after_sequence: int | None = None,
        halt_before_commit_sequence: int | None = None,
    ) -> None:
        self._store = store
        self._access = access
        self._clock = clock
        self._profiles = profiles or FileExtractionProfileCatalog()
        self._bindings = bindings or FileSourceBindingCatalog()
        self._staging = staging or MemoryArtifactStaging()
        self._halt_after_sequence = halt_after_sequence
        self._halt_before_commit_sequence = halt_before_commit_sequence

    def execute(self, tenant_id: str, run_id: UUID) -> ProcessStructuredRunResult:
        now = self._clock.now()
        with self._store.transaction() as unit:
            run = unit.get_run(tenant_id, run_id)
            snapshot = unit.get_workflow_snapshot(tenant_id, run_id)
            step = unit.get_step_run(tenant_id, run_id, STRUCTURED_EXTRACTION)
        if run is None:
            raise Layer2Error(Layer2ErrorCode.L2_RUN_NOT_QUEUED, "Run was not found")
        if snapshot is None:
            raise Layer2Error(
                Layer2ErrorCode.L2_WORKFLOW_SNAPSHOT_MISSING,
                "Workflow snapshot is missing",
            )
        if step is None:
            raise Layer2Error(Layer2ErrorCode.L2_STEP_NOT_QUEUED, "Structured step is missing")
        step_id = UUID(str(step["step_id"]))
        if str(step["status"]) in _EXTRACT_COMPLETE:
            with self._store.transaction() as unit:
                checkpoint = checkpoint_from_mapping(
                    unit.get_batch_checkpoint(tenant_id, run_id, step_id)
                )
            return ProcessStructuredRunResult(
                run_id=run_id,
                status=str(run["status"]),
                step_status=str(step["status"]),
                error_code=None,
                batch_count=0 if checkpoint is None else checkpoint.last_batch_sequence,
            )
        if str(step["status"]) == StepRunStatus.BLOCKED.value:
            return ProcessStructuredRunResult(
                run_id=run_id,
                status=str(run["status"]),
                step_status=str(step["status"]),
                error_code=None if run.get("error_code") is None else str(run["error_code"]),
                batch_count=0,
            )
        raw_reference = str(snapshot.get("raw_reference") or "")
        profile = self._profiles.load_for(tenant_id=tenant_id, object_name="customer")
        if "audit_log" in raw_reference and profile is not None:
            profile = replace(profile, object_name="audit_log")
        binding = self._bindings.find(tenant_id=tenant_id, source_id=UUID(str(run["source_id"])))
        try:
            started = run_preflight(
                tenant_id=tenant_id,
                run=run,
                snapshot=snapshot,
                step=step,
                profile=profile,
                binding=binding,
                schema_columns=None,
                inspect_schema=False,
            )
        except Layer2Error as error:
            return self._block(
                tenant_id=tenant_id,
                run=run,
                step=step,
                error=error,
                now=now,
                binding_id=getattr(binding, "binding_id", "unknown"),
            )
        schema = self._access.inspect_schema(
            tenant_id=tenant_id,
            run_id=run_id,
            binding_id=started.binding.binding_id,
            schema_name=started.profile.schema_name,
            object_name=started.profile.object_name,
        )
        try:
            ready = run_preflight(
                tenant_id=tenant_id,
                run=run,
                snapshot=snapshot,
                step=step,
                profile=started.profile,
                binding=started.binding,
                schema_columns=schema,
                inspect_schema=True,
            )
        except Layer2Error as error:
            return self._block(
                tenant_id=tenant_id,
                run=run,
                step=step,
                error=error,
                now=now,
                binding_id=started.binding.binding_id,
            )
        self._reconcile_orphans(tenant_id=tenant_id, run_id=run_id)
        with self._store.transaction() as unit:
            checkpoint = checkpoint_from_mapping(
                unit.get_batch_checkpoint(tenant_id, run_id, step_id)
            )
        try:
            assert_checkpoint_compatible(
                checkpoint,
                profile=ready.profile,
                source_snapshot_marker=(
                    None if checkpoint is None else checkpoint.source_snapshot_marker
                ),
            )
        except Layer2Error as error:
            return self._block(
                tenant_id=tenant_id,
                run=run,
                step=step,
                error=error,
                now=now,
                binding_id=ready.binding.binding_id,
            )
        assert_f009_run_status(ProcessingRunStatus.RUNNING.value)
        with self._store.transaction() as unit:
            unit.mark_run_extracting(
                tenant_id,
                run_id,
                status=ProcessingRunStatus.RUNNING.value,
                phase=ProcessingPhase.EXTRACTING.value,
                error_code=None,
                now=now,
            )
            unit.mark_step_extracting(
                tenant_id,
                run_id,
                STRUCTURED_EXTRACTION,
                status=StepRunStatus.RUNNING.value,
                phase=ProcessingPhase.EXTRACTING.value,
                now=now,
            )
            attempt = unit.start_step_attempt(
                tenant_id=tenant_id,
                run_id=run_id,
                step_id=step_id,
                correlation_id=UUID(str(run["correlation_id"])),
                now=now,
            )
            unit.record_access_attempt(
                access_id=uuid4(),
                tenant_id=tenant_id,
                run_id=run_id,
                binding_id=ready.binding.binding_id,
                outcome="ALLOWED",
                error_code=None,
                duration_ms=0,
                created_at=now,
            )
        attempt_id = UUID(str(attempt["attempt_id"]))
        attempt_number = int(attempt["attempt_number"])
        cursor = resume_cursor(checkpoint)
        sequence = next_batch_sequence(checkpoint) - 1
        marker = None if checkpoint is None else checkpoint.source_snapshot_marker
        accumulated_records = 0 if checkpoint is None else checkpoint.record_count
        accumulated_bytes = 0 if checkpoint is None else checkpoint.byte_count
        while True:
            page = self._access.fetch_keyset_page(
                tenant_id=tenant_id,
                run_id=run_id,
                binding_id=ready.binding.binding_id,
                profile=ready.profile,
                cursor_after=cursor,
                batch_size=ready.profile.batch_size,
            )
            assert_query_does_not_use_raw_reference(str(page["sql"]), raw_reference)
            rows = list(page["rows"])  # type: ignore[arg-type]
            if not rows:
                break
            page_marker = str(page["source_snapshot_marker"])
            if marker is None:
                marker = page_marker
            elif page_marker != marker:
                raise Layer2Error(
                    Layer2ErrorCode.L2_CHECKPOINT_INVALID,
                    "Source snapshot marker changed between batches",
                )
            assert_checkpoint_compatible(
                checkpoint,
                profile=ready.profile,
                source_snapshot_marker=page_marker,
            )
            sequence += 1
            cursor_start = "0" if cursor is None else cursor
            cursor_end = str(rows[-1][ready.profile.cursor_field])
            encoded = dumps(rows, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
            try:
                if self._halt_before_commit_sequence == sequence:
                    self._staging.write(
                        tenant_id=tenant_id,
                        run_id=run_id,
                        kind="EXTRACTED_BATCH",
                        payload=encoded,
                        content_type="application/x-ndjson",
                        step_id=step_id,
                        sequence=sequence,
                        attempt_number=attempt_number,
                    )
                    with self._store.transaction() as unit:
                        unit.finish_step_attempt(
                            attempt_id,
                            status=StepRunStatus.FAILED.value,
                            error_code=Layer2ErrorCode.L2_INTERNAL_ERROR.value,
                            now=self._clock.now(),
                        )
                    raise Layer2Error(
                        Layer2ErrorCode.L2_INTERNAL_ERROR,
                        "Simulated crash after artifact write",
                        retryable=True,
                    )
                staged = self._staging.write(
                    tenant_id=tenant_id,
                    run_id=run_id,
                    kind="EXTRACTED_BATCH",
                    payload=encoded,
                    content_type="application/x-ndjson",
                    step_id=step_id,
                    sequence=sequence,
                    attempt_number=attempt_number,
                )
            except Layer2Error as error:
                if error.code != Layer2ErrorCode.L2_INTERNAL_ERROR.value:
                    with self._store.transaction() as unit:
                        unit.finish_step_attempt(
                            attempt_id,
                            status=StepRunStatus.FAILED.value,
                            error_code=error.code,
                            now=self._clock.now(),
                        )
                raise
            artifact_id = UUID(str(staged["artifact_id"]))
            if str(staged["checksum_sha256"]) != sha256(encoded).hexdigest():
                raise Layer2Error(
                    Layer2ErrorCode.L2_ARTIFACT_CHECKSUM_MISMATCH,
                    "Staged object checksum does not match the payload",
                )
            accumulated_records += len(rows)
            accumulated_bytes += int(staged["size_bytes"])
            with self._store.transaction() as unit:
                unit.record_artifact_manifest(
                    artifact_id=artifact_id,
                    tenant_id=tenant_id,
                    run_id=run_id,
                    kind="EXTRACTED_BATCH",
                    uri=str(staged["uri"]),
                    checksum_sha256=str(staged["checksum_sha256"]),
                    size_bytes=int(staged["size_bytes"]),
                    content_type=str(staged["content_type"]),
                    record_count=len(rows),
                    schema_version="1.0",
                    state="COMMITTED",
                    created_at=self._clock.now(),
                )
                unit.record_extracted_batch(
                    batch_id=uuid4(),
                    tenant_id=tenant_id,
                    run_id=run_id,
                    step_id=step_id,
                    batch_sequence=sequence,
                    cursor_start=cursor_start,
                    cursor_end=cursor_end,
                    record_count=len(rows),
                    byte_count=int(staged["size_bytes"]),
                    content_checksum=str(staged["checksum_sha256"]),
                    profile_version=ready.profile.profile_version,
                    source_snapshot_marker=marker,
                    status="COMMITTED",
                    created_at=self._clock.now(),
                    artifact_id=artifact_id,
                )
                unit.upsert_batch_checkpoint(
                    tenant_id=tenant_id,
                    run_id=run_id,
                    step_id=step_id,
                    last_batch_sequence=sequence,
                    cursor_value=cursor_end,
                    artifact_ref=str(staged["uri"]),
                    artifact_checksum=str(staged["checksum_sha256"]),
                    record_count=accumulated_records,
                    byte_count=accumulated_bytes,
                    source_snapshot_marker=marker,
                    profile_version=ready.profile.profile_version,
                    now=self._clock.now(),
                )
            self._staging.commit(tenant_id=tenant_id, run_id=run_id, artifact_id=artifact_id)
            checkpoint = checkpoint_from_mapping(
                {
                    "last_batch_sequence": sequence,
                    "cursor_value": cursor_end,
                    "profile_version": ready.profile.profile_version,
                    "source_snapshot_marker": marker,
                    "record_count": accumulated_records,
                    "byte_count": accumulated_bytes,
                    "artifact_ref": str(staged["uri"]),
                    "artifact_checksum": str(staged["checksum_sha256"]),
                }
            )
            cursor = cursor_end
            if self._halt_after_sequence == sequence:
                with self._store.transaction() as unit:
                    unit.finish_step_attempt(
                        attempt_id,
                        status=StepRunStatus.FAILED.value,
                        error_code=Layer2ErrorCode.L2_INTERNAL_ERROR.value,
                        now=self._clock.now(),
                    )
                raise Layer2Error(
                    Layer2ErrorCode.L2_INTERNAL_ERROR,
                    "Simulated crash after checkpoint",
                    retryable=True,
                )
            if len(rows) < ready.profile.batch_size:
                break
        self._write_normalized_dataset(
            tenant_id=tenant_id,
            run=run,
            step_id=step_id,
            profile=ready.profile,
            attempt_number=attempt_number,
        )
        with self._store.transaction() as unit:
            unit.mark_step_extracting(
                tenant_id,
                run_id,
                STRUCTURED_EXTRACTION,
                status=StepRunStatus.CHECKPOINTED.value,
                phase=ProcessingPhase.NORMALIZING.value,
                now=self._clock.now(),
            )
            unit.finish_step_attempt(
                attempt_id,
                status=StepRunStatus.CHECKPOINTED.value,
                error_code=None,
                now=self._clock.now(),
            )
        return ProcessStructuredRunResult(
            run_id=run_id,
            status=ProcessingRunStatus.RUNNING.value,
            step_status=StepRunStatus.CHECKPOINTED.value,
            error_code=None,
            batch_count=sequence,
        )

    def _reconcile_orphans(self, *, tenant_id: str, run_id: UUID) -> None:
        listing = getattr(self._staging, "uncommitted", None)
        uncommitted = listing(run_id) if callable(listing) else []
        for artifact_id in list(uncommitted):
            self._staging.mark_orphan(tenant_id=tenant_id, run_id=run_id, artifact_id=artifact_id)
            with self._store.transaction() as unit:
                unit.mark_artifact_state(artifact_id, state="ORPHAN")

    def _write_normalized_dataset(
        self,
        *,
        tenant_id: str,
        run: dict[str, object],
        step_id: UUID,
        profile,
        attempt_number: int,
    ) -> None:
        run_id = UUID(str(run["run_id"]))
        with self._store.transaction() as unit:
            batches = unit.get_extracted_batches(tenant_id, run_id, step_id)
            unit.mark_step_extracting(
                tenant_id,
                run_id,
                STRUCTURED_EXTRACTION,
                status=StepRunStatus.RUNNING.value,
                phase=ProcessingPhase.NORMALIZING.value,
                now=self._clock.now(),
            )
        records: list[dict[str, object]] = []
        observed_at = self._clock.now()
        for batch in batches:
            artifact_id = batch.get("artifact_id")
            if artifact_id is None:
                raise Layer2Error(
                    Layer2ErrorCode.L2_NORMALIZATION_FAILED,
                    "Extracted batch is missing an artifact reference",
                )
            payload = self._staging.read(artifact_id=UUID(str(artifact_id)))
            rows = loads(payload.decode("utf-8"))
            sequence = int(batch["batch_sequence"])
            for row in rows:
                records.append(
                    normalize_customer_record(
                        row,
                        tenant_id=tenant_id,
                        run_id=run_id,
                        step_id=step_id,
                        batch_sequence=sequence,
                        source_id=UUID(str(run["source_id"])),
                        asset_id=UUID(str(run["asset_id"])),
                        asset_version=int(run["asset_version"]),
                        profile=profile,
                        observed_at=observed_at,
                    )
                )
        encoded = records_to_ndjson(records)
        staged = self._staging.write(
            tenant_id=tenant_id,
            run_id=run_id,
            kind="NORMALIZED_DATASET",
            payload=encoded,
            content_type="application/x-ndjson",
            step_id=step_id,
            sequence=1,
            attempt_number=attempt_number,
        )
        artifact_id = UUID(str(staged["artifact_id"]))
        with self._store.transaction() as unit:
            unit.record_artifact_manifest(
                artifact_id=artifact_id,
                tenant_id=tenant_id,
                run_id=run_id,
                kind="NORMALIZED_DATASET",
                uri=str(staged["uri"]),
                checksum_sha256=str(staged["checksum_sha256"]),
                size_bytes=int(staged["size_bytes"]),
                content_type=str(staged["content_type"]),
                record_count=len(records),
                schema_version="1.0",
                state="COMMITTED",
                created_at=self._clock.now(),
            )
        self._staging.commit(tenant_id=tenant_id, run_id=run_id, artifact_id=artifact_id)

    def _block(
        self,
        *,
        tenant_id: str,
        run: dict[str, object],
        step: dict[str, object],
        error: Layer2Error,
        now,
        binding_id: str,
    ) -> ProcessStructuredRunResult:
        run_id = UUID(str(run["run_id"]))
        with self._store.transaction() as unit:
            unit.mark_run_extracting(
                tenant_id,
                run_id,
                status=ProcessingRunStatus.BLOCKED.value,
                phase=ProcessingPhase.PREFLIGHT.value,
                error_code=error.code,
                now=now,
            )
            unit.mark_step_extracting(
                tenant_id,
                run_id,
                STRUCTURED_EXTRACTION,
                status=StepRunStatus.BLOCKED.value,
                phase=ProcessingPhase.PREFLIGHT.value,
                now=now,
            )
            unit.record_access_attempt(
                access_id=uuid4(),
                tenant_id=tenant_id,
                run_id=run_id,
                binding_id=binding_id,
                outcome="DENIED",
                error_code=error.code,
                duration_ms=0,
                created_at=now,
            )
        return ProcessStructuredRunResult(
            run_id=run_id,
            status=ProcessingRunStatus.BLOCKED.value,
            step_status=StepRunStatus.BLOCKED.value,
            error_code=error.code,
            batch_count=0,
        )
