"""Stable Layer 1 v3 route root, mounted beside frozen v1 and v2 surfaces."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v3.assets import router as assets_router
from data_platform.layer1.api.v3.operations import router as operations_router
from data_platform.layer1.api.v3.sources import router as sources_router
from data_platform.layer1.application.use_cases.cancel_operation import CancelOperation
from data_platform.layer1.application.use_cases.queries import (
    CompareAssetVersionsV3,
    GetDataAssetV3,
    GetOperationRunV3,
    GetSourceV3,
    ListAssetIssuesV3,
    ListAssetVersionsV3,
    ListDataAssetsV3,
    ListSourcesV3,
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

router = APIRouter(prefix="/api/v3", tags=["Layer 1 v3"])
router.include_router(sources_router)
router.include_router(operations_router)
router.include_router(assets_router)


def mount_layer1_v3_routes(
    app: FastAPI,
    *,
    register_source: RegisterSource | None = None,
    list_sources: ListSourcesV3 | None = None,
    get_source: GetSourceV3 | None = None,
    update_source_configuration: UpdateSourceConfiguration | None = None,
    update_discovery_scope: UpdateDiscoveryScope | None = None,
    start_connection_test: StartConnectionTest | None = None,
    get_operation_run: GetOperationRunV3 | None = None,
    start_discovery: StartDiscovery | None = None,
    cancel_operation: CancelOperation | None = None,
    list_assets: ListDataAssetsV3 | None = None,
    get_asset: GetDataAssetV3 | None = None,
    list_asset_versions: ListAssetVersionsV3 | None = None,
    compare_asset_versions: CompareAssetVersionsV3 | None = None,
    list_asset_issues: ListAssetIssuesV3 | None = None,
) -> None:
    """Mount the v3 surface independently of the frozen v1 and v2 routers."""
    if register_source is not None:
        app.state.register_source_v3 = register_source
    if list_sources is not None:
        app.state.list_sources_v3 = list_sources
    if get_source is not None:
        app.state.get_source_v3 = get_source
    if update_source_configuration is not None:
        app.state.update_source_configuration_v3 = update_source_configuration
    if update_discovery_scope is not None:
        app.state.update_discovery_scope_v3 = update_discovery_scope
    if start_connection_test is not None:
        app.state.start_connection_test_v3 = start_connection_test
    if get_operation_run is not None:
        app.state.get_operation_run_v3 = get_operation_run
    if start_discovery is not None:
        app.state.start_discovery_v3 = start_discovery
    if cancel_operation is not None:
        app.state.cancel_operation_v3 = cancel_operation
    if list_assets is not None:
        app.state.list_assets_v3 = list_assets
    if get_asset is not None:
        app.state.get_asset_v3 = get_asset
    if list_asset_versions is not None:
        app.state.list_asset_versions_v3 = list_asset_versions
    if compare_asset_versions is not None:
        app.state.compare_asset_versions_v3 = compare_asset_versions
    if list_asset_issues is not None:
        app.state.list_asset_issues_v3 = list_asset_issues
    app.include_router(router)
    app.openapi_schema = None
