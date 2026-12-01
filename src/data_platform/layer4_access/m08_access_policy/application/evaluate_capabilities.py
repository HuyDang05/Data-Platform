"""Mandatory producer filter gate."""

from ..domain.capabilities import Capability, evaluate_capabilities
from ..public.v1 import FilterCapabilityProofV1


def evaluate_producer_capabilities(
    required: dict[str, str], proofs: tuple[FilterCapabilityProofV1, ...]
) -> tuple[bool, str]:
    if len(proofs) > 20:
        return False, "L4-FILTER-UNSUPPORTED"
    domain = tuple(
        Capability(
            item.producer_id, item.dimension, item.stage, item.status, item.contract_checksum
        )
        for item in proofs
    )
    return evaluate_capabilities(required, domain)
