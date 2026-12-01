"""L2-M04 normalization policy routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Header, Query

from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    Page,
)

from .dependencies import Layer2Service, _actor


def register_normalization_routes(router: APIRouter) -> None:
    @router.get("/layer2/normalization/policies", response_model=Page)
    def normalization_policies(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.normalization_policies(organization_id))

    @router.post("/layer2/normalization/policies", status_code=201)
    def create_normalization_policy(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        service.create_normalization_policy(
            organization_id,
            str(payload.get("kind", "")),
            dict(payload.get("policy", {})),
            principal_id,
            str(payload.get("change_reason", "operator change")),
        )
        return {"state": "DRAFT"}

    @router.post(
        "/layer2/normalization/policies/{kind}/{policy_id}/versions/{version}/activate",
        status_code=202,
    )
    def activate_normalization_policy(
        kind: str,
        policy_id: str,
        version: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        service.activate_normalization_policy(organization_id, kind, policy_id, version)
        return {"state": "ACTIVE"}

    @router.get("/layer2/normalization/assignments", response_model=Page)
    def normalization_assignments(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.normalization_assignments(organization_id))

    @router.post("/layer2/normalization/assignments", status_code=201)
    def create_normalization_assignment(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, str], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        identity = service.assign_normalization_policy(organization_id, payload)
        return {"assignment_id": identity, "state": "ACTIVE"}

    @router.get("/layer2/normalization/schema-baselines", response_model=Page)
    def normalization_baselines(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.normalization_baselines(organization_id))

    @router.get("/layer2/normalization/observations", response_model=Page)
    def normalization_observations(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        cursor: str | None = Query(default=None),
        page_size: int = Query(default=50, ge=1, le=200),
        run_id: str | None = Query(default=None),
        source_id: str | None = Query(default=None),
        asset_id: str | None = Query(default=None),
        severity: str | None = Query(default=None),
    ) -> Page:
        items, next_cursor = service.normalization_observations(
            organization_id,
            cursor=cursor,
            limit=page_size,
            run_id=run_id,
            source_id=source_id,
            asset_id=asset_id,
            severity=severity,
        )
        return Page(items=items, next_cursor=next_cursor)

    @router.get("/layer2/normalization/duplicate-groups", response_model=Page)
    def normalization_duplicate_groups(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.normalization_duplicate_groups(organization_id))

    @router.post(
        "/layer2/normalization/schema-baselines/{baseline_id}/actions/{action}",
        status_code=202,
    )
    def decide_normalization_baseline(
        baseline_id: str,
        action: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        service.decide_normalization_baseline(organization_id, baseline_id, action)
        return {"baseline_id": baseline_id, "state": action.upper()}
