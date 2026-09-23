"""v7 catalog publication HTTP endpoints (shell)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.contracts.v7.common import V7ErrorEnvelope
from data_platform.layer1.contracts.v7.processing_plan import ProcessingPlanView
from data_platform.layer1.contracts.v7.publication import (
    PublicationRef,
    PublicationStatusView,
    PublishAssetRequest,
)
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(tags=["Publication v7"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V7ErrorEnvelope}


def require_layer1_publish_access(
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)],
    actor_id: Annotated[
        str,
        Header(alias="X-Actor-ID", min_length=3, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$"),
    ],
) -> AccessContext:
    del request
    return AccessContext(
        environment_id=context.environment_id,
        tenant_id=context.tenant_id,
        actor_id=actor_id,
        correlation_id=context.correlation_id,
    )


def _not_configured() -> None:
    raise PublicationContractError(
        Layer1V7ErrorCode.INTERNAL_ERROR,
        "Publication use cases are not configured",
    )


@router.post(
    "/assets/{asset_id}:publish",
    operation_id="publishAssetV7",
    response_model=PublicationRef,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_200_OK: {"model": PublicationRef},
        status.HTTP_403_FORBIDDEN: _ERROR_RESPONSE,
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
    },
)
def publish_asset(
    asset_id: UUID,
    body: PublishAssetRequest,
    request: Request,
    idempotency_key: Annotated[
        str,
        Header(
            alias="Idempotency-Key",
            min_length=8,
            max_length=128,
            pattern=r"^[A-Za-z0-9._:-]+$",
        ),
    ],
    context: Annotated[AccessContext, Depends(require_layer1_publish_access)] = None,  # type: ignore[assignment]
) -> PublicationRef:
    del asset_id, body, request, idempotency_key, context
    _not_configured()
    raise AssertionError("unreachable")


@router.get(
    "/publications/{publication_id}",
    operation_id="getPublicationV7",
    response_model=PublicationStatusView,
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_publication(
    publication_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_publish_access)] = None,  # type: ignore[assignment]
) -> PublicationStatusView:
    del publication_id, request, context
    _not_configured()
    raise AssertionError("unreachable")


@router.get(
    "/assets/{asset_id}/publications",
    operation_id="listAssetPublicationsV7",
    response_model=tuple[PublicationRef, ...],
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def list_asset_publications(
    asset_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_publish_access)] = None,  # type: ignore[assignment]
    asset_version: Annotated[int | None, Query(ge=1)] = None,
) -> tuple[PublicationRef, ...]:
    del asset_id, request, context, asset_version
    _not_configured()
    raise AssertionError("unreachable")


@router.post(
    "/publications/{publication_id}:retry",
    operation_id="retryPublicationV7",
    response_model=PublicationRef,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
        status.HTTP_422_UNPROCESSABLE_CONTENT: _ERROR_RESPONSE,
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
    },
)
def retry_publication(
    publication_id: UUID,
    request: Request,
    idempotency_key: Annotated[
        str,
        Header(
            alias="Idempotency-Key",
            min_length=8,
            max_length=128,
            pattern=r"^[A-Za-z0-9._:-]+$",
        ),
    ],
    context: Annotated[AccessContext, Depends(require_layer1_publish_access)] = None,  # type: ignore[assignment]
) -> PublicationRef:
    del publication_id, request, idempotency_key, context
    _not_configured()
    raise AssertionError("unreachable")


@router.get(
    "/processing-plans/{plan_id}",
    operation_id="getProcessingPlanV7",
    response_model=ProcessingPlanView,
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_processing_plan(
    plan_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_publish_access)] = None,  # type: ignore[assignment]
) -> ProcessingPlanView:
    del plan_id, request, context
    _not_configured()
    raise AssertionError("unreachable")
