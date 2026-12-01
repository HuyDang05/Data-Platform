"""Source registration, metadata, detail and list routes."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import JSONResponse

from data_platform.layer1_integration.m01_source_registry.api.dependencies import (
    access_context,
    command_metadata,
)
from data_platform.layer1_integration.m01_source_registry.api.schemas import (
    RegisterSourceRequest,
    UpdateSourceRequest,
    to_configuration_input,
)
from data_platform.layer1_integration.m01_source_registry.application.commands._support import (
    projection_body,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.update_source import (
    UpdateSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.application.models import (
    AccessContext,
    CommandResult,
    RegisterSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.application.projections import (
    SourceFilter,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    ObservedHealth,
    SourceLifecycle,
    SourceType,
)
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    DisplayName,
    OwnerId,
    SourceKey,
)

router = APIRouter(prefix="/api/v1/sources", tags=["Source Registry"])


def _result_response(result: CommandResult) -> JSONResponse:
    headers: dict[str, str] = {}
    if result.etag:
        headers["ETag"] = result.etag
    if result.location:
        headers["Location"] = result.location
    return JSONResponse(status_code=result.status_code, content=result.body, headers=headers)


@router.post("", status_code=201)
def register_source(
    payload: RegisterSourceRequest,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> Response:
    container = request.app.state.source_registry
    command = RegisterSourceInput(
        source_key=SourceKey.parse(payload.source_key),
        display_name=DisplayName.parse(payload.display_name),
        configuration=to_configuration_input(
            source_type=payload.source_type,
            endpoint=payload.endpoint,
            scope=payload.scope,
            credential_ref_id=payload.credential_ref_id,
            tls_profile_ref=payload.tls_profile_ref,
        ),
        technical_owner_id=OwnerId(payload.technical_owner_id),
        business_owner_id=OwnerId(payload.business_owner_id) if payload.business_owner_id else None,
    )
    result = container.register_source.execute(
        command,
        command_metadata(
            context, idempotency_key=idempotency_key, occurred_at=container.clock.now()
        ),
    )
    return _result_response(result)


@router.get("")
def list_sources(
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
    source_type: SourceType | None = None,
    lifecycle: SourceLifecycle | None = None,
    observed_health: ObservedHealth | None = None,
    owner_id: str | None = None,
    display_name: str | None = None,
    cursor: str | None = None,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, object]:
    container = request.app.state.source_registry
    page = container.list_sources.execute(
        SourceFilter(
            organization_id=context.organization_id,
            source_type=source_type,
            lifecycle=lifecycle,
            observed_health=observed_health,
            owner_id=owner_id,
            display_name=display_name,
            cursor=cursor,
            page_size=page_size,
        ),
        context,
    )
    return {
        "items": [projection_body(item) for item in page.items],
        "next_cursor": page.next_cursor,
    }


@router.get("/{source_id}")
def get_source(
    source_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
    response: Response,
) -> dict[str, object]:
    projection = request.app.state.source_registry.get_source.execute(source_id, context)
    response.headers["ETag"] = projection.etag
    return projection_body(projection)


@router.patch("/{source_id}")
def update_source(
    source_id: UUID,
    payload: UpdateSourceRequest,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
    if_match: Annotated[str, Header(alias="If-Match")],
) -> Response:
    container = request.app.state.source_registry
    result = container.update_source.execute(
        UpdateSourceInput(
            source_id=source_id,
            display_name=DisplayName.parse(payload.display_name) if payload.display_name else None,
            technical_owner_id=(
                OwnerId(payload.technical_owner_id) if payload.technical_owner_id else None
            ),
            business_owner_id=(
                OwnerId(payload.business_owner_id) if payload.business_owner_id else None
            ),
            change_business_owner="business_owner_id" in payload.model_fields_set,
        ),
        command_metadata(
            context,
            idempotency_key=f"metadata-{context.request_id}",
            occurred_at=container.clock.now(),
            if_match=if_match,
        ),
    )
    return _result_response(result)
