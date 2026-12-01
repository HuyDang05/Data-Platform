"""M08 PRE authority narrowing validation."""

from ..domain.errors import CompositionError, ReasonCode
from ..public.v1.request import ComposeEvidenceRequestV1


def validate_authority(request: ComposeEvidenceRequestV1) -> None:
    if request.plan.policy != request.authorization.policy:
        raise CompositionError(ReasonCode.POLICY_CONTEXT_UNUSABLE, "L4_M08")
    if any(
        binding.scope_key not in request.authorization.permitted_scope_keys
        for binding in request.bindings
    ):
        raise CompositionError(ReasonCode.POLICY_CONTEXT_UNUSABLE, "L4_M08")


__all__ = ["validate_authority"]
