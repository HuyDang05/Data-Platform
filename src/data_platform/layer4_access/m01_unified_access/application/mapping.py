"""Deterministic domain-to-public mapping."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from ..domain.errors import UnifiedAccessError
from ..domain.snapshots import SnapshotSet
from ..ports.policy import AuthorizedContext
from ..public.v1 import (
    GovernedKnowledgeResponseV1,
    PolicyDecisionRefV1,
    SafeErrorCode,
    SafeErrorV1,
    SnapshotBindingV1,
)

_SAFE_MESSAGES = {
    "L4_AUTH_REQUIRED": "Verified authentication is required.",
    "L4_ACCESS_DENIED": "Access is not permitted.",
    "L4_POLICY_UNAVAILABLE": "Policy authority is unavailable.",
    "L4_INVALID_REQUEST": "The request is invalid.",
    "L4_BUDGET_EXCEEDED": "The request exceeds an accepted limit.",
    "L4_RATE_LIMITED": "The request quota is exhausted.",
    "L4_SNAPSHOT_UNAVAILABLE": "An eligible snapshot is unavailable.",
    "L4_AUDIT_UNAVAILABLE": "Audit acknowledgement is unavailable.",
    "L4_DEADLINE_EXCEEDED": "The request deadline was exceeded.",
    "L4_STORE_UNAVAILABLE": "A required dependency is unavailable.",
    "L4_INTERNAL_ERROR": "The request could not be completed safely.",
}


def map_response(
    *,
    request_id: UUID,
    correlation_id: UUID,
    policy: AuthorizedContext,
    snapshots: SnapshotSet,
    projection: dict[str, Any],
) -> GovernedKnowledgeResponseV1:
    safe_projection = {
        key: value
        for key, value in projection.items()
        if key
        not in {
            "contract",
            "schema_version",
            "request_id",
            "correlation_id",
            "policy_decision",
            "snapshot_bindings",
        }
    }
    return GovernedKnowledgeResponseV1.model_validate(
        {
            **safe_projection,
            "request_id": request_id,
            "correlation_id": correlation_id,
            "policy_decision": PolicyDecisionRefV1(
                decision_id=policy.decision_id,
                policy_id=policy.policy_id,
                policy_version=policy.policy_version,
                policy_checksum=policy.policy_checksum,
            ),
            "snapshot_bindings": [SnapshotBindingV1(**asdict(item)) for item in snapshots.bindings],
        }
    )


def map_error(error: Exception, *, correlation_id: UUID, now: datetime) -> SafeErrorV1:
    if isinstance(error, UnifiedAccessError):
        code = error.code
        retryable = error.retryable
    else:
        code = "L4_INTERNAL_ERROR"
        retryable = False
    if code not in _SAFE_MESSAGES:
        code = "L4_INTERNAL_ERROR"
        retryable = False
    return SafeErrorV1(
        code=cast(SafeErrorCode, code),
        message=_SAFE_MESSAGES[code],
        retryable=retryable,
        timestamp=now,
        correlation_id=correlation_id,
    )


__all__ = ["map_error", "map_response"]
