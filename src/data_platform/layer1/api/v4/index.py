"""v4 document-index HTTP endpoints."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.start_index_document import (
    GetDocumentIndexStateV4,
    GetIndexRunV4,
    StartIndexDocument,
)
from data_platform.layer1.contracts.v4.common import V4ErrorEnvelope
from data_platform.layer1.contracts.v4.index import (
    DocumentIndexStateResponse,
    IndexDocumentRequest,
    IndexRun,
    IndexRunAccepted,
)
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(tags=["Index v4"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V4ErrorEnvelope}


@router.post(
    "/documents/{asset_id}/index",
    operation_id="startDocumentIndexV4",
    response_model=IndexRunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
    },
)
def start_document_index(
    asset_id: UUID,
    body: IndexDocumentRequest,
    request: Request,
    response: Response,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> IndexRunAccepted:
    start = cast(StartIndexDocument, request.app.state.start_index_document)
    accepted = start.execute(
        asset_id, body, idempotency_key=idempotency_key, context=context
    )
    response.status_code = status.HTTP_200_OK if accepted.reused else status.HTTP_202_ACCEPTED
    return accepted


@router.get(
    "/index-runs/{run_id}",
    operation_id="getIndexRunV4",
    response_model=IndexRun,
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_index_run(
    run_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> IndexRun:
    query = cast(GetIndexRunV4, request.app.state.get_index_run_v4)
    return query.execute(run_id, context)


@router.get(
    "/documents/{asset_id}/index-state",
    operation_id="getDocumentIndexStateV4",
    response_model=DocumentIndexStateResponse,
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_document_index_state(
    asset_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> DocumentIndexStateResponse:
    query = cast(GetDocumentIndexStateV4, request.app.state.get_document_index_state_v4)
    return query.execute(asset_id, context)
