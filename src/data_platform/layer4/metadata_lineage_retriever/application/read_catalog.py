"""Execute a producer-filtered metadata-only catalog read."""

from ..domain.bindings import VerifiedSnapshotBinding
from ..domain.capabilities import CapabilityProof, FilterProof, require_pre_read_filters
from ..domain.catalog import CatalogDirective
from ..domain.values import AuthorizedContext, ExecutionBudget
from .ports import CatalogPortOutcome, CatalogPortRequest, CatalogReadPort


class ReadAuthorizedCatalog:
    def __init__(self, port: CatalogReadPort) -> None:
        self._port = port

    def execute(
        self,
        context: AuthorizedContext,
        binding: VerifiedSnapshotBinding,
        directive: CatalogDirective,
        capability: CapabilityProof,
        proofs: tuple[FilterProof, ...],
        budget: ExecutionBudget,
    ) -> CatalogPortOutcome:
        if (
            context.organization_id != binding.organization_id
            or binding.scope_key not in context.permitted_scope_keys
        ):
            return CatalogPortOutcome("DENIED", safe_detail_code="AUTHORITY_CONTEXT_INVALID")
        required = tuple(name.upper() for name, value in context.filters.items() if value)
        try:
            capability.require("READ_CATALOG", str(binding.selector_mode))
            require_pre_read_filters(("ORGANIZATION", "SCOPE", *required), proofs)
        except ValueError:
            return CatalogPortOutcome(
                "POLICY_FILTER_UNSUPPORTED", safe_detail_code="PRE_READ_FILTER_UNPROVEN"
            )
        outcome = self._port.read_catalog(CatalogPortRequest(context, binding, directive, budget))
        if len(outcome.items) > directive.limit:
            return CatalogPortOutcome("BUDGET_EXHAUSTED", safe_detail_code="RESULT_LIMIT_EXCEEDED")
        if any(
            (item.organization_id, item.scope_key, item.manifest_ref.public_id)
            != (binding.organization_id, binding.scope_key, binding.manifest_id)
            for item in outcome.items
        ):
            return CatalogPortOutcome(
                "SNAPSHOT_MISMATCH", safe_detail_code="CATALOG_ITEM_OUTSIDE_BINDING"
            )
        return outcome


__all__ = ["ReadAuthorizedCatalog"]
