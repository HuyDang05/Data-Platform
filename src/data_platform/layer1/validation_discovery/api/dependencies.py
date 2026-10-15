"""Map trusted authentication headers to application context."""

from __future__ import annotations

from typing import Annotated, Any, Protocol, cast
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request, status

from ..application.models import AccessContext


def access_context(
    organization_id: Annotated[str, Header(alias="X-Organization-Id")],
    principal_id: Annotated[str, Header(alias="X-Principal-Id")],
    roles: Annotated[str, Header(alias="X-Roles")],
    request_id: Annotated[UUID, Header(alias="X-Request-Id")],
    correlation_id: Annotated[UUID, Header(alias="X-Correlation-Id")],
    audience: Annotated[str, Header(alias="X-Audience")] = "management",
) -> AccessContext:
    return AccessContext(
        organization_id,
        principal_id,
        frozenset(item.strip() for item in roles.split(",") if item.strip()),
        audience,
        request_id,
        correlation_id,
    )


def idempotency_key(value: Annotated[str, Header(alias="Idempotency-Key")]) -> str:
    if not 1 <= len(value) <= 128:
        raise ValueError("invalid idempotency key")
    return value


class M03Workflow(Protocol):
    """Transport-neutral synchronous workflow exposed by module-local composition."""

    def request_validation(
        self, source_id: UUID, config_version_id: UUID, idempotency_key: str
    ) -> UUID: ...

    def get_validation(self, run_id: UUID) -> dict[str, Any]: ...

    def cancel_validation(self, run_id: UUID, idempotency_key: str) -> dict[str, Any]: ...

    def request_discovery(
        self, source_id: UUID, config_version_id: UUID, idempotency_key: str
    ) -> UUID: ...

    def get_discovery(self, run_id: UUID) -> dict[str, Any]: ...

    def cancel_discovery(self, run_id: UUID, idempotency_key: str) -> dict[str, Any]: ...

    def resume_discovery(self, run_id: UUID, idempotency_key: str) -> UUID: ...

    def publish_candidate(
        self,
        candidate_id: UUID,
        config_version_id: UUID,
        acknowledge_breaking_change: bool,
        idempotency_key: str,
    ) -> dict[str, Any]: ...

    def current_manifest(self, source_id: UUID) -> dict[str, Any]: ...

    def manifest_history(
        self, source_id: UUID, cursor: str | None, page_size: int
    ) -> dict[str, Any]: ...

    def observed_health(self, source_id: UUID) -> dict[str, Any]: ...

    def reference_status(self, reference_id: UUID) -> dict[str, Any]: ...

    def resolve_reference(
        self, reference_id: UUID, capabilities: tuple[str, ...], audience: str
    ) -> dict[str, Any]: ...

    def renew_reference(self, reference_id: UUID, idempotency_key: str) -> dict[str, Any]: ...


def workflow(request: Request) -> M03Workflow:
    configured = getattr(request.app.state, "m03_workflow", None)
    if configured is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="L1-M03 workflow is not composed",
        )
    return cast(M03Workflow, configured)


WorkflowDependency = Annotated[M03Workflow, Depends(workflow)]
