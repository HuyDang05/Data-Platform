"""Exact immutable input/policy binding identities."""

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationInputBindingV1,
    OutputKind,
    PolicyBindingV1,
)

from .canonicalization import checksum
from .errors import BindingMismatch


def input_binding_digest(binding: NormalizationInputBindingV1) -> str:
    material = binding.model_dump(exclude={"input_binding_digest"})
    return checksum("L2-M04-INPUT-BINDING-V1", material)


def policy_binding_digest(binding: PolicyBindingV1) -> str:
    material = binding.model_dump(exclude={"binding_digest"})
    return checksum("L2-M04-POLICY-BINDING-V1", material)


def semantic_effect_key(
    input_binding: NormalizationInputBindingV1,
    policy_binding: PolicyBindingV1,
    output_kind: OutputKind,
) -> str:
    if input_binding_digest(input_binding) != input_binding.input_binding_digest:
        raise BindingMismatch()
    if policy_binding_digest(policy_binding) != policy_binding.binding_digest:
        raise BindingMismatch()
    return checksum(
        "L2-M04-SEMANTIC-EFFECT-V1",
        {
            "input": input_binding.input_binding_digest,
            "policy": policy_binding.binding_digest,
            "output_kind": output_kind.value,
        },
    )


__all__ = ["input_binding_digest", "policy_binding_digest", "semantic_effect_key"]
