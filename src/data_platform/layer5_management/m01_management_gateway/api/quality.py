"""L2-M08 quality review routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Header, Query

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)

from .dependencies import Layer2Service, _actor


def register_quality_routes(router: APIRouter) -> None:
    @router.get("/layer2/quality-review/readiness")
    def quality_review_readiness(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_review_readiness(organization_id)

    @router.post("/layer2/quality-review/actions/start", status_code=202)
    def start_quality_review(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        if not idempotency_key.strip():
            raise GatewayUnavailable("IDEMPOTENCY_KEY_REQUIRED", "idempotency key is required", 422)
        raw_run_ids = payload.get("run_ids")
        if not isinstance(raw_run_ids, list) or not all(
            isinstance(item, str) for item in raw_run_ids
        ):
            raise GatewayUnavailable(
                "L2-M08-RUNS-REQUIRED", "run_ids must be a list of strings", 422
            )
        return service.start_quality_review(organization_id, tuple(raw_run_ids))

    @router.get("/layer2/quality-review/reports")
    def quality_reports(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_reports(organization_id)

    @router.get("/layer2/quality-review/reports/{report_id}")
    def quality_report(
        report_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_report(organization_id, report_id)

    @router.get("/layer2/quality-review/reports/{report_id}/documents/{asset_id}")
    def quality_document_results(
        report_id: str,
        asset_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_document_results(organization_id, report_id, asset_id)

    @router.get("/layer2/quality-review/manifests/{manifest_id}")
    def quality_manifest(
        manifest_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        entries_per_group: Annotated[int, Query(ge=1, le=500)] = 50,
    ) -> dict[str, Any]:
        return service.quality_manifest(
            organization_id, manifest_id, entries_per_group=entries_per_group
        )

    @router.get("/layer2/quality-review/review-items")
    def quality_review_items(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        state: Annotated[str | None, Query(pattern="^(OPEN|DECIDED)$")] = None,
        asset_id: Annotated[str | None, Query(max_length=128)] = None,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
    ) -> dict[str, Any]:
        return service.quality_review_requirements(
            organization_id, state=state, asset_id=asset_id, offset=offset, limit=limit
        )

    @router.get("/layer2/quality-review/review-items/{requirement_id}")
    def quality_review_item(
        requirement_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.quality_review_detail(organization_id, requirement_id)

    @router.post("/layer2/quality-review/review-items/{requirement_id}/decision")
    def decide_quality_review_item(
        requirement_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        actor = _actor(principal_id, roles, frozenset({"REVIEWER", "DATA_STEWARD"}))
        action = payload.get("action")
        reason = payload.get("reason")
        if action not in {"APPROVE", "REJECT"} or not isinstance(reason, str):
            raise GatewayUnavailable(
                "L2-M08-ACTION-NOT-SUPPORTED", "action must be APPROVE or REJECT with a reason", 422
            )
        return service.decide_quality_review(
            organization_id, requirement_id, action=action, reason=reason, actor_id=actor
        )

    @router.post("/layer2/quality-review/review-items/{requirement_id}/reconcile")
    def reconcile_quality_review_item(
        requirement_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"REVIEWER", "DATA_STEWARD", "OPERATOR"}))
        return service.reconcile_quality_review(organization_id, requirement_id)
