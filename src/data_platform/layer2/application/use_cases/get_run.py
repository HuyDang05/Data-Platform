"""Load a tenant-scoped ProcessingRun status without leaking existence."""

from __future__ import annotations

from uuid import UUID

from data_platform.layer2.application.ports.intake_store import IntakeStore
from data_platform.layer2.application.use_cases.run_status_projection import (
    project_run_status,
    step_id_of,
)
from data_platform.layer2.contracts.v1.run import ProcessingRunStatusView
from data_platform.layer2.domain.routing import STRUCTURED_EXTRACTION
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.errors import PlatformError


class GetRun:
    def __init__(self, store: IntakeStore) -> None:
        self._store = store

    def execute(self, run_id: UUID, context: AccessContext) -> ProcessingRunStatusView:
        with self._store.transaction() as unit:
            row = unit.get_run(context.tenant_id, run_id)
            if row is None:
                raise PlatformError(code="NOT_FOUND", message="Resource not found")
            step = unit.get_step_run(context.tenant_id, run_id, STRUCTURED_EXTRACTION)
            checkpoint = None
            sid = step_id_of(step)
            if sid is not None:
                checkpoint = unit.get_batch_checkpoint(context.tenant_id, run_id, sid)
            quality = unit.get_quality_report(context.tenant_id, run_id)
            artifacts = unit.list_artifact_manifests(context.tenant_id, run_id)
        return ProcessingRunStatusView.from_stored_run(
            project_run_status(
                row,
                step=step,
                checkpoint=checkpoint,
                quality=quality,
                artifacts=artifacts,
            )
        )
