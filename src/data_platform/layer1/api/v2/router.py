"""Stable Layer 1 v2 route root, populated by F002 user-story phases."""

from fastapi import APIRouter, FastAPI

router = APIRouter(prefix="/api/v2", tags=["Layer 1 v2"])


def mount_layer1_v2_routes(app: FastAPI) -> None:
    """Mount the v2 surface independently of the frozen v1 routers."""
    app.include_router(router)
    app.openapi_schema = None
