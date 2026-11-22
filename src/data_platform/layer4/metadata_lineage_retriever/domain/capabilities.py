"""Server-derived producer and filter capability proofs."""

from dataclasses import dataclass
from enum import StrEnum

from .errors import CapabilityUnavailable
from .values import VersionRef


class CapabilityState(StrEnum):
    AVAILABLE = "AVAILABLE"
    DEGRADED = "DEGRADED"
    NOT_READY = "NOT_READY"
    UNSUPPORTED = "UNSUPPORTED"


class FilterState(StrEnum):
    SUPPORTED_PRE_READ = "SUPPORTED_PRE_READ"
    UNSUPPORTED = "UNSUPPORTED"
    UNPROVEN = "UNPROVEN"
    NOT_READY = "NOT_READY"


@dataclass(frozen=True, slots=True)
class FilterProof:
    dimension: str
    state: FilterState | str
    producer: VersionRef

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", FilterState(self.state))


@dataclass(frozen=True, slots=True)
class CapabilityProof:
    producer: VersionRef
    state: CapabilityState | str
    operations: tuple[str, ...]
    selectors: tuple[str, ...]
    anchors: tuple[str, ...] = ()
    cursor_profile: str = "DISABLED"
    receipt_attestation: str = "ABSENT"

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", CapabilityState(self.state))

    def require(self, operation: str, selector: str, anchor: str | None = None) -> None:
        if (
            self.state is not CapabilityState.AVAILABLE
            or operation not in self.operations
            or selector not in self.selectors
        ):
            raise CapabilityUnavailable("producer operation is unavailable")
        if anchor is not None and anchor not in self.anchors:
            raise CapabilityUnavailable("producer anchor is unavailable")
        if (
            operation in {"RESOLVE_CURRENT", "VERIFY_PINNED", "REVALIDATE"}
            and self.receipt_attestation != "COMPLETE"
        ):
            raise CapabilityUnavailable("receipt attestation is incomplete")


def require_pre_read_filters(required: tuple[str, ...], proofs: tuple[FilterProof, ...]) -> None:
    by_dimension = {proof.dimension: proof.state for proof in proofs}
    if any(
        by_dimension.get(dimension) is not FilterState.SUPPORTED_PRE_READ for dimension in required
    ):
        raise CapabilityUnavailable("mandatory filter is not proven before read")


__all__ = [
    "CapabilityProof",
    "CapabilityState",
    "FilterProof",
    "FilterState",
    "require_pre_read_filters",
]
