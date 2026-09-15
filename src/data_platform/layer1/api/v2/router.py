"""Stable Layer 1 v2 route root, populated by F002 user-story phases."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v2.sources import router as sources_router
from data_platform.layer1.application.use_cases.queries import GetSourceV2, ListSourcesV2
from data_platform.layer1.application.use_cases.register_source import RegisterSource
from data_platform.layer1.application.use_cases.update_source import (
    UpdateDiscoveryScope,
    UpdateSourceConfiguration,
)

router = APIRouter(prefix="/api/v2", tags=["Layer 1 v2"])
router.include_router(sources_router)


def mount_layer1_v2_routes(
    app: FastAPI,
    *,
    register_source: RegisterSource,
    list_sources: ListSourcesV2,
    get_source: GetSourceV2,
    update_source_configuration: UpdateSourceConfiguration,
    update_discovery_scope: UpdateDiscoveryScope,
) -> None:
    """Mount the v2 surface independently of the frozen v1 routers."""
    app.state.register_source_v2 = register_source
    app.state.list_sources_v2 = list_sources
    app.state.get_source_v2 = get_source
    app.state.update_source_configuration_v2 = update_source_configuration
    app.state.update_discovery_scope_v2 = update_discovery_scope
    app.include_router(router)
    app.openapi_schema = None
