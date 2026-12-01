"""Bind owner-resolved input to immutable normalization policies."""

from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    policy_binding_digest,
    semantic_effect_key,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationInputBindingV1,
    OutputKind,
    PolicyBindingV1,
)

from ..models import ResolvedInput


class ResolveInput:
    def __call__(
        self,
        input_binding: NormalizationInputBindingV1,
        policy_binding: PolicyBindingV1,
        output_kind: OutputKind,
    ) -> ResolvedInput:
        if policy_binding_digest(policy_binding) != policy_binding.binding_digest:
            raise ValueError("policy binding digest mismatch")
        return ResolvedInput(
            input_binding,
            policy_binding,
            semantic_effect_key(input_binding, policy_binding, output_kind),
        )


__all__ = ["ResolveInput"]
