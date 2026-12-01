"""M02 plan and binding boundary helpers."""

from ..domain.errors import CompositionError, ReasonCode
from ..public.v1.request import ComposeEvidenceRequestV1, PlannedBranchOutcomeV1


def binding_values(
    request: ComposeEvidenceRequestV1, outcome: PlannedBranchOutcomeV1
) -> tuple[str, str, str, int, str]:
    binding = next(
        (item for item in request.bindings if item.binding_ref == outcome.binding_ref), None
    )
    if binding is None:
        raise CompositionError(ReasonCode.INTEGRITY_REJECTED)
    return (
        binding.organization_id,
        binding.scope_key,
        binding.manifest_id,
        binding.manifest_version,
        binding.manifest_checksum,
    )


__all__ = ["binding_values"]
