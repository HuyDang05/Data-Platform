"""Stable Layer 1 v3 route root, mounted beside frozen v1 and v2 surfaces."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v3.assets import router as assets_router
from data_platform.layer1.api.v3.operations import router as operations_router
from data_platform.layer1.api.v3.sources import router as sources_router

router = APIRouter(prefix="/api/v3", tags=["Layer 1 v3"])
router.include_router(sources_router)
router.include_router(operations_router)
router.include_router(assets_router)


def mount_layer1_v3_routes(app: FastAPI) -> None:
    """Mount the v3 surface independently of the frozen v1 and v2 routers."""
    app.include_router(router)
    app.openapi_schema = None
