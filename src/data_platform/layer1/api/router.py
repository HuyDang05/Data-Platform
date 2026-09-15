"""Authorized HTTP adapter for the Layer 1 source registry."""

from __future__ import annotations

import hmac
from typing import Annotated, Any, Literal, Protocol, cast
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, Header, Request, Response, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from data_platform.layer1.application.use_cases.queries import (
    GetDataAsset,
    GetOperationRun,
    GetSource,
    ListAssetVersions,
    ListDataAssets,
    ListSources,
    operation_run_contract,
    source_detail,
)
from data_platform.layer1.application.use_cases.register_source import RegisterSource
from data_platform.layer1.application.use_cases.start_operation import (
    StartConnectionTest,
    StartDiscovery,
)
from data_platform.layer1.application.use_cases.update_source import (
    UpdateDiscoveryScope,
    UpdateSourceConfiguration,
)
from data_platform.layer1.contracts.assets import AssetDetail, AssetSummary, MetadataVersion
from data_platform.layer1.contracts.operations import OperationRun
from data_platform.layer1.contracts.sources import (
    DiscoveryScopeInput,
    SourceConfigurationInput,
    SourceCreate,
    SourceDetail,
    SourceSummary,
)
from data_platform.layer1.domain.scope import DiscoveryScope
from data_platform.layer1.domain.source import SourceConfiguration
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.contracts.errors import ErrorEnvelope
from data_platform.shared.kernel.errors import PlatformError


class SecretValue(Protocol):
    def get_secret_value(self) -> str: ...


class Layer1AccessConfiguration(Protocol):
    @property
    def environment_id(self) -> str: ...

    @property
    def tenant_id(self) -> str: ...

    def development_token(self) -> SecretValue: ...


bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="LocalBearer",
    bearerFormat="opaque-local-token",
)

router = APIRouter(prefix="/api/v1/sources", tags=["Sources"])
operation_router = APIRouter(prefix="/api/v1/operation-runs", tags=["Operations"])
asset_router = APIRouter(prefix="/api/v1/assets", tags=["Assets"])

_ERROR_RESPONSE: dict[str, Any] = {"model": ErrorEnvelope}


def require_layer1_access(
    request: Request,
    environment_id: Annotated[
        str | None,
        Header(
            alias="X-Environment-ID",
            min_length=3,
            max_length=64,
            pattern=r"^[a-z0-9][a-z0-9-]*$",
        ),
    ] = None,
    tenant_id: Annotated[
        str | None,
        Header(
            alias="X-Tenant-ID",
            min_length=3,
            max_length=64,
            pattern=r"^[a-z0-9][a-z0-9-]*$",
        ),
    ] = None,
    correlation_header: Annotated[UUID | None, Header(alias="X-Correlation-ID")] = None,
    authorization: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_scheme)] = None,
) -> AccessContext:
    """Authorize the configured local tenant without trusting request body identity."""
    del correlation_header
    settings = cast(Layer1AccessConfiguration, request.app.state.settings)
    if authorization is None or authorization.scheme.lower() != "bearer":
        raise PlatformError(
            code="AUTHENTICATION_REQUIRED", message="A valid local bearer token is required"
        )
    expected = settings.development_token().get_secret_value()
    if not hmac.compare_digest(authorization.credentials.encode(), expected.encode()):
        raise PlatformError(
            code="AUTHENTICATION_REQUIRED", message="A valid local bearer token is required"
        )
    valid_scope = (
        environment_id == settings.environment_id
        and tenant_id == settings.tenant_id
        and environment_id is not None
        and tenant_id is not None
    )
    if not valid_scope:
        if request.method == "GET":
            raise PlatformError(code="NOT_FOUND", message="Resource not found")
        raise PlatformError(
            code="ACCESS_DENIED", message="Request context is outside the local environment"
        )
    return AccessContext(
        environment_id=cast(str, environment_id),
        tenant_id=cast(str, tenant_id),
        actor_id="local-developer",
        correlation_id=request.state.correlation_id,
    )


