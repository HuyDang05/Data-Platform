"""L2-M05 entity resolution routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Header, Query

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    Page,
)

from .dependencies import Layer2Service, _actor


def register_entity_resolution_routes(router: APIRouter) -> None:
    @router.get("/layer2/entity-resolution/policies", response_model=Page)
    def entity_resolution_policies(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_policies(organization_id))

    @router.get("/layer2/entity-resolution/readiness")
    def entity_resolution_readiness(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.entity_resolution_readiness(organization_id)

    @router.get("/layer2/entity-resolution/explorer/summary")
    def entity_explorer_summary(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.entity_explorer_summary(organization_id)

    @router.get("/layer2/entity-resolution/explorer/entities")
    def entity_explorer_entities(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        entity_type: str | None = Query(default=None, max_length=64),
        q: str | None = Query(default=None, max_length=200),
        facet: str | None = Query(default=None, max_length=32),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=25, ge=1, le=100),
    ) -> dict[str, Any]:
        return service.entity_explorer_entities(
            organization_id,
            entity_type=entity_type,
            query=q,
            facet=facet,
            offset=offset,
            limit=limit,
        )

    @router.get("/layer2/entity-resolution/explorer/entities/{entity_id}")
    def entity_explorer_entity(
        entity_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.entity_explorer_entity(organization_id, entity_id)

    @router.get("/layer2/entity-resolution/explorer/reviews")
    def entity_explorer_reviews(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=20, ge=1, le=100),
        status: str | None = Query(default=None, pattern="^(PENDING|APPROVED|REJECTED|MIXED)$"),
    ) -> dict[str, Any]:
        return service.entity_explorer_reviews(
            organization_id, offset=offset, limit=limit, review_status=status
        )

    @router.post("/layer2/entity-resolution/reviews/{review_requirement_id}/decision")
    def decide_entity_review(
        review_requirement_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR", "REVIEWER"}))
        action = payload.get("action")
        note = payload.get("note")
        if not isinstance(action, str) or (note is not None and not isinstance(note, str)):
            raise GatewayUnavailable(
                "L2-M05-REVIEW-ACTION-INVALID", "action must be APPROVE or REJECT", 422
            )
        return service.decide_entity_review(
            organization_id,
            review_requirement_id,
            action=action.upper(),
            actor_id=principal_id,
            note=note,
        )


def register_entity_resolution_routes_2(router: APIRouter) -> None:
    @router.get("/layer2/entity-resolution/progress")
    def entity_resolution_progress(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.entity_resolution_progress(organization_id)

    @router.post("/layer2/entity-resolution/actions/start", status_code=202)
    def start_entity_resolution(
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
                "L2-M05-RUN-IDS-REQUIRED", "run_ids must be a list of strings", 422
            )
        return service.start_entity_resolution(organization_id, tuple(raw_run_ids))

    @router.post("/layer2/entity-resolution/policies", status_code=201)
    def create_entity_resolution_policy(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        identity = service.create_resolution_policy(organization_id, payload, principal_id)
        return {"identity": identity, "state": "DRAFT"}

    @router.get("/layer2/entity-resolution/policies/{policy_id}/versions", response_model=Page)
    def entity_resolution_policy_versions(
        policy_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_policy_versions(organization_id, policy_id))

    @router.post(
        "/layer2/entity-resolution/policies/{policy_id}/versions/{policy_version}/activate",
        status_code=202,
    )
    def activate_entity_resolution_policy(
        policy_id: str,
        policy_version: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        identity = service.activate_resolution_policy(organization_id, policy_id, policy_version)
        return {"identity": identity, "state": "REVIEW_ONLY"}

    @router.get("/layer2/entity-resolution/assignments", response_model=Page)
    def entity_resolution_assignments(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_assignments(organization_id))

    @router.post("/layer2/entity-resolution/assignments", status_code=201)
    def create_entity_resolution_assignment(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        assignment_id = service.create_resolution_assignment(organization_id, payload)
        return {"assignment_id": assignment_id, "state": "ACTIVE"}

    @router.get("/layer2/entity-resolution/promotions", response_model=Page)
    def entity_resolution_promotions(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_promotions(organization_id))

    @router.get("/layer2/entity-resolution/gold-fixtures", response_model=Page)
    def entity_resolution_gold_fixtures(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> Page:
        return Page(items=service.resolution_gold_fixtures(organization_id))

    @router.post("/layer2/entity-resolution/gold-fixtures", status_code=201)
    def create_entity_resolution_gold_fixture(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        checksum = service.create_resolution_gold_fixture(organization_id, payload)
        return {"fixture_checksum": checksum, "state": "REGISTERED"}

    @router.post("/layer2/entity-resolution/promotions", status_code=201)
    def promote_entity_resolution_segment(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, str]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        promotion_id = service.promote_resolution_segment(organization_id, payload, principal_id)
        return {"promotion_id": promotion_id, "state": str(payload.get("state", ""))}

    @router.post("/layer2/entity-resolution/evaluations", status_code=201)
    def evaluate_entity_resolution_policy(
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        payload: Annotated[dict[str, Any], Body()],
    ) -> dict[str, Any]:
        _actor(principal_id, roles, frozenset({"OPERATOR"}))
        return service.evaluate_resolution_policy(organization_id, payload)

    @router.get("/layer2/entity-resolution/{collection}", response_model=Page)
    def entity_resolution_collection(
        collection: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> Page:
        return Page(
            items=service.resolution_collection(organization_id, collection, limit=page_size)
        )

    @router.get("/layer2/entity-resolution/candidates/{candidate_id}")
    def entity_resolution_candidate(
        candidate_id: str,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        return service.resolution_candidate(organization_id, candidate_id)
