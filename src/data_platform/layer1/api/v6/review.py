"""v6 HITL review HTTP endpoints."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.get_decision_package import GetDecisionPackage
from data_platform.layer1.application.use_cases.ingest_review_task import IngestReviewTask
from data_platform.layer1.application.use_cases.list_review_queue import ListReviewQueue
from data_platform.layer1.application.use_cases.reassign_review_task import ReassignReviewTask
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.contracts.errors import Layer1V6ErrorCode, ReviewContractError
from data_platform.layer1.contracts.v6.common import V6ErrorEnvelope
from data_platform.layer1.contracts.v6.review import (
    DecisionPackageView,
    ReassignRequest,
    ReviewDecisionView,
    ReviewTaskSummary,
    SubmitDecisionRequest,
    decision_package_view,
    review_decision_view,
    review_task_summary,
)
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.domain.review_task import ReviewPriority, ReviewType
from data_platform.shared.contracts.access import AccessContext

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
    domain: str | None = None,
    priority: ReviewPriority | None = None,
    status_filter: Annotated[ReviewTaskStatus | None, Query(alias="status")] = None,
    review_type: ReviewType | None = None,
) -> tuple[ReviewTaskSummary, ...]:
    listing = cast(ListReviewQueue, request.app.state.list_review_queue)
    tasks = listing.execute(
        context,
        domain=domain,
        priority=priority,
        status=status_filter,
        review_type=review_type,
    )
    return tuple(review_task_summary(task) for task in tasks)


@router.post(
    "/review-tasks/{task_id}/claim",
    operation_id="claimReviewTaskV6",
    response_model=ReviewTaskSummary,
    responses={
        status.HTTP_403_FORBIDDEN: _ERROR_RESPONSE,
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
    },
)
def claim_review_task(
    task_id: UUID,
    request: Request,
    if_match: Annotated[int, Header(alias="If-Match", ge=1)],
    context: Annotated[AccessContext, Depends(require_layer1_review_access)] = None,  # type: ignore[assignment]
) -> ReviewTaskSummary:
    claim = cast(ClaimReviewTask, request.app.state.claim_review_task)
    return review_task_summary(
        claim.execute(task_id, expected_version=if_match, context=context)
    )


@router.post(
    "/review-tasks/{task_id}/reassign",
    operation_id="reassignReviewTaskV6",
    response_model=ReviewTaskSummary,
    responses={
        status.HTTP_403_FORBIDDEN: _ERROR_RESPONSE,
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
    },
)
def reassign_review_task(
    task_id: UUID,
    body: ReassignRequest,
    request: Request,
    if_match: Annotated[int, Header(alias="If-Match", ge=1)],
    context: Annotated[AccessContext, Depends(require_layer1_review_access)] = None,  # type: ignore[assignment]
) -> ReviewTaskSummary:
    reassign = cast(ReassignReviewTask, request.app.state.reassign_review_task)
    return review_task_summary(
        reassign.execute(task_id, body, expected_version=if_match, context=context)
    )


@router.get(
    "/review-tasks/{task_id}",
    operation_id="getReviewTaskPackageV6",
    response_model=DecisionPackageView,
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_review_task(
    task_id: UUID,
    request: Request,
    response: Response,
    context: Annotated[AccessContext, Depends(require_layer1_review_access)] = None,  # type: ignore[assignment]
) -> DecisionPackageView:
    getter = cast(GetDecisionPackage, request.app.state.get_decision_package)
    package = getter.execute(task_id, context=context)
    response.headers["ETag"] = str(package.task.version)
    return decision_package_view(package)


@router.post(
    "/review-tasks/{task_id}/decisions",
    operation_id="submitReviewDecisionV6",
    response_model=ReviewDecisionView,
    responses={
        status.HTTP_200_OK: {"model": ReviewDecisionView},
        status.HTTP_403_FORBIDDEN: _ERROR_RESPONSE,
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
    },
)
def submit_review_decision(
    task_id: UUID,
    body: SubmitDecisionRequest,
    request: Request,
    response: Response,
    if_match: Annotated[int, Header(alias="If-Match", ge=1)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[AccessContext, Depends(require_layer1_review_access)] = None,  # type: ignore[assignment]
) -> ReviewDecisionView:
    submit = cast(SubmitReviewDecision, request.app.state.submit_review_decision)
    result = submit.execute(
        task_id,
        body,
        expected_version=if_match,
        idempotency_key=idempotency_key,
        context=context,
    )
    response.status_code = status.HTTP_201_CREATED if result.created else status.HTTP_200_OK
    return review_decision_view(result.decision, result.task.version)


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
