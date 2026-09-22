"""Stable Layer 1 v6 route root, mounted beside frozen v1-v5 surfaces."""

from fastapi import APIRouter, FastAPI

from data_platform.layer1.api.v6.review import router as review_router

router = APIRouter(prefix="/api/v6", tags=["Layer 1 v6"])
router.include_router(review_router)


def mount_layer1_v6_routes(
    app: FastAPI,
    *,
    ingest_review_task: object | None = None,
    list_review_queue: object | None = None,
    claim_review_task: object | None = None,
    reassign_review_task: object | None = None,
    get_decision_package: object | None = None,
    submit_review_decision: object | None = None,
) -> None:
    """Mount the v6 surface independently of frozen v1-v5 routers."""
    if ingest_review_task is not None:
        app.state.ingest_review_task = ingest_review_task
    if list_review_queue is not None:
        app.state.list_review_queue = list_review_queue
    if claim_review_task is not None:
        app.state.claim_review_task = claim_review_task
    if reassign_review_task is not None:
        app.state.reassign_review_task = reassign_review_task
    if get_decision_package is not None:
        app.state.get_decision_package = get_decision_package
    if submit_review_decision is not None:
        app.state.submit_review_decision = submit_review_decision
    app.include_router(router)
    app.openapi_schema = None
