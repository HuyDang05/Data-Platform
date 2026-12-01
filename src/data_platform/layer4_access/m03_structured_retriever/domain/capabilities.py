"""Fail-closed capability proof evaluation for M03."""

from dataclasses import dataclass
from enum import StrEnum


class FilterDimension(StrEnum):
    ORGANIZATION = "ORGANIZATION"
    SCOPE = "SCOPE"
    ASSET = "ASSET"
    PRINCIPAL = "PRINCIPAL"
    PURPOSE = "PURPOSE"
    POLICY = "POLICY"
    SOURCE = "SOURCE"
    ROW = "ROW"
    FIELD = "FIELD"
    CLASSIFICATION = "CLASSIFICATION"


class CapabilityState(StrEnum):
    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    UNPROVEN = "UNPROVEN"
    NOT_READY = "NOT_READY"


class EnforcementPoint(StrEnum):
    PRE_LIMIT_PAGE = "PRE_LIMIT_PAGE"
    NONE = "NONE"


@dataclass(frozen=True, slots=True)
class FilterProof:
    dimension: FilterDimension
    state: CapabilityState
    enforcement_point: EnforcementPoint | str

    def __post_init__(self) -> None:
        point = EnforcementPoint(self.enforcement_point)
        object.__setattr__(self, "enforcement_point", point)
        if self.state is CapabilityState.SUPPORTED and point is not EnforcementPoint.PRE_LIMIT_PAGE:
            raise ValueError("SUPPORTED requires PRE_LIMIT_PAGE enforcement")


@dataclass(frozen=True, slots=True)
class CapabilityDecision:
    supported: bool
    blocking_dimensions: tuple[FilterDimension, ...]
    query_supported: bool
    selector_supported: bool
    allowlist_supported: bool
    max_limit: int = 100

    def __post_init__(self) -> None:
        if self.max_limit < 1 or self.max_limit > 100:
            raise ValueError("capability maximum is invalid")

    @classmethod
    def evaluate(
        cls,
        *,
        mandatory: tuple[FilterDimension, ...],
        proofs: tuple[FilterProof, ...],
        query_kind: str,
        query_families: tuple[str, ...],
        selector_mode: str,
        selector_modes: tuple[str, ...],
        requested_classifications: tuple[str, ...] = (),
        allowed_classifications: tuple[str, ...] = (),
    ) -> "CapabilityDecision":
        by_dimension: dict[FilterDimension, FilterProof] = {}
        for proof in proofs:
            if proof.dimension in by_dimension:
                raise ValueError("duplicate filter proof")
            by_dimension[proof.dimension] = proof
        blocking = tuple(
            dimension
            for dimension in mandatory
            if dimension not in by_dimension
            or by_dimension[dimension].state is not CapabilityState.SUPPORTED
            or by_dimension[dimension].enforcement_point is not EnforcementPoint.PRE_LIMIT_PAGE
        )
        query_supported = query_kind in query_families
        selector_supported = selector_mode in selector_modes
        allowlist_supported = set(requested_classifications) <= set(allowed_classifications)
        return cls(
            not blocking and query_supported and selector_supported and allowlist_supported,
            blocking,
            query_supported,
            selector_supported,
            allowlist_supported,
            100,
        )

    @staticmethod
    def effective_limit(*limits: int) -> int:
        if not limits or any(limit < 1 for limit in limits):
            raise ValueError("limits must be positive")
        return min(limits)


__all__ = [
    "CapabilityDecision",
    "CapabilityState",
    "EnforcementPoint",
    "FilterDimension",
    "FilterProof",
]
