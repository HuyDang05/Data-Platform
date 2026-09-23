"""Stable Layer 1 v7 route root, mounted beside frozen v1-v6 surfaces."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v7.publication import router as publication_router

router = APIRouter(prefix="/api/v7", tags=["Layer 1 v7"])
router.include_router(publication_router)


def mount_layer1_v7_routes(
    app: FastAPI,
    *,
    enqueue_publication: object | None = None,
    get_publication: object | None = None,
    get_processing_plan: object | None = None,
    retry_publication: object | None = None,
) -> None:
    """Mount the v7 surface independently of frozen v1-v6 routers."""
    if enqueue_publication is not None:
        app.state.enqueue_publication = enqueue_publication
    if get_publication is not None:
        app.state.get_publication = get_publication
    if get_processing_plan is not None:
        app.state.get_processing_plan = get_processing_plan
    if retry_publication is not None:
        app.state.retry_publication = retry_publication
    app.include_router(router)
    app.openapi_schema = None
