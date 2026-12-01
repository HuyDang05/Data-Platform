"""Revalidate binding authority before response release."""

from ..domain.bindings import VerifiedSnapshotBinding
from ..domain.capabilities import CapabilityProof
from ..domain.values import AuthorizedContext, ExecutionBudget
from .ports import SnapshotRevalidationPort
from .resolve_snapshot import SnapshotDecision


class RevalidateSnapshot:
    def __init__(self, port: SnapshotRevalidationPort) -> None:
        self._port = port

    def execute(
        self,
        context: AuthorizedContext,
        binding: VerifiedSnapshotBinding,
        capability: CapabilityProof,
        budget: ExecutionBudget,
    ) -> SnapshotDecision:
        if (
            context.organization_id != binding.organization_id
            or binding.scope_key not in context.permitted_scope_keys
        ):
            return SnapshotDecision("DENIED", safe_detail_code="AUTHORITY_CONTEXT_INVALID")
        try:
            capability.require("REVALIDATE", str(binding.selector_mode))
        except ValueError:
            return SnapshotDecision("NOT_READY", safe_detail_code="REVALIDATION_NOT_READY")
        outcome = self._port.revalidate(context, binding, budget)
        if outcome.status in {"SUCCEEDED", "STILL_ELIGIBLE"} and outcome.binding != binding:
            return SnapshotDecision(
                "RETRY_WHOLE_REQUEST", safe_detail_code="BINDING_CHANGED", port_call_count=1
            )
        return SnapshotDecision(outcome.status, outcome.binding, outcome.safe_detail_code, 1)


__all__ = ["RevalidateSnapshot"]
