"""Load a tenant-scoped quality summary without leaking existence or PII."""

from __future__ import annotations

from uuid import UUID

from data_platform.layer2.application.ports.intake_store import IntakeStore
from data_platform.layer2.application.use_cases.run_status_projection import quality_report_uri
from data_platform.layer2.contracts.v1.quality_report import QualityReportSummaryView
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.errors import PlatformError


class GetQualityReport:
    def __init__(self, store: IntakeStore) -> None:
        self._store = store

    def execute(self, run_id: UUID, context: AccessContext) -> QualityReportSummaryView:
        with self._store.transaction() as unit:
            run = unit.get_run(context.tenant_id, run_id)
            if run is None:
                raise PlatformError(code="NOT_FOUND", message="Resource not found")
            report = unit.get_quality_report(context.tenant_id, run_id)
            artifacts = unit.list_artifact_manifests(context.tenant_id, run_id)
        if report is None:
            raise PlatformError(code="NOT_FOUND", message="Resource not found")
        return QualityReportSummaryView.from_stored(
            run=run,
            report=report,
            quality_report_ref=quality_report_uri(artifacts),
        )
