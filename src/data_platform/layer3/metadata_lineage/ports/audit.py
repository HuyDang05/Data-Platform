from datetime import datetime
from typing import Protocol

from ..domain.errors import AuthorizationError


class Authorizer(Protocol):
    def allowed(
        self, organization_id: str, principal_id: str, purpose_code: str, action: str
    ) -> bool: ...


class AuditSink(Protocol):
    def record(
        self, event: str, organization_id: str, correlation_id: str, safe_fields: dict[str, object]
    ) -> None: ...


class MetricsSink(Protocol):
    def observe(self, metric: str, value: float, labels: dict[str, str]) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


def require_authorized(
    authorizer: Authorizer, organization_id: str, principal_id: str, purpose_code: str, action: str
) -> None:
    if not authorizer.allowed(organization_id, principal_id, purpose_code, action):
        raise AuthorizationError()


__all__ = ["AuditSink", "Authorizer", "Clock", "MetricsSink", "require_authorized"]
