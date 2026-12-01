"""Resolve CURRENT or verify PINNED without fallback."""

from dataclasses import dataclass

from ..domain.bindings import CurrentIntent, PinnedIntent, VerifiedSnapshotBinding
from ..domain.capabilities import CapabilityProof
from ..domain.values import AuthorizedContext, ExecutionBudget
from .ports import CurrentHeadAuthorityPort, PinnedSnapshotAuthorityPort, ReceiptEligibilityPort


@dataclass(frozen=True, slots=True)
class SnapshotDecision:
    status: str
    binding: VerifiedSnapshotBinding | None = None
    safe_detail_code: str | None = None
    port_call_count: int = 0


class ResolveSnapshot:
    def __init__(
        self,
        current: CurrentHeadAuthorityPort,
        pinned: PinnedSnapshotAuthorityPort,
        receipt: ReceiptEligibilityPort,
    ) -> None:
        self._current, self._pinned, self._receipt = current, pinned, receipt

    def execute(
        self,
        context: AuthorizedContext,
        intent: CurrentIntent | PinnedIntent,
        capability: CapabilityProof,
        budget: ExecutionBudget,
    ) -> SnapshotDecision:
        if (
            intent.organization_id != context.organization_id
            or intent.scope_key not in context.permitted_scope_keys
        ):
            return SnapshotDecision("DENIED", safe_detail_code="AUTHORITY_CONTEXT_INVALID")
        operation = "RESOLVE_CURRENT" if isinstance(intent, CurrentIntent) else "VERIFY_PINNED"
        selector = "CURRENT" if isinstance(intent, CurrentIntent) else "PINNED_MANIFEST"
        try:
            capability.require(operation, selector)
        except ValueError:
            return SnapshotDecision("NOT_READY", safe_detail_code="CAPABILITY_NOT_READY")
        outcome = (
            self._current.resolve_current(context, intent, budget)
            if isinstance(intent, CurrentIntent)
            else self._pinned.verify_pinned(context, intent, budget)
        )
        if outcome.binding is None:
            return SnapshotDecision(
                outcome.status, safe_detail_code=outcome.safe_detail_code, port_call_count=1
            )
        binding = outcome.binding
        if (binding.organization_id, binding.scope_key, str(binding.selector_mode)) != (
            context.organization_id,
            intent.scope_key,
            selector,
        ):
            return SnapshotDecision(
                "CHECKSUM_MISMATCH", safe_detail_code="BINDING_CONTEXT_MISMATCH", port_call_count=1
            )
        receipt = self._receipt.attest_receipt(context, binding, budget)
        if receipt.status != "SUCCEEDED" or receipt.binding != binding:
            return SnapshotDecision(
                receipt.status, safe_detail_code=receipt.safe_detail_code, port_call_count=2
            )
        return SnapshotDecision("SUCCEEDED", binding=binding, port_call_count=2)


__all__ = ["ResolveSnapshot", "SnapshotDecision"]
