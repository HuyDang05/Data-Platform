"""Configuration version and publication routes."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response

from data_platform.layer1_integration.m01_source_registry.api.dependencies import (
    access_context,
    command_metadata,
)
from data_platform.layer1_integration.m01_source_registry.api.schemas import (
    CreateConfigVersionRequest,
    to_configuration_input,
)
from data_platform.layer1_integration.m01_source_registry.api.source_routes import _result_response
from data_platform.layer1_integration.m01_source_registry.application.commands.create_config_version import (
    CreateConfigVersionInput,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.publish_config_version import (
    PublishConfigVersionInput,
)
from data_platform.layer1_integration.m01_source_registry.application.models import AccessContext

router = APIRouter(prefix="/api/v1/sources", tags=["Source Registry"])


@router.post("/{source_id}/config-versions", status_code=201)
def create_config_version(
    source_id: UUID,
    payload: CreateConfigVersionRequest,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    if_match: Annotated[str, Header(alias="If-Match")],
) -> Response:
    container = request.app.state.source_registry
    result = container.create_config_version.execute(
        CreateConfigVersionInput(
            source_id,
            to_configuration_input(
                source_type=payload.source_type,
                endpoint=payload.endpoint,
                scope=payload.scope,
                credential_ref_id=payload.credential_ref_id,
                tls_profile_ref=payload.tls_profile_ref,
            ),
            payload.change_summary,
        ),
        command_metadata(
            context,
            idempotency_key=idempotency_key,
            occurred_at=container.clock.now(),
            if_match=if_match,
        ),
    )
    return _result_response(result)


@router.get("/{source_id}/config-versions")
def list_config_versions(
    source_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
) -> list[dict[str, object]]:
    return list(request.app.state.source_registry.get_config_history.execute(source_id, context))


@router.get("/{source_id}/config-versions/{version_no}")
def get_config_version(
    source_id: UUID,
    version_no: int,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
) -> dict[str, object]:
    history = request.app.state.source_registry.get_config_history.execute(source_id, context)
    for item in history:
        if item["version_no"] == version_no:
            return dict(item)
    from data_platform.layer1_integration.m01_source_registry.domain.errors import (
        SourceRegistryError,
    )

    raise SourceRegistryError("L1-CONFIG-NOT-FOUND", "config version was not found", status=404)


@router.post("/{source_id}/config-versions/{version_no}/actions/publish")
def publish_config_version(
    source_id: UUID,
    version_no: int,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    if_match: Annotated[str, Header(alias="If-Match")],
) -> Response:
    container = request.app.state.source_registry
    result = container.publish_config_version.execute(
        PublishConfigVersionInput(source_id, version_no),
        command_metadata(
            context,
            idempotency_key=idempotency_key,
            occurred_at=container.clock.now(),
            if_match=if_match,
        ),
    )
    return _result_response(result)
