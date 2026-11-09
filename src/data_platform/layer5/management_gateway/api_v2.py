"""Trusted durable management V2 routes for L2-M08."""

import json
from dataclasses import dataclass
from hashlib import sha256
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import Field
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from data_platform.foundation.api.security import LocalAccessConfiguration, LocalAccessPolicy
from data_platform.layer2.contracts.v1.common import StrictContract
from data_platform.layer2.quality_review.application.outcomes import build_review_outcome
from data_platform.layer2.quality_review.domain.decisions import ReviewDecision
from data_platform.layer2.quality_review.domain.errors import ConflictError, StaleReviewError
from data_platform.layer2.quality_review.domain.reviews import ReviewTask
from data_platform.shared.kernel.errors import PlatformError

from .layer2_quality_runtime import Layer2QualityRuntime

router = APIRouter(prefix="/api/management/v2/layer2", tags=["layer2-quality"])


class LeaseCommandV2(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    expected_task_version: int = Field(ge=1)
    lease_id: str = Field(min_length=1, max_length=128)


class DecisionCommandV2(LeaseCommandV2):
    action: Literal["APPROVE", "EDIT", "REJECT", "REWORK"]
    reason_code: str = Field(min_length=1, max_length=128)
    expected_target_version: int = Field(ge=1)
    expected_generation: int = Field(ge=0)
    input_binding_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    patch: tuple[dict[str, object], ...] = Field(default=(), max_length=20)
    approved_evidence_ids: tuple[str, ...] = Field(default=(), max_length=20)


class PublicationReconcileCommandV2(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    active_generation: int = Field(ge=0)
    cancelled: bool = False


class RevokeManifestCommandV2(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    expected_manifest_version: int = Field(ge=1)
    reason_code: str = Field(min_length=1, max_length=128)
    incident_ref: str = Field(min_length=1, max_length=256)


@dataclass(frozen=True, slots=True)
class TrustedPrincipal:
    principal_id: str
    organization_id: str
    roles: frozenset[str]
    scopes: frozenset[str]


class TrustedPrincipalMiddleware(BaseHTTPMiddleware):
    """Verify the existing opaque bearer token and install server-owned authority."""

    def __init__(self, app: object, *, settings: LocalAccessConfiguration) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._settings = settings

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path.startswith("/api/management/v2/layer2"):
            raw = request.headers.get("Authorization", "")
            scheme, _, token = raw.partition(" ")
            credentials = (
                HTTPAuthorizationCredentials(scheme=scheme, credentials=token)
                if scheme.lower() == "bearer" and token
                else None
            )
            if credentials is not None:
                try:
                    actor_id = LocalAccessPolicy(self._settings).authenticate(credentials)
                except PlatformError:
                    actor_id = None
                if actor_id is not None:
                    request.state.verified_principal = TrustedPrincipal(
                        actor_id,
                        self._settings.tenant_id,
                        frozenset(
                            getattr(
                                self._settings,
                                "management_roles",
                                frozenset({"REVIEWER", "OPERATOR"}),
                            )
                        ),
                        frozenset(
                            {
                                "quality:read",
                                "quality:review",
                                "publication:read",
                                "publication:revoke",
                                "publication:write",
                            }
                        ),
                    )
        return await call_next(request)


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


@router.get("/session")
def read_session(principal: Principal) -> dict[str, object]:
    return {
        "principal_id": principal.principal_id,
        "organization_id": principal.organization_id,
        "roles": sorted(principal.roles),
        "scopes": sorted(principal.scopes),
    }


def _task_authorized(task: ReviewTask, principal: TrustedPrincipal) -> None:
    if task.required_role not in principal.roles:
        raise HTTPException(status_code=403, detail="insufficient task authority")


def _command_error(error: Exception) -> HTTPException:
    if isinstance(error, KeyError):
        return HTTPException(status_code=404, detail="resource not found")
    if isinstance(error, (ConflictError, StaleReviewError)):
        return HTTPException(status_code=409, detail=str(error))
    if isinstance(error, ValueError):
        return HTTPException(status_code=422, detail=str(error))
    return HTTPException(status_code=503, detail="review command could not be committed")


def _decision_hash(body: DecisionCommandV2, idempotency_key: str) -> str:
    payload = {
        "idempotency_key": idempotency_key,
        "command": body.model_dump(mode="json", exclude={"organization_id"}),
    }
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@router.post("/review-tasks/{task_id}/claim")
def claim_task(
    task_id: str, body: LeaseCommandV2, principal: Principal, runtime: Runtime
) -> dict[str, object]:
    _authorize(principal, body.organization_id, role="REVIEWER", scope="quality:review")
    task = runtime.get_task(body.organization_id, task_id)
    if not isinstance(task, ReviewTask):
        raise HTTPException(status_code=404, detail="resource not found")
    _task_authorized(task, principal)
    try:
        committed = runtime.claim(
            body.organization_id,
            task_id,
            principal.principal_id,
            body.lease_id,
            body.expected_task_version,
        )
    except Exception as error:
        raise _command_error(error) from error
    return runtime.project(committed)


@router.post("/review-tasks/{task_id}/renew")
def renew_task(
    task_id: str, body: LeaseCommandV2, principal: Principal, runtime: Runtime
) -> dict[str, object]:
    _authorize(principal, body.organization_id, role="REVIEWER", scope="quality:review")
    task = runtime.get_task(body.organization_id, task_id)
    if not isinstance(task, ReviewTask):
        raise HTTPException(status_code=404, detail="resource not found")
    _task_authorized(task, principal)
    try:
        committed = runtime.renew(
            body.organization_id,
            task_id,
            principal.principal_id,
            body.lease_id,
            body.expected_task_version,
        )
    except Exception as error:
        raise _command_error(error) from error
    return runtime.project(committed)


@router.post("/review-tasks/{task_id}/release")
def release_task(
    task_id: str, body: LeaseCommandV2, principal: Principal, runtime: Runtime
) -> dict[str, object]:
    _authorize(principal, body.organization_id, role="REVIEWER", scope="quality:review")
    task = runtime.get_task(body.organization_id, task_id)
    if not isinstance(task, ReviewTask):
        raise HTTPException(status_code=404, detail="resource not found")
    _task_authorized(task, principal)
    try:
        committed = runtime.release(
            body.organization_id,
            task_id,
            principal.principal_id,
            body.lease_id,
            body.expected_task_version,
        )
    except Exception as error:
        raise _command_error(error) from error
    return runtime.project(committed)


@router.post("/review-tasks/{task_id}/decisions", status_code=202)
def submit_decision(
    task_id: str,
    body: DecisionCommandV2,
    principal: Principal,
    runtime: Runtime,
    idempotency_key: IdempotencyKey = None,
) -> dict[str, object]:
    _authorize(principal, body.organization_id, role="REVIEWER", scope="quality:review")
    decision_id = _idempotency(idempotency_key)
    task = runtime.get_task(body.organization_id, task_id)
    if not isinstance(task, ReviewTask):
        raise HTTPException(status_code=404, detail="resource not found")
    _task_authorized(task, principal)
    try:
        review_decision = ReviewDecision(
            decision_id,
            task_id,
            body.action,
            body.reason_code,
            _decision_hash(body, decision_id),
            principal.principal_id,
            body.patch,
        )
        terminal, decision, effect = runtime.submit_decision(
            body.organization_id,
            task_id=task_id,
            decision=review_decision,
            claimant=principal.principal_id,
            lease_id=body.lease_id,
            expected_version=body.expected_task_version,
            expected_target_version=body.expected_target_version,
            expected_generation=body.expected_generation,
            input_binding_hash=body.input_binding_hash,
            outcome=build_review_outcome(
                organization_id=body.organization_id,
                task=task,
                decision=review_decision,
                input_binding_hash=body.input_binding_hash,
                principal_roles=principal.roles,
            ),
        )
    except Exception as error:
        raise _command_error(error) from error
    return {
        "task_id": terminal.task_id,
        "task_state": terminal.state.value,
        "task_version": terminal.version,
        "decision_id": decision.decision_id,
        "decision_state": "ACCEPTED",
        "outcome_id": effect.outcome_id,
        "effect_state": effect.state.value,
    }


@router.get("/review-tasks")
def list_review_tasks(
    organization_id: str,
    principal: Principal,
    runtime: Runtime,
    cursor: str | None = None,
    limit: int = 50,
) -> dict[str, object]:
    _authorize(principal, organization_id, role="REVIEWER", scope="quality:read")
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    tasks = runtime.list_tasks(organization_id, cursor=cursor, limit=limit + 1)
    visible = tasks[:limit]
    return {
        "items": [runtime.project(task) for task in visible],
        "next_cursor": visible[-1].task_id if len(tasks) > limit else None,
    }


@router.get("/review-tasks/{task_id}")
def read_review_task(
    task_id: str,
    organization_id: str,
    principal: Principal,
    runtime: Runtime,
    version: int | None = None,
) -> dict[str, object]:
    _authorize(principal, organization_id, role="REVIEWER", scope="quality:read")
    task = runtime.get_task(organization_id, task_id)
    if not isinstance(task, ReviewTask):
        raise HTTPException(status_code=404, detail="resource not found")
    _task_authorized(task, principal)
    if version is not None and version != task.version:
        raise HTTPException(status_code=409, detail="task version conflict")
    return runtime.project(task)


@router.get("/review-tasks/{task_id}/evidence-preview")
def read_evidence_preview(
    task_id: str,
    organization_id: str,
    principal: Principal,
    runtime: Runtime,
) -> dict[str, object]:
    _authorize(principal, organization_id, role="REVIEWER", scope="quality:read")
    task = runtime.get_task(organization_id, task_id)
    if not isinstance(task, ReviewTask):
        raise HTTPException(status_code=404, detail="resource not found")
    _task_authorized(task, principal)
    return {
        "task_id": task.task_id,
        "target_id": task.target_id,
        "target_version": task.target_version,
        "generation": task.generation,
        "preview": None,
        "redaction": "RAW_CONTENT_PII_AND_VECTORS_OMITTED",
    }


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
    manifest = runtime.project_manifest(organization_id, manifest_id)
    if manifest is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return manifest


@router.post("/publication-intents/{publication_key}/reconcile", status_code=202)
def reconcile_publication(
    publication_key: str,
    body: PublicationReconcileCommandV2,
    principal: Principal,
    runtime: Runtime,
    idempotency_key: IdempotencyKey = None,
) -> dict[str, object]:
    _authorize(principal, body.organization_id, role="OPERATOR", scope="publication:write")
    _idempotency(idempotency_key)
    try:
        manifest = runtime.reconcile_publication(
            body.organization_id,
            publication_key,
            active_generation=body.active_generation,
            cancelled=body.cancelled,
        )
    except Exception as error:
        raise _command_error(error) from error
    return {
        "publication_key": publication_key,
        "manifest_id": manifest.manifest_id,
        "state": manifest.lifecycle.value,
        "completion_state": "ENQUEUED",
    }


@router.post("/manifests/{manifest_id}/revoke", status_code=202)
def revoke_manifest(
    manifest_id: str,
    body: RevokeManifestCommandV2,
    principal: Principal,
    runtime: Runtime,
    idempotency_key: IdempotencyKey = None,
) -> dict[str, str]:
    _authorize(principal, body.organization_id, role="DATA_STEWARD", scope="publication:revoke")
    key = _idempotency(idempotency_key)
    try:
        manifest = runtime.revoke_manifest(
            body.organization_id,
            manifest_id,
            expected_version=body.expected_manifest_version,
            actor_role="DATA_STEWARD",
            reason_code=body.reason_code,
            incident_ref=body.incident_ref,
            idempotency_key=key,
        )
    except Exception as error:
        raise _command_error(error) from error
    return {"manifest_id": manifest_id, "state": manifest.lifecycle.value}


__all__ = ["TrustedPrincipal", "TrustedPrincipalMiddleware", "router"]