@router.post(
    "",
    operation_id="registerPostgresqlSource",
    response_model=SourceDetail,
    status_code=201,
    responses={409: _ERROR_RESPONSE, 422: _ERROR_RESPONSE},
)
def register_postgresql_source(
    body: SourceCreate,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetail:
    register = cast(RegisterSource, request.app.state.register_source)
    result = register.execute(body, context)
    return source_detail(
        result.source,
        result.configuration,
        result.scope,
    )


@router.get(
    "",
    operation_id="listSources",
    response_model=tuple[SourceSummary, ...],
)
def list_postgresql_sources(
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[SourceSummary, ...]:
    query = cast(ListSources, request.app.state.list_sources)
    return query.execute(context)


@router.get(
    "/{source_id}",
    operation_id="getSource",
    response_model=SourceDetail,
    responses={404: _ERROR_RESPONSE},
)
def get_postgresql_source(
    source_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetail:
    query = cast(GetSource, request.app.state.get_source)
    return query.execute(source_id, context)


@router.put(
    "/{source_id}/configuration",
    operation_id="createSourceConfigurationVersion",
    response_model=SourceDetail,
    status_code=201,
    responses={404: _ERROR_RESPONSE, 409: _ERROR_RESPONSE, 422: _ERROR_RESPONSE},
)
def create_source_configuration_version(
    source_id: UUID,
    body: SourceConfigurationInput,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetail:
    update = cast(UpdateSourceConfiguration, request.app.state.update_source_configuration)
    result = update.execute(source_id, body, context)
    return source_detail(
        result.source,
        result.configuration,
        result.scope,
    )


@router.put(
    "/{source_id}/scope",
    operation_id="createSourceScopeVersion",
    response_model=SourceDetail,
    status_code=201,
    responses={404: _ERROR_RESPONSE, 422: _ERROR_RESPONSE},
)
def create_source_scope_version(
    source_id: UUID,
    body: DiscoveryScopeInput,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> SourceDetail:
    update = cast(UpdateDiscoveryScope, request.app.state.update_discovery_scope)
    result = update.execute(source_id, body, context)
    return source_detail(
        result.source,
        result.configuration,
        result.scope,
    )


@router.post(
    "/{source_id}/connection-tests",
    operation_id="startConnectionTest",
    response_model=OperationRun,
    status_code=202,
    responses={200: {"model": OperationRun}, 404: _ERROR_RESPONSE, 409: _ERROR_RESPONSE},
)
def start_connection_test(
    source_id: UUID,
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
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRun:
    start = cast(StartConnectionTest, request.app.state.start_connection_test)
    result = start.execute(source_id, idempotency_key=idempotency_key, context=context)
    response.status_code = 202 if result.created else 200
    return operation_run_contract(result.run)


@router.post(
    "/{source_id}/discoveries",
    operation_id="startDiscovery",
    response_model=OperationRun,
    status_code=202,
    responses={200: {"model": OperationRun}, 404: _ERROR_RESPONSE, 409: _ERROR_RESPONSE},
)
def start_discovery(
    source_id: UUID,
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
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRun:
    start = cast(StartDiscovery, request.app.state.start_discovery)
    result = start.execute(source_id, idempotency_key=idempotency_key, context=context)
    response.status_code = 202 if result.created else 200
    return operation_run_contract(result.run)


@operation_router.get(
    "/{run_id}",
    operation_id="getOperationRun",
    response_model=OperationRun,
    responses={404: _ERROR_RESPONSE},
)
def get_operation_run(
    run_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRun:
    query = cast(GetOperationRun, request.app.state.get_operation_run)
    return query.execute(run_id, context)


@asset_router.get(
    "",
    operation_id="listDataAssets",
    response_model=tuple[AssetSummary, ...],
)
def list_data_assets(
    request: Request,
    source_id: UUID | None = None,
    asset_type: Literal["TABLE", "VIEW"] | None = None,
    observation_status: Literal["ACTIVE", "NOT_OBSERVED"] | None = None,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[AssetSummary, ...]:
    query = cast(ListDataAssets, request.app.state.list_assets)
    return query.execute(
        context,
        source_id=source_id,
        asset_type=asset_type,
        observation_status=observation_status,
    )


@asset_router.get(
    "/{asset_id}",
    operation_id="getDataAsset",
    response_model=AssetDetail,
    responses={404: _ERROR_RESPONSE},
)
def get_data_asset(
    asset_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> AssetDetail:
    query = cast(GetDataAsset, request.app.state.get_asset)
    return query.execute(asset_id, context)


@asset_router.get(
    "/{asset_id}/versions",
    operation_id="listAssetVersions",
    response_model=tuple[MetadataVersion, ...],
    responses={404: _ERROR_RESPONSE},
)
def list_asset_versions(
    asset_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[MetadataVersion, ...]:
    query = cast(ListAssetVersions, request.app.state.list_asset_versions)
    return query.execute(asset_id, context)


def mount_source_registry_routes(
    app: FastAPI,
    *,
    register_source: RegisterSource,
    list_sources: ListSources,
    get_source: GetSource,
    update_source_configuration: UpdateSourceConfiguration | None = None,
    start_connection_test: StartConnectionTest | None = None,
    update_discovery_scope: UpdateDiscoveryScope | None = None,
    start_discovery: StartDiscovery | None = None,
    get_operation_run: GetOperationRun | None = None,
    list_assets: ListDataAssets | None = None,
    get_asset: GetDataAsset | None = None,
    list_asset_versions: ListAssetVersions | None = None,
) -> None:
    """Mount source registry operations at the composition boundary."""
    app.state.register_source = register_source
    app.state.list_sources = list_sources
    app.state.get_source = get_source
    app.state.update_source_configuration = update_source_configuration
    app.state.start_connection_test = start_connection_test
    app.state.update_discovery_scope = update_discovery_scope
    app.state.start_discovery = start_discovery
    app.state.get_operation_run = get_operation_run
    app.state.list_assets = list_assets
    app.state.get_asset = get_asset
    app.state.list_asset_versions = list_asset_versions
    app.include_router(router)
    app.include_router(operation_router)
    app.include_router(asset_router)
    app.openapi_schema = None
