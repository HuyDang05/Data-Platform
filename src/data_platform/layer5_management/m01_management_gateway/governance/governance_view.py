"""L5-M06 read-only projection of the L4-M08 access policy (Policy Center).

The policy is owner-authored in a versioned file and loaded once by L4-M08; the Control Plane
only shows it. The reader is injected by the composition root (any object with
``policy_for(organization_id)`` returning a ``PolicySnapshotV1``, plus ``revision``,
``file_checksum`` and ``store_access``), so this module depends on the L4-M08 public contract
alone. Nothing here can change a policy.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Protocol

from data_platform.layer4_access.m08_access_policy.public.v1 import PolicySnapshotV1
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)


class AccessPolicyReader(Protocol):
    @property
    def revision(self) -> int: ...

    @property
    def store_access(self) -> Any: ...

    file_checksum: str

    def policy_for(self, organization_id: str) -> PolicySnapshotV1 | None: ...


class GovernancePolicyFacade:
    def __init__(
        self,
        reader: AccessPolicyReader | None,
        *,
        source_file: str | None = None,
        knowledge_principal_roles: tuple[str, ...] = (),
        knowledge_organization_id: str | None = None,
        load_error: str | None = None,
    ) -> None:
        self._reader = reader
        self._source_file = source_file
        self._roles = knowledge_principal_roles
        self._knowledge_organization = knowledge_organization_id
        self._load_error = load_error

    def access_policies(self, organization_id: str, now: datetime | None = None) -> dict[str, Any]:
        if self._reader is None:
            raise GatewayUnavailable(
                "L4_M08_POLICY_UNAVAILABLE",
                self._load_error or "the Layer 4 access policy file is not loaded",
                503,
            )
        moment = now or datetime.now(UTC)
        # The knowledge organization may differ from the platform tenant (one data org).
        organizations = dict.fromkeys(
            item for item in (organization_id, self._knowledge_organization) if item
        )
        items = [
            self._policy(policy, moment)
            for org in organizations
            if (policy := self._reader.policy_for(org)) is not None
        ]
        store_access = self._reader.store_access
        mappings = getattr(store_access, "role_mappings", {}) or {}
        return {
            "source": {
                "kind": "OWNER_FILE",
                "file": self._source_file,
                "file_revision": self._reader.revision,
                "file_checksum": self._reader.file_checksum,
                "enforcement_point": "L4-M08",
            },
            "items": items,
            "store_access": {
                "store_purpose": getattr(store_access, "store_purpose", None),
                "role_mappings": {
                    role: value.model_dump(mode="json") for role, value in sorted(mappings.items())
                },
            },
            "knowledge_principal": {
                "organization_id": self._knowledge_organization,
                "roles": list(self._roles),
                "note": "Layer 4 roles are server-configured until Layer 5 sign-in (OIDC).",
            },
            "observed_at": moment.isoformat(),
        }

    @staticmethod
    def _policy(policy: PolicySnapshotV1, now: datetime) -> dict[str, Any]:
        body = policy.model_dump(mode="json")
        if policy.revoked_at is not None or not policy.active:
            state = "REVOKED" if policy.revoked_at is not None else "DISABLED"
        elif now < policy.effective_from:
            state = "NOT_YET_EFFECTIVE"
        elif now >= policy.effective_until:
            state = "EXPIRED"
        else:
            state = "ACTIVE"
        return body | {"state": state, "enforcement_point": "L4-M08"}


__all__ = ["AccessPolicyReader", "GovernancePolicyFacade"]
