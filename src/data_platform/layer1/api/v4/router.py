"""Stable Layer 1 v4 route root, mounted beside frozen v1-v3 surfaces."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v4.context import router as context_router
from data_platform.layer1.api.v4.index import router as index_router

router = APIRouter(prefix="/api/v4", tags=["Layer 1 v4"])
router.include_router(index_router)
router.include_router(context_router)


def mount_layer1_v4_routes(
    app: FastAPI,
    *,
    start_index_document: object | None = None,
    get_index_run: object | None = None,
    get_document_index_state: object | None = None,
    retrieve_context: object | None = None,
    get_context_package: object | None = None,
) -> None:
    """Mount the v4 surface independently of frozen v1, v2, and v3 routers."""
    if start_index_document is not None:
        app.state.start_index_document = start_index_document
    if get_index_run is not None:
        app.state.get_index_run_v4 = get_index_run
    if get_document_index_state is not None:
        app.state.get_document_index_state_v4 = get_document_index_state
    if retrieve_context is not None:
        app.state.retrieve_context = retrieve_context
    if get_context_package is not None:
        app.state.get_context_package = get_context_package
    app.include_router(router)
    app.openapi_schema = None
