import logging
from typing import ClassVar

LOGGER = logging.getLogger("data_platform.layer3_storage.m04_metadata_lineage")
_FORBIDDEN = frozenset({"raw", "text", "vector", "secret", "password", "token"})


class SafeAuditLogger:
    def record(
        self, event: str, organization_id: str, correlation_id: str, safe_fields: dict[str, object]
    ) -> None:
        if _FORBIDDEN & {key.lower() for key in safe_fields}:
            raise ValueError("UNSAFE_AUDIT_FIELD")
        LOGGER.info(
            "m04_audit event=%s organization_id=%s correlation_id=%s fields=%s",
            event,
            organization_id,
            correlation_id,
            safe_fields,
        )


class InMemoryMetrics:
    def __init__(self) -> None:
        self.observations: list[tuple[str, float, dict[str, str]]] = []

    def observe(self, metric: str, value: float, labels: dict[str, str]) -> None:
        self.observations.append((metric, value, dict(labels)))


class AllowlistedPurposeAuthorizer:
    """Authorize only reviewed public actions for non-empty trusted request identities."""

    _PURPOSES: ClassVar[dict[str, frozenset[str]]] = {
        # OPERATIONS_CATALOG: the Layer 5 Control Plane catalog/lineage views (read only).
        "READ_HEAD": frozenset({"ANALYTICS_READ", "STORE_VISIBILITY", "OPERATIONS_CATALOG"}),
        "READ_LINEAGE": frozenset({"ANALYTICS_READ", "OPERATIONS_CATALOG"}),
        "READ_STATUS": frozenset({"OPERATIONS_STATUS"}),
        "RESYNC": frozenset({"OPERATIONS_RESYNC"}),
    }

    def allowed(
        self, organization_id: str, principal_id: str, purpose_code: str, action: str
    ) -> bool:
        return bool(
            organization_id.strip()
            and principal_id.strip()
            and purpose_code in self._PURPOSES.get(action, frozenset())
        )


__all__ = ["AllowlistedPurposeAuthorizer", "InMemoryMetrics", "SafeAuditLogger"]
