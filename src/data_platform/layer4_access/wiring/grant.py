"""Request-scoped authority and intermediate results carried on the M01 authorized context.

M01 passes ``AuthorizedContext.opaque`` unchanged to every port of one request. The wiring keeps
the M08 decision, the principal's store roles, the full M06 snapshot bindings, the M02 plan and
each step's public producer result here, so dependent steps (lineage after structured) and the
composer read exactly what earlier steps produced — never shared across requests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1.common import (
    VerifiedSnapshotBindingV1,
)
from data_platform.layer4_access.m08_access_policy.infrastructure import StoreRolesV1
from data_platform.layer4_access.m08_access_policy.public.v1 import (
    AuthorizedQueryContextV1,
    VerifiedPrincipalV1,
)


@dataclass(slots=True)
class RequestGrant:
    principal: VerifiedPrincipalV1
    context: AuthorizedQueryContextV1
    store_roles: StoreRolesV1
    store_purpose: str
    correlation_id: str
    #: scope_key -> exact M06 serving binding (projection versions, head token, receipt).
    bindings: dict[str, VerifiedSnapshotBindingV1] = field(default_factory=dict)
    #: The accepted M02 planning decision (public contract).
    plan: Any = None
    #: step_id -> public producer result (JSON mode) of that step.
    results: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Text questions only: served profiles, executed text steps and scope warnings.
    text: Any = None
    #: Typed relationship questions only: the graph directive (anchor + allowlists).
    graph: Any = None

    @property
    def policy_checksum(self) -> str:
        return self.context.policy_checksum.removeprefix("sha256:")

    def binding_by_ref(self, binding_ref: str) -> VerifiedSnapshotBindingV1:
        for binding in self.bindings.values():
            if binding.binding_ref == binding_ref:
                return binding
        raise LookupError("plan step references an unknown snapshot binding")

    def m06_authorization(self) -> dict[str, Any]:
        context = self.context
        return {
            "principal_id": context.principal_id,
            "organization_id": context.organization_id,
            "purpose_code": context.purpose,
            "policy": {
                "policy_id": context.policy_id,
                "version": context.policy_revision,
                "checksum": self.policy_checksum,
            },
            "permitted_scope_keys": list(context.scopes),
            "filters": {"classifications": list(context.classifications)},
            "obligation_codes": [],
        }


@dataclass(frozen=True, slots=True)
class PlannedStep:
    """A public M02 step bound to the request it was planned for (``PlanBranch.opaque``)."""

    step: Any
    grant: RequestGrant


__all__ = ["PlannedStep", "RequestGrant"]
