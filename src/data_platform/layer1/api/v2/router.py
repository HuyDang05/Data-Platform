"""Stable Layer 1 v2 route root, populated by F002 user-story phases."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v2.assets import router as assets_router
from data_platform.layer1.api.v2.operations import router as operations_router
from data_platform.layer1.api.v2.sources import router as sources_router
from data_platform.layer1.application.use_cases.queries import (
    GetDataAssetV2,
    GetOperationRunV2,
    GetSourceV2,
    ListAssetIssuesV2,
    ListAssetVersionsV2,
    ListDataAssetsV2,
    ListSourcesV2,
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

router = APIRouter(prefix="/api/v2", tags=["Layer 1 v2"])
router.include_router(sources_router)
router.include_router(operations_router)
router.include_router(assets_router)


def mount_layer1_v2_routes(
    app: FastAPI,
    *,
    register_source: RegisterSource,
    list_sources: ListSourcesV2,
    get_source: GetSourceV2,
    update_source_configuration: UpdateSourceConfiguration,
    update_discovery_scope: UpdateDiscoveryScope,
    start_connection_test: StartConnectionTest | None = None,
    get_operation_run: GetOperationRunV2 | None = None,
    start_discovery: StartDiscovery | None = None,
    list_assets: ListDataAssetsV2 | None = None,
    get_asset: GetDataAssetV2 | None = None,
    list_asset_versions: ListAssetVersionsV2 | None = None,
    list_asset_issues: ListAssetIssuesV2 | None = None,
) -> None:
    """Mount the v2 surface independently of the frozen v1 routers."""
    app.state.register_source_v2 = register_source
    app.state.list_sources_v2 = list_sources
    app.state.get_source_v2 = get_source
    app.state.update_source_configuration_v2 = update_source_configuration
    app.state.update_discovery_scope_v2 = update_discovery_scope
    if start_connection_test is not None:
        app.state.start_connection_test_v2 = start_connection_test
    if get_operation_run is not None:
        app.state.get_operation_run_v2 = get_operation_run
    if start_discovery is not None:
        app.state.start_discovery_v2 = start_discovery
    if list_assets is not None:
        app.state.list_assets_v2 = list_assets
    if get_asset is not None:
        app.state.get_asset_v2 = get_asset
    if list_asset_versions is not None:
        app.state.list_asset_versions_v2 = list_asset_versions
    if list_asset_issues is not None:
        app.state.list_asset_issues_v2 = list_asset_issues
    app.include_router(router)
    app.openapi_schema = None
