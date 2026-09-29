"""Preflight + keyset extract. Does not normalize or write source rows to operational JSONB."""

from __future__ import annotations

from dataclasses import dataclass, replace
from uuid import UUID, uuid4

from data_platform.layer2.application.ports.controlled_data_access import ControlledDataAccessPort
from data_platform.layer2.application.ports.intake_store import IntakeStore
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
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
from data_platform.shared.kernel.clock import Clock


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
    ) -> None:
        self._store = store
        self._access = access
        self._clock = clock
        self._profiles = profiles or FileExtractionProfileCatalog()
        self._bindings = bindings or FileSourceBindingCatalog()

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
        requested_object = "customer"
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
            return self._block(unit_factory=True, tenant_id=tenant_id, run=run, step=step, error=error, now=now, binding_id=getattr(binding, "binding_id", "unknown"))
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
                unit_factory=True,
                tenant_id=tenant_id,
                run=run,
                step=step,
                error=error,
                now=now,
                binding_id=started.binding.binding_id,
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
        cursor: str | None = None
        batch_count = 0
        marker: str | None = None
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
            batch_count += 1
            if marker is None:
                marker = str(page["source_snapshot_marker"])
            elif str(page["source_snapshot_marker"]) != marker:
                raise Layer2Error(
                    Layer2ErrorCode.L2_CHECKPOINT_INVALID,
                    "Source snapshot marker changed between batches",
                )
            cursor_start = "0" if cursor is None else cursor
            cursor_end = str(rows[-1][ready.profile.cursor_field])
            with self._store.transaction() as unit:
                unit.record_extracted_batch(
                    batch_id=uuid4(),
                    tenant_id=tenant_id,
                    run_id=run_id,
                    step_id=UUID(str(step["step_id"])),
                    batch_sequence=batch_count,
                    cursor_start=cursor_start,
                    cursor_end=cursor_end,
                    record_count=len(rows),
                    byte_count=int(page["byte_count"]),
                    content_checksum=str(page["content_checksum"]),
                    profile_version=ready.profile.profile_version,
                    source_snapshot_marker=marker,
                    status="COMMITTED",
                    created_at=self._clock.now(),
                )
            cursor = cursor_end
            if len(rows) < ready.profile.batch_size:
                break
        with self._store.transaction() as unit:
            unit.mark_step_extracting(
                tenant_id,
                run_id,
                STRUCTURED_EXTRACTION,
                status=StepRunStatus.CHECKPOINTED.value,
                phase=ProcessingPhase.EXTRACTING.value,
                now=self._clock.now(),
            )
        return ProcessStructuredRunResult(
            run_id=run_id,
            status=ProcessingRunStatus.RUNNING.value,
            step_status=StepRunStatus.CHECKPOINTED.value,
            error_code=None,
            batch_count=batch_count,
        )

    def _block(
        self,
        *,
        unit_factory: bool,
        tenant_id: str,
        run: dict[str, object],
        step: dict[str, object],
        error: Layer2Error,
        now,
        binding_id: str,
    ) -> ProcessStructuredRunResult:
        del unit_factory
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
