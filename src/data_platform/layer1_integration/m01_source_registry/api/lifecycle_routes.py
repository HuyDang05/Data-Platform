"""Disable, archive confirmation, archive and audit routes."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response

from data_platform.layer1_integration.m01_source_registry.api.dependencies import (
    access_context,
    command_metadata,
)
from data_platform.layer1_integration.m01_source_registry.api.schemas import (
    ArchiveSourceRequest,
    DisableSourceRequest,
)
from data_platform.layer1_integration.m01_source_registry.api.source_routes import _result_response
from data_platform.layer1_integration.m01_source_registry.application.commands.archive_source import (
    ArchiveSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.create_archive_confirmation import (
    CreateArchiveConfirmationInput,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.disable_source import (
    DisableSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.application.models import AccessContext

router = APIRouter(prefix="/api/v1/sources", tags=["Source Registry"])


@router.post("/{source_id}/actions/disable", status_code=202)
def disable_source(
    source_id: UUID,
    payload: DisableSourceRequest,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> Response:
    container = request.app.state.source_registry
    result = container.disable_source.execute(
        DisableSourceInput(source_id, payload.reason),
        command_metadata(
            context,
            idempotency_key=idempotency_key,
            occurred_at=container.clock.now(),
        ),
    )
    return _result_response(result)


@router.post("/{source_id}/archive-confirmations", status_code=201)
def create_archive_confirmation(
    source_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
) -> Response:
    container = request.app.state.source_registry
    result = container.create_archive_confirmation.execute(
        CreateArchiveConfirmationInput(source_id),
        command_metadata(
            context,
            idempotency_key=f"archive-confirmation-{context.request_id}",
            occurred_at=container.clock.now(),
        ),
    )
    return _result_response(result)


@router.post("/{source_id}/actions/archive")
def archive_source(
    source_id: UUID,
    payload: ArchiveSourceRequest,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> Response:
    container = request.app.state.source_registry
    result = container.archive_source.execute(
        ArchiveSourceInput(source_id, payload.confirmation_token),
        command_metadata(
            context,
            idempotency_key=idempotency_key,
            occurred_at=container.clock.now(),
        ),
    )
    return _result_response(result)


@router.get("/{source_id}/audit-events")
def list_audit_events(
    source_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(access_context)],
) -> list[dict[str, object]]:
    items = request.app.state.source_registry.get_audit_history.execute(source_id, context)
    return [asdict(item) for item in items]
