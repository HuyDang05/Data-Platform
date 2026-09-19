"""Stable Layer 1 v4 route root, mounted beside frozen v1-v3 surfaces."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v4.context import router as context_router
from data_platform.layer1.api.v4.index import router as index_router

router = APIRouter(prefix="/api/v4", tags=["Layer 1 v4"])
router.include_router(index_router)
router.include_router(context_router)


def mount_layer1_v4_routes(app: FastAPI) -> None:
    """Mount the v4 surface independently of frozen v1, v2, and v3 routers."""
    app.include_router(router)
    app.openapi_schema = None
