"""Immutable tenant-bound graph identities."""

from dataclasses import dataclass


def _required(value: str, name: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{name} is required")
    return normalized


@dataclass(frozen=True, slots=True)
class TenantIdentity:
    organization_id: str

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "organization_id", _required(self.organization_id, "organization_id")
        )


@dataclass(frozen=True, slots=True)
class StableEntityIdentity(TenantIdentity):
    stable_id: str

    def __post_init__(self) -> None:
        TenantIdentity.__post_init__(self)
        object.__setattr__(self, "stable_id", _required(self.stable_id, "stable_id"))


@dataclass(frozen=True, slots=True)
class EntityVersionIdentity(StableEntityIdentity):
    snapshot_id: str
    snapshot_version: int
    snapshot_checksum: str

    def __post_init__(self) -> None:
        StableEntityIdentity.__post_init__(self)
        object.__setattr__(self, "snapshot_id", _required(self.snapshot_id, "snapshot_id"))
        if self.snapshot_version < 1 or len(self.snapshot_checksum) != 64:
            raise ValueError("entity version requires positive version and sha256 checksum")


@dataclass(frozen=True, slots=True)
class RelationIdentity(TenantIdentity):
    relation_id: str

    def __post_init__(self) -> None:
        TenantIdentity.__post_init__(self)
        object.__setattr__(self, "relation_id", _required(self.relation_id, "relation_id"))


@dataclass(frozen=True, slots=True)
class ManifestIdentity(TenantIdentity):
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str

    def __post_init__(self) -> None:
        TenantIdentity.__post_init__(self)
        for name in ("scope_key", "manifest_id"):
            object.__setattr__(self, name, _required(getattr(self, name), name))
        if self.manifest_version < 1 or len(self.manifest_checksum) != 64:
            raise ValueError("manifest identity is invalid")


@dataclass(frozen=True, slots=True)
class PageIdentity(TenantIdentity):
    route_id: str
    page_key: str

    def __post_init__(self) -> None:
        TenantIdentity.__post_init__(self)
        object.__setattr__(self, "route_id", _required(self.route_id, "route_id"))
        object.__setattr__(self, "page_key", _required(self.page_key, "page_key"))


__all__ = [
    "EntityVersionIdentity",
    "ManifestIdentity",
    "PageIdentity",
    "RelationIdentity",
    "StableEntityIdentity",
    "TenantIdentity",
]
