"""GET ProcessingRun status for the caller's tenant."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, status

from data_platform.layer2.api.v1.access import require_layer2_access
from data_platform.layer2.application.use_cases.get_quality_report import GetQualityReport
from data_platform.layer2.application.use_cases.get_run import GetRun
from data_platform.layer2.contracts.v1.common import Layer2ErrorEnvelope
from data_platform.layer2.contracts.v1.quality_report import QualityReportSummaryView
from data_platform.layer2.contracts.v1.run import ProcessingRunStatusView
from data_platform.layer2.infrastructure.intake.file_policy import FileReaderDirectory
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.errors import PlatformError

router = APIRouter(tags=["Layer 2 v1"])
_ERROR_RESPONSE: dict[str, Any] = {"model": Layer2ErrorEnvelope}


def require_layer2_run_read(
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer2_access)],
    actor_id: Annotated[
        str,
        Header(alias="X-Actor-ID", min_length=1, max_length=64),
    ],
) -> AccessContext:
    directory = getattr(request.app.state, "layer2_readers", None)
    if isinstance(directory, FileReaderDirectory) and not directory.can_read_run(
        actor_id=actor_id, tenant_id=context.tenant_id
    ):
        raise PlatformError(code="NOT_FOUND", message="Resource not found")
    return AccessContext(
        environment_id=context.environment_id,
        tenant_id=context.tenant_id,
        actor_id=actor_id,
        correlation_id=context.correlation_id,
    )


@router.get(
    "/runs/{run_id}",
    operation_id="getLayer2RunV1",
    response_model=ProcessingRunStatusView,
    responses={
        status.HTTP_401_UNAUTHORIZED: _ERROR_RESPONSE,
        status.HTTP_403_FORBIDDEN: _ERROR_RESPONSE,
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
    },
)
def get_layer2_run(
    run_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer2_run_read)] = None,  # type: ignore[assignment]
) -> ProcessingRunStatusView:
    getter = getattr(request.app.state, "get_layer2_run", None)
    if getter is None:
        raise PlatformError(code="NOT_FOUND", message="Resource not found")
    return cast(GetRun, getter).execute(run_id, context)


@router.get(
    "/runs/{run_id}/quality-report",
    operation_id="getLayer2RunQualityReportV1",
    response_model=QualityReportSummaryView,
    responses={
        status.HTTP_401_UNAUTHORIZED: _ERROR_RESPONSE,
        status.HTTP_403_FORBIDDEN: _ERROR_RESPONSE,
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
    },
)
def get_layer2_run_quality_report(
    run_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer2_run_read)] = None,  # type: ignore[assignment]
) -> QualityReportSummaryView:
    getter = getattr(request.app.state, "get_layer2_quality_report", None)
    if getter is None:
        raise PlatformError(code="NOT_FOUND", message="Resource not found")
    return cast(GetQualityReport, getter).execute(run_id, context)
