"""v5 semantic-classification HTTP endpoints."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.contracts.v5.classification import (
    ClassificationRunAccepted,
    ClassificationRunResponse,
    StartClassificationRequest,
)
from data_platform.layer1.contracts.v5.common import V5ErrorEnvelope
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(tags=["Classification v5"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V5ErrorEnvelope}


def _require_use_case(request: Request, name: str) -> object:
    handler = getattr(request.app.state, name, None)
    if handler is None:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Classification use case is not wired",
        )
    return handler


@router.post(
    "/assets/{asset_id}/classifications",
    operation_id="startClassificationV5",
    response_model=ClassificationRunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
    },
)
def start_classification(
    asset_id: UUID,
    body: StartClassificationRequest,
    request: Request,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> ClassificationRunAccepted:
    del asset_id, body, idempotency_key, context
    _require_use_case(request, "start_classification")
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Not implemented")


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
    del run_id, context
    _require_use_case(request, "get_classification_run_v5")
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Not implemented")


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
) -> dict[str, object]:
    del run_id, context
    _require_use_case(request, "get_classification_proposal_v5")
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Not implemented")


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
    del run_id, context
    cancel = cast(object, request.app.state.cancel_operation)
    del cancel
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Not implemented")
