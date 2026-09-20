"""v5 semantic-classification HTTP endpoints."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.get_classification import (
    CancelClassification,
    GetClassificationProposal,
    GetClassificationRun,
)
from data_platform.layer1.application.use_cases.start_classification import StartClassification
from data_platform.layer1.contracts.v5.classification import (
    ClassificationRunAccepted,
    ClassificationRunResponse,
    StartClassificationRequest,
)
from data_platform.layer1.contracts.v5.common import V5ErrorEnvelope
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(tags=["Classification v5"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V5ErrorEnvelope}


@router.post(
    "/assets/{asset_id}/classifications",
    operation_id="startClassificationV5",
    response_model=ClassificationRunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_200_OK: {"model": ClassificationRunAccepted},
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
    },
)
def start_classification(
    asset_id: UUID,
    body: StartClassificationRequest,
    request: Request,
    response: Response,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> ClassificationRunAccepted:
    start = cast(StartClassification, request.app.state.start_classification)
    accepted = start.execute(asset_id, body, idempotency_key=idempotency_key, context=context)
    response.status_code = status.HTTP_200_OK if accepted.reused else status.HTTP_202_ACCEPTED
    return accepted


@router.get(
    "/classification-runs/{run_id}",
    operation_id="getClassificationRunV5",
    response_model=ClassificationRunResponse,
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_classification_run(
    run_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> ClassificationRunResponse:
    query = cast(GetClassificationRun, request.app.state.get_classification_run_v5)
    return query.execute(run_id, context)


@router.get(
    "/classification-runs/{run_id}/proposal",
    operation_id="getClassificationProposalV5",
    responses={
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
    },
)
def get_classification_proposal(
    run_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> Mapping[str, object]:
    query = cast(GetClassificationProposal, request.app.state.get_classification_proposal_v5)
    return query.execute(run_id, context)


@router.post(
    "/classification-runs/{run_id}/cancel",
    operation_id="cancelClassificationV5",
    response_model=ClassificationRunResponse,
    responses={
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
    },
)
def cancel_classification(
    run_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> ClassificationRunResponse:
    cancel = cast(CancelClassification, request.app.state.cancel_classification_v5)
    return cancel.execute(run_id, context)
