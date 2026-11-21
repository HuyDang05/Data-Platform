"""Framework-free identities and immutable planning context values."""

from dataclasses import dataclass, field
from enum import StrEnum

from .errors import PlannerError, ReasonCode


class QueryKind(StrEnum):
    EXACT_ENTITY = "EXACT_ENTITY"
    STRUCTURED_FILTER = "STRUCTURED_FILTER"
    RELEVANT_TEXT = "RELEVANT_TEXT"
    TYPED_RELATIONSHIP = "TYPED_RELATIONSHIP"
    PROVENANCE = "PROVENANCE"
    AMBIGUOUS_IDENTITY = "AMBIGUOUS_IDENTITY"


class QueryMode(StrEnum):
    AUTO = "AUTO"
    STRUCTURED = "STRUCTURED"
    LEXICAL = "LEXICAL"
    DENSE = "DENSE"
    HYBRID = "HYBRID"
    GRAPH = "GRAPH"
    LINEAGE = "LINEAGE"


class EvidenceRequirement(StrEnum):
    FACT_ONLY = "FACT_ONLY"
    SOURCE_REQUIRED = "SOURCE_REQUIRED"
    PATH_REQUIRED = "PATH_REQUIRED"
    DISCOVERY_ONLY = "DISCOVERY_ONLY"


class EntityKind(StrEnum):
    CUSTOMER = "CUSTOMER"
    ORDER = "ORDER"
    TICKET_COMPLAINT = "TICKET_COMPLAINT"
    DOCUMENT_MENTION = "DOCUMENT_MENTION"
    MANIFEST = "MANIFEST"
    ARTIFACT = "ARTIFACT"
    CHUNK = "CHUNK"
    CLAIM = "CLAIM"
    CATALOG_OBJECT = "CATALOG_OBJECT"
    SOURCE_REFERENCE = "SOURCE_REFERENCE"


class SelectorMode(StrEnum):
    CURRENT = "CURRENT"
    PINNED_MANIFEST = "PINNED_MANIFEST"


@dataclass(frozen=True, slots=True)
class VersionRef:
    id: str
    version: int
    checksum: str

    def __post_init__(self) -> None:
        if not self.id or self.version < 1 or len(self.checksum) != 64:
            raise ValueError("version reference is invalid")


@dataclass(frozen=True, slots=True)
class ExactAnchor:
    kind: EntityKind
    stable_id: str
    scope_key: str
    producer_step_id: str | None = None

    def __post_init__(self) -> None:
        if not self.stable_id or not self.scope_key:
            raise ValueError("exact anchor requires stable id and scope")


@dataclass(frozen=True, slots=True)
class QuerySemantics:
    kind: QueryKind
    mode: QueryMode
    evidence: EvidenceRequirement
    anchor: ExactAnchor | None = None
    target_anchor: ExactAnchor | None = None
    query_checksum: str | None = None
    entity_types: tuple[str, ...] = ()
    relation_types: tuple[str, ...] = ()
    direction: str | None = None

    def __post_init__(self) -> None:
        anchored = {QueryKind.EXACT_ENTITY, QueryKind.TYPED_RELATIONSHIP, QueryKind.PROVENANCE}
        if self.kind in anchored and self.anchor is None:
            raise ValueError("query requires an exact anchor")
        if self.kind == QueryKind.RELEVANT_TEXT and (
            self.query_checksum is None or len(self.query_checksum) != 64
        ):
            raise ValueError("relevant text requires a safe checksum")
        if self.kind == QueryKind.AMBIGUOUS_IDENTITY and self.anchor is not None:
            raise ValueError("ambiguous identity cannot be anchored")


@dataclass(frozen=True, slots=True)
class SnapshotBinding:
    binding_ref: str
    organization_id: str
    scope_key: str
    selector_mode: SelectorMode
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str
    head_token: str | None = None
    projection_versions: tuple[tuple[str, int], ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not all(
            (
                self.binding_ref,
                self.organization_id,
                self.scope_key,
                self.manifest_id,
                self.receipt_id,
            )
        ):
            raise PlannerError(
                ReasonCode.SNAPSHOT_UNUSABLE, "snapshot identity is incomplete", "L3_M04"
            )
        if (
            self.manifest_version < 1
            or len(self.manifest_checksum) != 64
            or len(self.receipt_checksum) != 64
        ):
            raise PlannerError(
                ReasonCode.SNAPSHOT_UNUSABLE, "snapshot integrity is invalid", "L3_M04"
            )


def validate_bindings(organization_id: str, bindings: tuple[SnapshotBinding, ...]) -> None:
    if not bindings or len(bindings) > 4:
        raise PlannerError(
            ReasonCode.SNAPSHOT_UNUSABLE, "snapshot binding count is invalid", "L3_M04"
        )
    scopes: set[str] = set()
    for binding in bindings:
        if binding.organization_id != organization_id or binding.scope_key in scopes:
            raise PlannerError(
                ReasonCode.SNAPSHOT_UNUSABLE, "snapshot scope or organization differs", "L3_M04"
            )
        scopes.add(binding.scope_key)


__all__ = [
    "EntityKind",
    "EvidenceRequirement",
    "ExactAnchor",
    "QueryKind",
    "QueryMode",
    "QuerySemantics",
    "SelectorMode",
    "SnapshotBinding",
    "VersionRef",
    "validate_bindings",
]
