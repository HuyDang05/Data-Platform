from fastapi import FastAPI

from data_platform.layer5.management_gateway.api import create_layer2_quality_v2_router


def test_management_v2_openapi_is_additive_and_exposes_strict_m08_operations() -> None:
    app = FastAPI()
    app.include_router(create_layer2_quality_v2_router())
    paths = app.openapi()["paths"]
    expected = {
        "/api/management/v2/layer2/session",
        "/api/management/v2/layer2/review-tasks",
        "/api/management/v2/layer2/review-tasks/{task_id}",
        "/api/management/v2/layer2/review-tasks/{task_id}/evidence-preview",
        "/api/management/v2/layer2/review-tasks/{task_id}/claim",
        "/api/management/v2/layer2/review-tasks/{task_id}/renew",
        "/api/management/v2/layer2/review-tasks/{task_id}/release",
        "/api/management/v2/layer2/review-tasks/{task_id}/decisions",
        "/api/management/v2/layer2/quality-reports/{report_id}",
        "/api/management/v2/layer2/review-effects/{outcome_id}",
        "/api/management/v2/layer2/manifests/{manifest_id}",
        "/api/management/v2/layer2/manifests/{manifest_id}/revoke",
        "/api/management/v2/layer2/publication-intents/{publication_key}/reconcile",
    }
    assert expected <= set(paths)
    assert not any(path.startswith("/api/management/v1") for path in paths)


def test_decision_and_reconcile_are_acknowledged_not_reported_as_applied() -> None:
    app = FastAPI()
    app.include_router(create_layer2_quality_v2_router())
    schema = app.openapi()["paths"]
    decision = schema["/api/management/v2/layer2/review-tasks/{task_id}/decisions"]["post"]
    reconcile = schema["/api/management/v2/layer2/publication-intents/{publication_key}/reconcile"][
        "post"
    ]
    assert "202" in decision["responses"]
    assert "202" in reconcile["responses"]
