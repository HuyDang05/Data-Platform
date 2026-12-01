"""Trace an exact typed reference and validate normalized chains."""

from ..domain.bindings import VerifiedSnapshotBinding
from ..domain.capabilities import CapabilityProof, FilterProof, require_pre_read_filters
from ..domain.references import TypedReference
from ..domain.values import AuthorizedContext, ExecutionBudget
from .ports import (
    LineagePortOutcome,
    LineagePortRequest,
    LineageReadPort,
    TypedReferenceResolverPort,
)


class TraceTypedLineage:
    def __init__(self, resolver: TypedReferenceResolverPort, reader: LineageReadPort) -> None:
        self._resolver, self._reader = resolver, reader

    def execute(
        self,
        context: AuthorizedContext,
        binding: VerifiedSnapshotBinding,
        reference: TypedReference,
        claim_kind: str,
        direction: str,
        capability: CapabilityProof,
        proofs: tuple[FilterProof, ...],
        budget: ExecutionBudget,
    ) -> LineagePortOutcome:
        if (
            context.organization_id != binding.organization_id
            or binding.scope_key not in context.permitted_scope_keys
        ):
            return LineagePortOutcome("DENIED", safe_detail_code="AUTHORITY_CONTEXT_INVALID")
        try:
            capability.require(
                "TRACE_LINEAGE", str(binding.selector_mode), str(reference.reference.kind)
            )
            require_pre_read_filters(("ORGANIZATION", "SCOPE"), proofs)
        except ValueError:
            return LineagePortOutcome("STORE_UNAVAILABLE", safe_detail_code="CAPABILITY_NOT_READY")
        request = LineagePortRequest(context, binding, reference, claim_kind, direction, budget)
        resolved = self._resolver.resolve_reference(request)
        if resolved.status != "SUCCEEDED_COMPLETE":
            return resolved
        outcome = self._reader.read_lineage(request)
        if len(outcome.chains) > budget.limit:
            return LineagePortOutcome("BUDGET_EXHAUSTED", safe_detail_code="RESULT_LIMIT_EXCEEDED")
        return outcome


__all__ = ["TraceTypedLineage"]
