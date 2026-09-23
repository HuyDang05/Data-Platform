"""Stable Layer 1 v7 route root, mounted beside frozen v1-v6 surfaces."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v7.publication import router as publication_router

router = APIRouter(prefix="/api/v7", tags=["Layer 1 v7"])
router.include_router(publication_router)


def mount_layer1_v7_routes(app: FastAPI) -> None:
    """Mount the v7 surface independently of frozen v1-v6 routers."""
    app.include_router(router)
    app.openapi_schema = None
