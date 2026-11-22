"""Pre-traversal capability proof decisions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .errors import CapabilityError, ReasonCode
from .values import VersionRef, checksum


class FilterDimension(StrEnum):
    ORGANIZATION = "ORGANIZATION"
    SCOPE = "SCOPE"
    ENTITY_TYPE = "ENTITY_TYPE"
    RELATION_TYPE = "RELATION_TYPE"
    DIRECTION = "DIRECTION"
    ASSET = "ASSET"
    SOURCE = "SOURCE"
    DOCUMENT = "DOCUMENT"
    DOCUMENT_TYPE = "DOCUMENT_TYPE"
    CLASSIFICATION = "CLASSIFICATION"
    FIELD = "FIELD"
    ROW_POLICY = "ROW_POLICY"
    PURPOSE = "PURPOSE"


class ProofState(StrEnum):
    SUPPORTED_PRE_TRAVERSAL = "SUPPORTED_PRE_TRAVERSAL"
    UNSUPPORTED = "UNSUPPORTED"
    UNPROVEN = "UNPROVEN"
    NOT_READY = "NOT_READY"


@dataclass(frozen=True, slots=True)
class FilterProof:
    dimension: FilterDimension
    state: ProofState
    producer_contract_checksum: str
    safe_detail_code: str | None = None

    def __post_init__(self) -> None:
        checksum(self.producer_contract_checksum, "producer_contract_checksum")


@dataclass(frozen=True, slots=True)
class GraphCapability:
    producer: VersionRef
    state: str
    binding_proof: str
    edge_evidence: str
    cursor_profile: str

    def assert_executable(self, proofs: tuple[FilterProof, ...], *, has_cursor: bool) -> None:
        if self.state not in {"AVAILABLE", "DEGRADED"}:
            raise CapabilityError(ReasonCode.CAPABILITY_NOT_READY)
        if self.binding_proof != "REQUEST_SCOPED_PRODUCER_GUARANTEE":
            raise CapabilityError(ReasonCode.CAPABILITY_NOT_READY)
        if any(proof.state is not ProofState.SUPPORTED_PRE_TRAVERSAL for proof in proofs):
            raise CapabilityError(ReasonCode.FILTER_UNSUPPORTED)
        if has_cursor and self.cursor_profile != "SIGNED_FULL_CONTEXT":
            raise CapabilityError(ReasonCode.CURSOR_INVALID)


def validate_proofs(proofs: tuple[FilterProof, ...]) -> None:
    if not proofs:
        raise CapabilityError(ReasonCode.FILTER_UNSUPPORTED)
    dimensions = [proof.dimension for proof in proofs]
    if len(dimensions) != len(set(dimensions)):
        raise ValueError("filter proof dimensions must be unique")
    required = {
        FilterDimension.ORGANIZATION,
        FilterDimension.SCOPE,
        FilterDimension.ENTITY_TYPE,
        FilterDimension.RELATION_TYPE,
        FilterDimension.DIRECTION,
        FilterDimension.PURPOSE,
    }
    if not required.issubset(set(dimensions)):
        raise CapabilityError(ReasonCode.FILTER_UNSUPPORTED)


__all__ = ["FilterDimension", "FilterProof", "GraphCapability", "ProofState", "validate_proofs"]
