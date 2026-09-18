"""Authorized v3 source registry endpoints for polymorphic Layer 1 sources."""

from __future__ import annotations

from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.queries import GetSourceV3, ListSourcesV3
from data_platform.layer1.application.use_cases.register_source import RegisterSource
from data_platform.layer1.application.use_cases.update_source import (
    UpdateDiscoveryScope,
    UpdateSourceConfiguration,
)
from data_platform.layer1.contracts.v3.common import V3ErrorEnvelope
from data_platform.layer1.contracts.v3.sources import (
    ConfigurationUpdate,
    ScopeUpdate,
    SourceCreate,
    SourceDetailV3,
    SourceSummaryV3,
)
from data_platform.layer1.domain.source import SourceType
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(prefix="/sources", tags=["Sources v3"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V3ErrorEnvelope}


@router.post(
    "",
    operation_id="registerSourceV3",
    response_model=SourceDetailV3,
    status_code=201,
    responses={409: _ERROR_RESPONSE, 422: _ERROR_RESPONSE},
)
def register_source_v3(
    body: SourceCreate,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetailV3:
    registration = cast(RegisterSource, request.app.state.register_source_v3).execute(body, context)
    return SourceDetailV3.from_domain(
        registration.source, registration.configuration, registration.scope
    )


@router.get("", operation_id="listSourcesV3", response_model=tuple[SourceSummaryV3, ...])
def list_sources_v3(
    request: Request,
    source_type: Annotated[
        Literal["POSTGRESQL", "PDF_COLLECTION", "REST_API", "MCP"] | None, Query()
    ] = None,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[SourceSummaryV3, ...]:
    query = cast(ListSourcesV3, request.app.state.list_sources_v3)
    return query.execute(
        context,
        source_type=SourceType(source_type) if source_type is not None else None,
    )


@router.get(
    "/{source_id}",
    operation_id="getSourceV3",
    response_model=SourceDetailV3,
    responses={404: _ERROR_RESPONSE},
)
def get_source_v3(
    source_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetailV3:
    return cast(GetSourceV3, request.app.state.get_source_v3).execute(source_id, context)


@router.put(
    "/{source_id}/configuration",
    operation_id="createSourceConfigurationVersionV3",
    response_model=SourceDetailV3,
    status_code=201,
    responses={404: _ERROR_RESPONSE, 409: _ERROR_RESPONSE, 422: _ERROR_RESPONSE},
)
def update_source_configuration_v3(
    source_id: UUID,
    body: ConfigurationUpdate,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetailV3:
    result = cast(
        UpdateSourceConfiguration, request.app.state.update_source_configuration_v3
    ).execute(source_id, body.configuration, context)
    return SourceDetailV3.from_domain(result.source, result.configuration, result.scope)


@router.put(
    "/{source_id}/scope",
    operation_id="createSourceScopeVersionV3",
    response_model=SourceDetailV3,
    status_code=201,
    responses={404: _ERROR_RESPONSE, 422: _ERROR_RESPONSE},
)
def update_source_scope_v3(
    source_id: UUID,
    body: ScopeUpdate,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetailV3:
    result = cast(UpdateDiscoveryScope, request.app.state.update_discovery_scope_v3).execute(
        source_id, body.scope, context
    )
    return SourceDetailV3.from_domain(result.source, result.configuration, result.scope)
