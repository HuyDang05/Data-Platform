"""Snapshot intents and exact serving bindings."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType

from .values import require_checksum, require_text


class SelectorMode(StrEnum):
    CURRENT = "CURRENT"
    PINNED_MANIFEST = "PINNED_MANIFEST"


@dataclass(frozen=True, slots=True)
class CurrentIntent:
    organization_id: str
    scope_key: str
    expected_head_token: str | None = None


@dataclass(frozen=True, slots=True)
class PinnedIntent:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    historical_access_reason: str
    permission_ref: str

    def __post_init__(self) -> None:
        require_checksum(self.manifest_checksum, "manifest checksum")
        if self.manifest_version < 1:
            raise ValueError("manifest version must be positive")


@dataclass(frozen=True, slots=True)
class VerifiedSnapshotBinding:
    binding_ref: str
    organization_id: str
    scope_key: str
    selector_mode: SelectorMode | str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str
    head_token: str
    store_projection_versions: Mapping[str, int] = field(default_factory=dict)
    attestation_ref: str = ""
    eligibility: str = "SERVING_ELIGIBLE"
    receipt_state: str = "COMPLETED"

    def __post_init__(self) -> None:
        object.__setattr__(self, "selector_mode", SelectorMode(self.selector_mode))
        for name in (
            "binding_ref",
            "organization_id",
            "scope_key",
            "manifest_id",
            "receipt_id",
            "head_token",
            "attestation_ref",
        ):
            require_text(getattr(self, name), name)
        if self.manifest_version < 1:
            raise ValueError("manifest version must be positive")
        require_checksum(self.manifest_checksum, "manifest checksum")
        require_checksum(self.receipt_checksum, "receipt checksum")
        if self.eligibility != "SERVING_ELIGIBLE" or self.receipt_state != "COMPLETED":
            raise ValueError("binding is not serving eligible")
        versions = dict(self.store_projection_versions)
        if not versions or len(versions) > 3 or any(value < 1 for value in versions.values()):
            raise ValueError("projection attestation is incomplete")
        object.__setattr__(self, "store_projection_versions", MappingProxyType(versions))


__all__ = ["CurrentIntent", "PinnedIntent", "SelectorMode", "VerifiedSnapshotBinding"]
