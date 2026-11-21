"""Server-owned capability and profile constraints."""

from dataclasses import dataclass
from enum import StrEnum

from .errors import PlannerError, ReasonCode
from .filters import FilterSet
from .values import SelectorMode, VersionRef


class CapabilityState(StrEnum):
    AVAILABLE = "AVAILABLE"
    DEGRADED = "DEGRADED"
    NOT_READY = "NOT_READY"
    UNSUPPORTED = "UNSUPPORTED"


class CapabilityModality(StrEnum):
    CURATED = "CURATED"
    LEXICAL = "LEXICAL"
    DENSE = "DENSE"
    GRAPH = "GRAPH"
    LINEAGE = "LINEAGE"


@dataclass(frozen=True, slots=True)
class Capability:
    scope_key: str
    modality: CapabilityModality
    state: CapabilityState
    producer: VersionRef
    supported_dimensions: frozenset[str]
    selector_modes: frozenset[SelectorMode]
    profile_root: str | None = None
    model_id: str | None = None
    model_revision: str | None = None
    vocabulary_root: str | None = None
    limits: tuple[tuple[str, int], ...] = ()
    safe_detail_code: str | None = None

    def require_ready(self) -> None:
        if self.state not in {CapabilityState.AVAILABLE, CapabilityState.DEGRADED}:
            raise PlannerError(
                ReasonCode.UNSUPPORTED_CAPABILITY,
                f"{self.modality.value.lower()} capability is not ready",
                _owner(self.modality),
                "RETRY_AFTER_DEPENDENCY_READY",
            )

    def require_filters(self, filters: FilterSet) -> None:
        missing = filters.dimensions() - self.supported_dimensions
        if missing:
            raise PlannerError(
                ReasonCode.FILTER_UNSUPPORTED,
                "mandatory filter dimension is unsupported",
                _owner(self.modality),
                "RETRY_AFTER_DEPENDENCY_READY",
            )

    def require_selector(self, selector: SelectorMode) -> None:
        if selector not in self.selector_modes:
            raise PlannerError(
                ReasonCode.UNSUPPORTED_CAPABILITY,
                "snapshot selector is unsupported",
                _owner(self.modality),
                "RETRY_AFTER_DEPENDENCY_READY",
            )

    def require_text_profile(self) -> None:
        if self.modality == CapabilityModality.LEXICAL and not (
            self.profile_root and self.vocabulary_root
        ):
            raise PlannerError(
                ReasonCode.PROFILE_MISMATCH, "lexical profile is unavailable", "L3_M02"
            )
        if self.modality == CapabilityModality.DENSE and not (
            self.profile_root and self.model_id and self.model_revision
        ):
            raise PlannerError(
                ReasonCode.PROFILE_MISMATCH, "dense profile is unavailable", "L3_M02"
            )


def _owner(modality: CapabilityModality) -> str:
    return {
        CapabilityModality.CURATED: "L3_M01",
        CapabilityModality.LEXICAL: "L3_M02",
        CapabilityModality.DENSE: "L3_M02",
        CapabilityModality.GRAPH: "L3_M03",
        CapabilityModality.LINEAGE: "L3_M04",
    }[modality]


def capability_for(
    capabilities: tuple[Capability, ...], scope_key: str, modality: CapabilityModality
) -> Capability:
    matches = [
        item for item in capabilities if item.scope_key == scope_key and item.modality == modality
    ]
    if len(matches) != 1:
        raise PlannerError(
            ReasonCode.UNSUPPORTED_CAPABILITY,
            f"{modality.value.lower()} capability is absent",
            _owner(modality),
            "RETRY_AFTER_DEPENDENCY_READY",
        )
    return matches[0]


__all__ = ["Capability", "CapabilityModality", "CapabilityState", "capability_for"]
