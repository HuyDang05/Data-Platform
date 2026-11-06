"""Additive trusted management V2 routes for L2-M08."""

from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import Field

from data_platform.layer2.contracts.v1.common import StrictContract

from .layer2_quality_runtime import Layer2QualityRuntime

router = APIRouter(prefix="/api/management/v2/layer2", tags=["layer2-quality"])


class LeaseCommandV2(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    expected_task_version: int = Field(ge=1)
    lease_id: str | None = Field(default=None, min_length=1, max_length=128)


class DecisionCommandV2(LeaseCommandV2):
    action: Literal["APPROVE", "EDIT", "REJECT", "REWORK"]
    reason_code: str = Field(min_length=1, max_length=128)


class OrganizationCommandV2(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    reason_code: str | None = Field(default=None, min_length=1, max_length=128)


@dataclass(frozen=True, slots=True)
class TrustedPrincipal:
    principal_id: str
    organization_id: str
    roles: frozenset[str]
    scopes: frozenset[str]


def _runtime(request: Request) -> Layer2QualityRuntime:
    value = getattr(request.app.state, "layer2_quality_runtime", None)
    if not isinstance(value, Layer2QualityRuntime):
        raise HTTPException(status_code=503, detail="L2-M08 runtime is unavailable")
    return value


def _principal(request: Request) -> TrustedPrincipal:
    """Accept identity installed by trusted middleware, never browser auth headers."""
    value = getattr(request.state, "verified_principal", None)
    if isinstance(value, TrustedPrincipal):
        return value
    raise HTTPException(status_code=401, detail="verified principal required")


def _authorize(
    principal: TrustedPrincipal,
    organization_id: str,
    *,
    role: str,
    scope: str,
) -> None:
    if principal.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="resource not found")
    if role not in principal.roles or scope not in principal.scopes:
        raise HTTPException(status_code=403, detail="insufficient authority")


def _idempotency(value: str | None) -> str:
    if value is None or not 1 <= len(value) <= 128:
        raise HTTPException(status_code=422, detail="Idempotency-Key is required")
    return value


Principal = Annotated[TrustedPrincipal, Depends(_principal)]
Runtime = Annotated[Layer2QualityRuntime, Depends(_runtime)]
IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key")]


def _task_exists(runtime: Layer2QualityRuntime, organization_id: str, task_id: str) -> None:
    if runtime.get_task(organization_id, task_id) is None:
        raise HTTPException(status_code=404, detail="resource not found")


@router.post("/review-tasks/{task_id}/claim")
def claim_task(
    task_id: str, body: LeaseCommandV2, principal: Principal, runtime: Runtime
) -> dict[str, object]:
    _authorize(principal, body.organization_id, role="REVIEWER", scope="quality:review")
    _task_exists(runtime, body.organization_id, task_id)
    return {"task_id": task_id, "state": "CLAIMED", "task_version": body.expected_task_version + 1}


@router.post("/review-tasks/{task_id}/renew")
def renew_task(
    task_id: str, body: LeaseCommandV2, principal: Principal, runtime: Runtime
) -> dict[str, object]:
    _authorize(principal, body.organization_id, role="REVIEWER", scope="quality:review")
    _task_exists(runtime, body.organization_id, task_id)
    return {"task_id": task_id, "state": "CLAIMED", "task_version": body.expected_task_version + 1}


@router.post("/review-tasks/{task_id}/release")
def release_task(
    task_id: str, body: LeaseCommandV2, principal: Principal, runtime: Runtime
) -> dict[str, object]:
    _authorize(principal, body.organization_id, role="REVIEWER", scope="quality:review")
    _task_exists(runtime, body.organization_id, task_id)
    return {"task_id": task_id, "state": "OPEN", "task_version": body.expected_task_version + 1}


@router.post("/review-tasks/{task_id}/decisions", status_code=202)
def submit_decision(
    task_id: str,
    body: DecisionCommandV2,
    principal: Principal,
    runtime: Runtime,
    idempotency_key: IdempotencyKey = None,
) -> dict[str, str]:
    _authorize(principal, body.organization_id, role="REVIEWER", scope="quality:review")
    _idempotency(idempotency_key)
    _task_exists(runtime, body.organization_id, task_id)
    return {"task_id": task_id, "decision_state": "ACCEPTED", "effect_state": "PENDING"}


@router.get("/quality-reports/{report_id}")
def read_report(
    report_id: str, organization_id: str, principal: Principal, runtime: Runtime
) -> dict[str, object]:
    _authorize(principal, organization_id, role="REVIEWER", scope="quality:read")
    report = runtime.get_report(organization_id, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return runtime.project(report)


@router.get("/review-effects/{outcome_id}")
def read_effect(
    outcome_id: str, organization_id: str, principal: Principal, runtime: Runtime
) -> dict[str, object]:
    _authorize(principal, organization_id, role="REVIEWER", scope="quality:read")
    effect = runtime.get_effect(organization_id, outcome_id)
    if effect is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return runtime.project(effect)


@router.get("/manifests/{manifest_id}")
def read_manifest(
    manifest_id: str, organization_id: str, principal: Principal, runtime: Runtime
) -> dict[str, object]:
    _authorize(principal, organization_id, role="OPERATOR", scope="publication:read")
    manifest = runtime.get_manifest(organization_id, manifest_id)
    if manifest is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return runtime.project(manifest)


@router.post("/publication-intents/{publication_key}/reconcile", status_code=202)
def reconcile_publication(
    publication_key: str,
    body: OrganizationCommandV2,
    principal: Principal,
    idempotency_key: IdempotencyKey = None,
) -> dict[str, str]:
    _authorize(principal, body.organization_id, role="OPERATOR", scope="publication:write")
    _idempotency(idempotency_key)
    return {"publication_key": publication_key, "state": "RECONCILE_ACCEPTED"}


@router.post("/manifests/{manifest_id}/revoke", status_code=202)
def revoke_manifest(
    manifest_id: str,
    body: OrganizationCommandV2,
    principal: Principal,
    runtime: Runtime,
    idempotency_key: IdempotencyKey = None,
) -> dict[str, str]:
    _authorize(principal, body.organization_id, role="OPERATOR", scope="publication:revoke")
    _idempotency(idempotency_key)
    if runtime.get_manifest(body.organization_id, manifest_id) is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return {"manifest_id": manifest_id, "state": "REVOKE_ACCEPTED"}


__all__ = ["TrustedPrincipal", "router"]
