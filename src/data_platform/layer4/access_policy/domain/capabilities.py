"""Producer filter capability gates."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Capability:
    producer_id: str
    dimension: str
    stage: str
    status: str
    contract_checksum: str


def evaluate_capabilities(
    required: dict[str, str], proofs: tuple[Capability, ...]
) -> tuple[bool, str]:
    index = {(proof.dimension, proof.stage): proof for proof in proofs}
    for dimension, stage in sorted(required.items()):
        proof = index.get((dimension, stage))
        if proof is None or proof.status != "SUPPORTED":
            return False, "L4-FILTER-UNSUPPORTED"
    return True, "FILTERS_SUPPORTED"
