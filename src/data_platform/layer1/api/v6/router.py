"""Stable Layer 1 v6 route root, mounted beside frozen v1-v5 surfaces."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v6.review import router as review_router

router = APIRouter(prefix="/api/v6", tags=["Layer 1 v6"])
router.include_router(review_router)


def mount_layer1_v6_routes(app: FastAPI) -> None:
    """Mount the v6 surface independently of frozen v1-v5 routers."""
    app.include_router(router)
    app.openapi_schema = None
