"""Tenant-scoped stable and versioned identity values."""

from dataclasses import dataclass


def _required(*values: str) -> None:
    if any(not value for value in values):
        raise ValueError("identity values must be non-empty")


@dataclass(frozen=True, slots=True)
class VersionedIdentity:
    organization_id: str
    stable_id: str
    version: int

    def __post_init__(self) -> None:
        _required(self.organization_id, self.stable_id)
        if self.version < 1:
            raise ValueError("version must be positive")


@dataclass(frozen=True, slots=True)
class ArtifactIdentity(VersionedIdentity):
    checksum: str

    def __post_init__(self) -> None:
        super().__post_init__()
        _required(self.checksum)


@dataclass(frozen=True, slots=True)
class RecordIdentity:
    organization_id: str
    collection: str
    record_key: str
    business_key: str | None = None
    source_record_reference: str | None = None

    def __post_init__(self) -> None:
        _required(self.organization_id, self.collection, self.record_key)
        if self.business_key is None and self.source_record_reference is None:
            raise ValueError("record requires a business key or source reference")


@dataclass(frozen=True, slots=True)
class DocumentIdentity:
    organization_id: str
    document_id: str
    source_asset_id: str | None = None

    def __post_init__(self) -> None:
        _required(self.organization_id, self.document_id)


@dataclass(frozen=True, slots=True)
class EntityIdentity:
    organization_id: str
    entity_id: str
    entity_type: str

    def __post_init__(self) -> None:
        _required(self.organization_id, self.entity_id)
        if self.entity_type not in {
            "CUSTOMER",
            "ORDER",
            "TICKET_COMPLAINT",
            "DOCUMENT",
            "DOCUMENT_MENTION",
        }:
            raise ValueError("unsupported entity type")


@dataclass(frozen=True, slots=True)
class EntityMemberIdentity:
    organization_id: str
    member_id: str
    member_version_id: str
    entity_id: str

    def __post_init__(self) -> None:
        _required(self.organization_id, self.member_id, self.member_version_id, self.entity_id)


@dataclass(frozen=True, slots=True)
class EntityRelationIdentity:
    organization_id: str
    relation_id: str
    version: int
    subject_id: str
    predicate: str
    object_id: str

    def __post_init__(self) -> None:
        _required(
            self.organization_id, self.relation_id, self.subject_id, self.predicate, self.object_id
        )
        if self.version < 1:
            raise ValueError("relation version must be positive")

    def require_endpoints(self, organization_id: str, endpoint_tenants: dict[str, str]) -> None:
        if organization_id != self.organization_id or any(
            endpoint_tenants.get(endpoint) != organization_id
            for endpoint in (self.subject_id, self.object_id)
        ):
            raise ValueError("relation endpoints must exist in the same organization")


@dataclass(frozen=True, slots=True)
class SemanticFactIdentity:
    organization_id: str
    fact_id: str
    fact_key: str

    def __post_init__(self) -> None:
        _required(self.organization_id, self.fact_id, self.fact_key)


__all__ = [
    "ArtifactIdentity",
    "DocumentIdentity",
    "EntityIdentity",
    "EntityMemberIdentity",
    "EntityRelationIdentity",
    "RecordIdentity",
    "SemanticFactIdentity",
    "VersionedIdentity",
]
