"""v7 catalog publication HTTP endpoints."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.get_processing_plan import GetProcessingPlan
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.application.use_cases.retry_publication import RetryPublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.contracts.v7.common import V7ErrorEnvelope
from data_platform.layer1.contracts.v7.processing_plan import (
    ProcessingPlanView,
    processing_plan_view,
)
from data_platform.layer1.contracts.v7.publication import (
    PublicationRef,
    PublicationStatusView,
    PublishAssetRequest,
    publication_ref,
    publication_status_view,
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
    response: Response,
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
    enqueue = getattr(request.app.state, "enqueue_publication", None)
    if enqueue is None:
        _not_configured()
    result = cast(EnqueuePublication, enqueue).execute(
        asset_id,
        asset_version=body.asset_version,
        expected_catalog_version=body.expected_catalog_version,
        idempotency_key=idempotency_key,
        context=context,
    )
    response.status_code = (
        status.HTTP_202_ACCEPTED if result.created else status.HTTP_200_OK
    )
    return publication_ref(result.publication)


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
    reader = getattr(request.app.state, "get_publication", None)
    if reader is None:
        _not_configured()
    return publication_status_view(
        cast(GetPublication, reader).execute(publication_id, context)
    )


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
    reader = getattr(request.app.state, "get_publication", None)
    if reader is None:
        _not_configured()
    publications = cast(GetPublication, reader).list_for_asset(
        asset_id, context, asset_version=asset_version
    )
    return tuple(publication_ref(item) for item in publications)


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
    retry = getattr(request.app.state, "retry_publication", None)
    if retry is None:
        _not_configured()
    result = cast(RetryPublication, retry).execute(
        publication_id,
        idempotency_key=idempotency_key,
        context=context,
    )
    return publication_ref(result.publication)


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
    reader = getattr(request.app.state, "get_processing_plan", None)
    if reader is None:
        _not_configured()
    return processing_plan_view(cast(GetProcessingPlan, reader).execute(plan_id, context))
