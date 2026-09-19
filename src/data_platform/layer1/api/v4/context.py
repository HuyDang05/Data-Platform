"""v4 retrieve-context HTTP endpoints."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.retrieve_context import (
    GetContextPackage,
    RetrieveContext,
)
from data_platform.layer1.contracts.v4.common import V4ErrorEnvelope
from data_platform.layer1.contracts.v4.context import ContextPackage, RetrieveContextRequest
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(tags=["Context v4"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V4ErrorEnvelope}


@router.post(
    "/context/retrieve",
    operation_id="retrieveContextV4",
    response_model=ContextPackage,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
    },
)
def retrieve_context(
    body: RetrieveContextRequest,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> ContextPackage:
    use_case = cast(RetrieveContext, request.app.state.retrieve_context)
    return use_case.execute(body, context=context)


@router.get(
    "/context-packages/{package_id}",
    operation_id="getContextPackageV4",
    response_model=ContextPackage,
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_context_package(
    package_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> ContextPackage:
    query = cast(GetContextPackage, request.app.state.get_context_package)
    return query.execute(package_id, context)
