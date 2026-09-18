"""PostgreSQL source adapter boundary."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from data_platform.layer1.application.ports.credentials import (
    ResolvedHttpCredential,
    ResolvedObjectStoreCredential,
    ResolvedPostgresqlCredential,
)
from data_platform.layer1.contracts.errors import ConnectorNotRegisteredError
from data_platform.layer1.domain.metadata import (
    AssetIssue,
    CanonicalAssetCandidateLike,
    CanonicalCapabilityAssetCandidate,
    CanonicalCapabilityMetadata,
    FileExternalIdentity,
    FileTechnicalObservation,
    IssueCode,
    IssueSeverity,
    TechnicalAssetObservation,
)
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    DiscoveryScope,
    FileDiscoveryScope,
)
from data_platform.layer1.domain.source import (
    FileCollectionConfiguration,
    ProtocolSourceConfiguration,
    SourceConfiguration,
    SourceType,
)


@dataclass(frozen=True, slots=True)
class ConnectionTestObservation:
    database_name: str
    server_version: str | None
    tested_at: datetime


@dataclass(frozen=True, slots=True)
class FileConnectionTestObservation:
    bucket: str
    root_prefix: str
    tested_at: datetime
    read_verification: str


@dataclass(frozen=True, slots=True)
class CapabilityConnectionTestObservation:
    profile: str
    tested_at: datetime
    server_identity: str | None = None


@dataclass(frozen=True, slots=True)
class FileDiscoveryIssue:
    """Provider-neutral, safe item failure emitted before run provenance is attached."""

    relative_path: str
    code: IssueCode
    severity: IssueSeverity
    safe_message: str
    retryable: bool | None = None

    def __post_init__(self) -> None:
        FileExternalIdentity(self.relative_path)
        if not 1 <= len(self.safe_message) <= 256:
            raise ValueError("file discovery issue message must contain 1-256 characters")


@dataclass(frozen=True, slots=True)
class FileDiscoveryScan:
    """Complete object-store scan before catalog transition classification."""

    observations: tuple[FileTechnicalObservation, ...]
    examined_count: int
    in_scope_count: int
    skipped_non_pdf_count: int
    warning_count: int
    invalid_count: int
    failed_item_count: int = 0
    present_relative_paths: frozenset[str] = frozenset()
    inconclusive_relative_paths: frozenset[str] = frozenset()
    issues: tuple[FileDiscoveryIssue, ...] = ()
    is_complete: bool = True

    def __post_init__(self) -> None:
        values = (
            self.examined_count,
            self.in_scope_count,
            self.skipped_non_pdf_count,
            self.warning_count,
            self.invalid_count,
            self.failed_item_count,
        )
        if any(value < 0 for value in values):
            raise ValueError("file scan counters must not be negative")
        if self.in_scope_count > self.examined_count:
            raise ValueError("in-scope count cannot exceed examined count")
        if len({item.identity for item in self.observations}) != len(self.observations):
            raise ValueError("file scan observations must have unique identities")
        for relative_path in self.present_relative_paths:
            FileExternalIdentity(relative_path)
        for relative_path in self.inconclusive_relative_paths:
            FileExternalIdentity(relative_path)
        if not self.inconclusive_relative_paths <= self.present_relative_paths:
            raise ValueError("inconclusive file paths must also be present")
        issue_keys = {(issue.relative_path, issue.code) for issue in self.issues}
        if len(issue_keys) != len(self.issues):
            raise ValueError("file scan issues must be unique by path and code")


@dataclass(frozen=True, slots=True)
class CapabilityDiscoveryIssue:
    """Located protocol issue emitted before run provenance is attached."""

    code: IssueCode
    severity: IssueSeverity
    safe_message: str
    subject_kind: str = "DOCUMENT"
    subject_reference: str = "openapi.yaml"
    document_location: str | None = None
    retryable: bool | None = None

    def __post_init__(self) -> None:
        if not 1 <= len(self.safe_message) <= 256:
            raise ValueError("capability discovery issue message must contain 1-256 characters")


@dataclass(frozen=True, slots=True)
class CapabilityDiscoveryScan:
    """Provider-neutral protocol observations with an explicit completeness claim."""

    observations: tuple[CanonicalCapabilityMetadata | CanonicalCapabilityAssetCandidate, ...]
    examined_count: int
    included_count: int
    excluded_count: int
    warning_count: int
    invalid_count: int
    issues: tuple[CapabilityDiscoveryIssue, ...] = ()
    is_complete: bool = True
    document_checksum: str | None = None
    raw_snapshot_ref: str | None = None
    service: dict[str, object] | None = None
    spec_document_requests: int = 0
    external_reference_requests: int = 0
    business_operation_requests: int = 0

    def __post_init__(self) -> None:
        counters = (
            self.examined_count,
            self.included_count,
            self.excluded_count,
            self.warning_count,
            self.invalid_count,
        )
        if any(value < 0 for value in counters):
            raise ValueError("capability scan counters must not be negative")
        if self.included_count + self.excluded_count > self.examined_count:
            raise ValueError("capability scope counts cannot exceed examined count")


class PostgresqlConnector(Protocol):
    def test_connection(
        self,
        configuration: SourceConfiguration,
        credential: ResolvedPostgresqlCredential,
        scope: DiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> ConnectionTestObservation: ...

    def collect_metadata(
        self,
        configuration: SourceConfiguration,
        credential: ResolvedPostgresqlCredential,
        scope: DiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> Sequence[TechnicalAssetObservation]: ...


class FileCollectionConnector(Protocol):
    def test_connection(
        self,
        configuration: FileCollectionConfiguration,
        credential: ResolvedObjectStoreCredential,
        scope: FileDiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> FileConnectionTestObservation: ...

    def collect_metadata(
        self,
        configuration: FileCollectionConfiguration,
        credential: ResolvedObjectStoreCredential,
        scope: FileDiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> FileDiscoveryScan: ...


class CapabilityConnector(Protocol):
    def test_connection(
        self,
        configuration: ProtocolSourceConfiguration,
        credential: ResolvedHttpCredential,
        scope: CapabilityDiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> CapabilityConnectionTestObservation: ...

    def collect_metadata(
        self,
        configuration: ProtocolSourceConfiguration,
        credential: ResolvedHttpCredential,
        scope: CapabilityDiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> CapabilityDiscoveryScan: ...


ConnectorFactory = Callable[[], object]


class ConnectorRegistry:
    """Resolve infrastructure connectors by source discriminator at the composition edge."""

    def __init__(self, factories: Mapping[SourceType, ConnectorFactory]) -> None:
        self._factories = dict(factories)

    def resolve(self, source_type: SourceType) -> object:
        factory = self._factories.get(source_type)
        if factory is None:
            raise ConnectorNotRegisteredError(source_type.value)
        return factory()


@dataclass(frozen=True, slots=True)
class ScanCounters:
    examined_count: int
    in_scope_count: int
    candidate_count: int
    added_count: int
    unchanged_count: int
    changed_count: int
    reactivated_count: int
    inconclusive_count: int
    missing_count: int
    skipped_non_pdf_count: int
    warning_count: int
    invalid_count: int
    failed_item_count: int

    def __post_init__(self) -> None:
        values = (
            self.examined_count,
            self.in_scope_count,
            self.candidate_count,
            self.added_count,
            self.unchanged_count,
            self.changed_count,
            self.reactivated_count,
            self.inconclusive_count,
            self.missing_count,
            self.skipped_non_pdf_count,
            self.warning_count,
            self.invalid_count,
            self.failed_item_count,
        )
        if any(value < 0 for value in values):
            raise ValueError("scan counters must not be negative")
        classified = (
            self.added_count
            + self.unchanged_count
            + self.changed_count
            + self.reactivated_count
            + self.inconclusive_count
        )
        if self.candidate_count != classified:
            raise ValueError("candidate count must equal identity transition counters")


@dataclass(frozen=True, slots=True)
class CompleteDiscoverySnapshot:
    source_type: SourceType
    configuration_version: int
    scope_version: int
    candidates: tuple[CanonicalAssetCandidateLike, ...]
    issues: tuple[AssetIssue, ...]
    present_identity_fingerprints: frozenset[str]
    inconclusive_identity_fingerprints: frozenset[str]
    scan_counters: ScanCounters
    completed_at: datetime
    profile: str | None = None
    raw_snapshot_ref: str | None = None
    is_complete: bool = True
    document_checksum: str | None = None
    service: dict[str, object] | None = None

    def __post_init__(self) -> None:
        if self.configuration_version < 1 or self.scope_version < 1:
            raise ValueError("snapshot versions must be positive")
        if self.completed_at.tzinfo is None or self.completed_at.utcoffset() is None:
            raise ValueError("snapshot completion must be timezone-aware")
        if not self.is_complete:
            raise ValueError("only a complete scan can create a discovery snapshot")
        if not self.inconclusive_identity_fingerprints <= self.present_identity_fingerprints:
            raise ValueError("inconclusive identities must also be present")
        if len({candidate.asset_id for candidate in self.candidates}) != len(self.candidates):
            raise ValueError("snapshot candidates must be unique")
        issue_keys = {(issue.run_id, issue.path_fingerprint, issue.code) for issue in self.issues}
        if len(issue_keys) != len(self.issues):
            raise ValueError("snapshot issues must be unique")
