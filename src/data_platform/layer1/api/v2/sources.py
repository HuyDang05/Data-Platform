"""Authorized v2 source registry endpoints for polymorphic Layer 1 sources."""

from __future__ import annotations

from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.queries import GetSourceV2, ListSourcesV2
from data_platform.layer1.application.use_cases.register_source import RegisterSource
from data_platform.layer1.application.use_cases.update_source import (
    UpdateDiscoveryScope,
    UpdateSourceConfiguration,
)
from data_platform.layer1.contracts.v2.common import V2ErrorEnvelope
from data_platform.layer1.contracts.v2.sources import (
    DiscoveryScopeUpdate,
    SourceConfigurationUpdate,
    SourceCreate,
    SourceDetailV2,
    SourceSummaryV2,
)
from data_platform.layer1.domain.source import SourceType
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(prefix="/sources", tags=["Sources v2"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V2ErrorEnvelope}


@router.post(
    "",
    operation_id="registerSourceV2",
    response_model=SourceDetailV2,
    status_code=201,
    responses={409: _ERROR_RESPONSE, 422: _ERROR_RESPONSE},
)
def register_source_v2(
    body: SourceCreate,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetailV2:
    registration = cast(RegisterSource, request.app.state.register_source_v2).execute(body, context)
    return SourceDetailV2.from_domain(
        registration.source, registration.configuration, registration.scope
    )


@router.get("", operation_id="listSourcesV2", response_model=tuple[SourceSummaryV2, ...])
def list_sources_v2(
    request: Request,
    source_type: Annotated[Literal["POSTGRESQL", "PDF_COLLECTION"] | None, Query()] = None,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[SourceSummaryV2, ...]:
    query = cast(ListSourcesV2, request.app.state.list_sources_v2)
    return query.execute(
        context,
        source_type=SourceType(source_type) if source_type is not None else None,
    )


@router.get(
    "/{source_id}",
    operation_id="getSourceV2",
    response_model=SourceDetailV2,
    responses={404: _ERROR_RESPONSE},
)
def get_source_v2(
    source_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetailV2:
    return cast(GetSourceV2, request.app.state.get_source_v2).execute(source_id, context)


@router.put(
    "/{source_id}/configuration",
    operation_id="createSourceConfigurationVersionV2",
    response_model=SourceDetailV2,
    status_code=201,
    responses={404: _ERROR_RESPONSE, 409: _ERROR_RESPONSE, 422: _ERROR_RESPONSE},
)
def update_source_configuration_v2(
    source_id: UUID,
    body: SourceConfigurationUpdate,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetailV2:
    result = cast(
        UpdateSourceConfiguration, request.app.state.update_source_configuration_v2
    ).execute(source_id, body, context)
    return SourceDetailV2.from_domain(result.source, result.configuration, result.scope)


@router.put(
    "/{source_id}/scope",
    operation_id="createSourceScopeVersionV2",
    response_model=SourceDetailV2,
    status_code=201,
    responses={404: _ERROR_RESPONSE, 422: _ERROR_RESPONSE},
)
def update_source_scope_v2(
    source_id: UUID,
    body: DiscoveryScopeUpdate,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetailV2:
    result = cast(UpdateDiscoveryScope, request.app.state.update_discovery_scope_v2).execute(
        source_id, body, context
    )
    return SourceDetailV2.from_domain(result.source, result.configuration, result.scope)
