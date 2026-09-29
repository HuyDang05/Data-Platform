"""Stable Layer 2 v1 route root, mounted beside Layer 1 /api/v1 sources."""

from fastapi import APIRouter, FastAPI

from data_platform.layer2.api.v1.runs import router as runs_router

router = APIRouter(prefix="/api/v1/layer2", tags=["Layer 2 v1"])
router.include_router(runs_router)


def mount_layer2_v1_routes(
    app: FastAPI,
    *,
    intake_store: object | None = None,
    readers: object | None = None,
    get_run: object | None = None,
    get_quality_report: object | None = None,
) -> None:
    if intake_store is not None:
        app.state.layer2_intake_store = intake_store
    if readers is not None:
        app.state.layer2_readers = readers
    if get_run is not None:
        app.state.get_layer2_run = get_run
    if get_quality_report is not None:
        app.state.get_layer2_quality_report = get_quality_report
    app.include_router(router)
    app.openapi_schema = None
