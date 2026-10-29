"""Fail-closed workflow and published-source bindings."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .errors import BindingError, ReferenceInactiveError
from .identifiers import binding_digest


@dataclass(frozen=True, slots=True)
class AdapterBinding:
    key: str
    version: str
    checksum: str


@dataclass(frozen=True, slots=True)
class SourceBinding:
    organization_id: str
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int
    reference_id: UUID
    asset_id: str
    adapter: AdapterBinding
    provider_asset_id: str
    provider_version: str
    data_kind: str

    def digest(self) -> str:
        return binding_digest(
            {
                "organization_id": self.organization_id,
                "source_id": self.source_id,
                "config_version_id": self.config_version_id,
                "manifest_id": self.manifest_id,
                "manifest_version": self.manifest_version,
                "reference_id": self.reference_id,
                "asset_id": self.asset_id,
                "adapter": self.adapter,
                "provider_asset_id": self.provider_asset_id,
                "provider_version": self.provider_version,
                "data_kind": self.data_kind,
            }
        )

    def require_mongodb(self) -> None:
        if self.data_kind != "MONGODB_DOCUMENTS" or "." not in self.provider_asset_id:
            raise BindingError("L2-M02-DATA-KIND-UNSUPPORTED")


@dataclass(frozen=True, slots=True)
class ReferenceAuthorization:
    status: str
    capabilities: frozenset[str]
    expires_at: datetime

    def require_active(self, now: datetime) -> None:
        if (
            self.status != "ACTIVE"
            or now >= self.expires_at
            or "READ_PUBLISHED_ASSET" not in self.capabilities
        ):
            raise ReferenceInactiveError()


def require_same_binding(expected: SourceBinding, actual: SourceBinding) -> None:
    if expected != actual:
        raise BindingError()


__all__ = [
    "AdapterBinding",
    "ReferenceAuthorization",
    "SourceBinding",
    "require_same_binding",
]
