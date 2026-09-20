"""Stable Layer 1 v5 route root, mounted beside frozen v1-v4 surfaces."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v5.classification import router as classification_router

router = APIRouter(prefix="/api/v5", tags=["Layer 1 v5"])
router.include_router(classification_router)


def mount_layer1_v5_routes(
    app: FastAPI,
    *,
    start_classification: object | None = None,
    get_classification_run: object | None = None,
    get_classification_proposal: object | None = None,
    cancel_classification: object | None = None,
) -> None:
    """Mount the v5 surface independently of frozen v1-v4 routers."""
    if start_classification is not None:
        app.state.start_classification = start_classification
    if get_classification_run is not None:
        app.state.get_classification_run_v5 = get_classification_run
    if get_classification_proposal is not None:
        app.state.get_classification_proposal_v5 = get_classification_proposal
    if cancel_classification is not None:
        app.state.cancel_classification_v5 = cancel_classification
    app.include_router(router)
    app.openapi_schema = None
