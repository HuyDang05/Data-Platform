"""Trusted tenant, role, purpose, scope and classification decisions."""

from dataclasses import dataclass

from data_platform.layer3_storage.m01_curated_store.public.v1.common import AuthorizationContextV1
from data_platform.layer3_storage.m01_curated_store.public.v1.read import VisibilityV1


@dataclass(frozen=True, slots=True)
class AuthorizationDecision:
    allowed: bool
    value_visible: bool
    reason_code: str


def authorize_read(
    organization_id: str,
    authorization: AuthorizationContextV1,
    visibility: VisibilityV1,
    *,
    classification: str,
) -> AuthorizationDecision:
    if not organization_id:
        raise ValueError("trusted organization is required")
    if not set(authorization.roles).intersection(
        {"analyst", "curated-reader", "curated-auditor", "admin"}
    ):
        return AuthorizationDecision(False, False, "ROLE_DENIED")
    if visibility.scope_key not in authorization.data_scopes:
        return AuthorizationDecision(False, False, "SCOPE_DENIED")
    if not authorization.purpose_code:
        return AuthorizationDecision(False, False, "PURPOSE_DENIED")
    if visibility.mode == "PINNED_MANIFEST" and not set(authorization.roles).intersection(
        {"curated-auditor", "admin"}
    ):
        return AuthorizationDecision(False, False, "HISTORICAL_DENIED")
    value_visible = classification not in {"CONFIDENTIAL", "RESTRICTED"} or (
        "pii" in authorization.data_scopes
    )
    return AuthorizationDecision(True, value_visible, "ALLOWED")


__all__ = ["AuthorizationDecision", "authorize_read"]
