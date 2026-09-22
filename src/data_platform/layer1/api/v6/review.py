"""v6 HITL review HTTP endpoints."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.ingest_review_task import IngestReviewTask
from data_platform.layer1.contracts.errors import Layer1V6ErrorCode, ReviewContractError
from data_platform.layer1.contracts.v6.common import V6ErrorEnvelope
from data_platform.layer1.contracts.v6.review import ReviewTaskSummary, review_task_summary
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.errors import PlatformError

router = APIRouter(tags=["Review v6"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V6ErrorEnvelope}


def require_layer1_review_access(
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)],
    actor_id: Annotated[
        str,
        Header(alias="X-Actor-ID", min_length=3, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$"),
    ],
) -> AccessContext:
    """Reuse tenant/token checks and bind the reviewer actor for v6 only."""
    del request
    return AccessContext(
        environment_id=context.environment_id,
        tenant_id=context.tenant_id,
        actor_id=actor_id,
        correlation_id=context.correlation_id,
    )


@router.get(
    "/review-tasks",
    operation_id="listReviewTasksV6",
    response_model=tuple[ReviewTaskSummary, ...],
)
def list_review_tasks(
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_review_access)] = None,  # type: ignore[assignment]
) -> tuple[ReviewTaskSummary, ...]:
    del request, context
    return ()


@router.get(
    "/review-tasks/{task_id}",
    operation_id="getReviewTaskPackageV6",
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_review_task(
    task_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_review_access)] = None,  # type: ignore[assignment]
) -> None:
    del task_id, request, context
    raise PlatformError(code="NOT_FOUND", message="Resource not found")


@router.post(
    "/classification-runs/{run_id}/review-tasks",
    operation_id="ingestReviewTaskFromClassificationV6",
    response_model=ReviewTaskSummary,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_200_OK: {"model": ReviewTaskSummary},
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
    },
)
def ingest_review_task(
    run_id: UUID,
    request: Request,
    response: Response,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[AccessContext, Depends(require_layer1_review_access)] = None,  # type: ignore[assignment]
) -> ReviewTaskSummary:
    ingest = cast(IngestReviewTask, request.app.state.ingest_review_task)
    result = ingest.execute(
        context.tenant_id,
        run_id,
        idempotency_key=idempotency_key,
        correlation_id=context.correlation_id,
    )
    if result is None:
        raise ReviewContractError(
            Layer1V6ErrorCode.INVALID_REVIEW_ACTION,
            "Classification result does not require a review task",
        )
    response.status_code = status.HTTP_201_CREATED if result.created else status.HTTP_200_OK
    return review_task_summary(result.task)
