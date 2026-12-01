"""Provider-neutral production facade for Layer 1 management and durable runs."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

from sqlalchemy import and_, func, or_, select

from data_platform.foundation.infrastructure.db.session import DatabaseRuntime
from data_platform.layer1_integration.contracts.v2 import PublishedFileSnapshotV2
from data_platform.layer1_integration.m01_source_registry.application.commands.register_source import (
    RegisterSource,
)
from data_platform.layer1_integration.m01_source_registry.application.models import (
    AccessContext,
    CommandMetadata,
    ConfigurationInput,
    RegisterSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorReader,
    OwnerFact,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer1_integration.m01_source_registry.application.projections import (
    SourceFilter,
)
from data_platform.layer1_integration.m01_source_registry.application.queries.sources import (
    ListSources,
)
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    DisplayName,
    OwnerId,
    SourceKey,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.credentials import (
    EncryptedFileCredentialVault,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.m03_gateway import (
    SqlM03SourcePublicationParticipant,
    SqlM03SourceRegistryGateway,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    AuditEventRow as SourceAuditEventRow,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    ConfigVersionRow,
    SourceRow,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.query_repository import (
    SqlSourceQueryRepository,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.unit_of_work import (
    SqlUnitOfWork,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.uuid7 import (
    SystemUuid7Generator,
)
from data_platform.layer1_integration.m02_connector_adapters.application.descriptor_reader import (
    CatalogDescriptorReader,
)
from data_platform.layer1_integration.m02_connector_adapters.application.runtime_registry import (
    ConnectorRuntimeBinding,
    ConnectorRuntimeRegistry,
    ConnectorRuntimeUnavailable,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterBinding,
    AdapterCapability,
    AdapterDescriptor,
    AdapterPin,
    AdapterStatus,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    SourceType as AdapterSourceType,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.drive_traversal import (
    DriveTraversalCheckpointV1,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.registry import AdapterCatalog
from data_platform.layer1_integration.m03_validation_discovery.application.commands.build_candidate import (
    build_candidate,
)
from data_platform.layer1_integration.m03_validation_discovery.application.durable_workflow import (
    DurableRunCoordinator,
)
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1 import (
    AdapterPinV1,
    CanonicalAttributesV1,
    ConnectorReadReferenceV1,
    EventEnvelopeV1,
    M03PublicationFactV1,
    ManifestPublishedPayloadV1,
    PublishedAssetV1,
    SanitizedScopeV1,
    SourceManifestV1,
)
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1.manifests import (
    CanonicalItemV1,
    InlineStructureV1,
    ManifestProvenanceV1,
)
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1.references import (
    PublicConnectionV1,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.asset_policy import (
    ELIGIBILITY_POLICY_VERSION,
    evaluate_asset,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.runs import RunAggregate
from data_platform.layer1_integration.m03_validation_discovery.domain.values import (
    AdapterSnapshot,
    ExecutionBudget,
    RunSnapshot,
    RunState,
)
from data_platform.layer1_integration.m03_validation_discovery.infrastructure.artefacts import (
    SqlImmutableArtefactStore,
)
from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db.artefact_repository import (
    SqlArtefactRepository,
)
from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db.drive_checkpoint_store import (
    SqlDriveCheckpointStore,
)
from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db.models import (
    AuditEventRow,
    CandidateReviewRow,
    CommandReceiptRow,
    DiscoveryRunRow,
    ManifestCandidateRow,
    OutboxEventRow,
    ReadReferenceRow,
    SourceManifestRow,
    ValidationRunRow,
)

MONGODB_ADAPTER_CHECKSUM = hashlib.sha256(b"mongodb-metadata-adapter:1.0.0").hexdigest()
GOOGLE_DRIVE_ADAPTER_CHECKSUM = hashlib.sha256(b"google-drive-metadata-adapter:1.0.0").hexdigest()
MONGODB_FACADE_COMPATIBILITY_REMOVAL = "2.0"
# Compatibility re-export for callers that historically imported this enum from the facade.
SourceType = AdapterSourceType


def _optional_uuid(value: str | None) -> UUID | None:
    if not value:
        return None
    try:
        return UUID(value)
    except ValueError:
        return None


def _audit_position(cursor: str | None) -> tuple[datetime, UUID] | None:
    if not cursor:
        return None
    occurred, separator, event = cursor.rpartition("|")
    try:
        if not separator:
            raise ValueError("cursor separator")
        return datetime.fromisoformat(occurred), UUID(event)
    except ValueError as error:
        raise ValueError("audit cursor is invalid") from error


def _audit_projection(row: Any, module: str) -> dict[str, Any]:
    """Safe audit row: identifiers, action, outcome and the reviewed reason only."""
    metadata = getattr(row, "metadata_json", None)
    if metadata is None:
        metadata = getattr(row, "safe_metadata", None) or {}
    actor = getattr(row, "principal_id", None) or metadata.get("actor")
    reason = getattr(row, "reason", None) or metadata.get("reason")
    return {
        "audit_id": str(row.event_id),
        "layer": "L1",
        "module": module,
        "actor": actor,
        "action": row.action,
        "resource": str(row.source_id or ""),
        "resource_kind": "SOURCE" if row.source_id else None,
        "timestamp": row.occurred_at.isoformat(),
        "correlation_id": str(row.correlation_id),
        "request_id": str(row.request_id) if getattr(row, "request_id", None) else None,
        "outcome": row.result,
        "reason": reason,
    }


class ManagementConflict(ValueError):
    status = 409

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class _MetadataRuntime(Protocol):
    def validate(self) -> tuple[tuple[object, ...], Any | None]: ...
    def discover(self, cursor: str | None = None, page_size: int = 100) -> Any: ...
    def close(self) -> None: ...


class _CheckpointedMetadataRuntime(Protocol):
    def initial_checkpoint(self) -> DriveTraversalCheckpointV1: ...
    def discover_checkpoint(
        self, checkpoint: DriveTraversalCheckpointV1, *, page_size: int = 100
    ) -> Any: ...


def mongodb_descriptor_reader() -> CatalogDescriptorReader:
    descriptor = AdapterDescriptor(
        key="mongodb-metadata",
        version="1.0.0",
        source_type=AdapterSourceType.MONGODB,
        checksum=MONGODB_ADAPTER_CHECKSUM,
        status=AdapterStatus.ENABLED,
        capabilities=frozenset(
            {AdapterCapability.VALIDATE_CONNECTION, AdapterCapability.DISCOVER_STRUCTURE}
        ),
        supported_config_versions=frozenset({"1.0"}),
    )
    return CatalogDescriptorReader(AdapterCatalog((AdapterBinding(descriptor, object),)))


class _RequestOwnerDirectory:
    def __init__(self, organization_id: str, owner_ids: frozenset[str]) -> None:
        self._organization_id, self._owner_ids = organization_id, owner_ids

    def get_owner(self, owner_id: str) -> OwnerFact | None:
        if owner_id not in self._owner_ids:
            return None
        return OwnerFact(owner_id, self._organization_id, True)


class Layer1ManagementFacade:
    """Maps browser-safe management requests to the canonical M01 and M03 modules."""

    def __init__(
        self,
        database: DatabaseRuntime,
        vault: EncryptedFileCredentialVault,
        durable_runs: DurableRunCoordinator,
        runtime_registry: ConnectorRuntimeRegistry,
        descriptor_reader: AdapterDescriptorReader | None = None,
    ) -> None:
        self._database = database
        self._vault = vault
        self._runs = durable_runs
        self._m03_source = SqlM03SourceRegistryGateway(database.session_factory)
        self._drive_checkpoints = SqlDriveCheckpointStore(database.session_factory)
        self._runtimes = runtime_registry
        self._descriptors = descriptor_reader or self._descriptor_reader(runtime_registry)

        def new_uow() -> SqlUnitOfWork:
            return SqlUnitOfWork(database.session_factory)

        self._uow_factory = cast(UnitOfWorkFactory, new_uow)
        self._list = ListSources(self._uow_factory)

    def list_sources(
        self,
        organization_id: str,
        principal_id: str,
        roles: frozenset[str],
        page_size: int,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        context = self._context(organization_id, principal_id, roles)
        page = self._list.execute(
            SourceFilter(organization_id=organization_id, page_size=page_size, cursor=cursor),
            context,
        )
        source_ids = tuple(item.source_id for item in page.items)
        validation_by_source: dict[UUID, ValidationRunRow] = {}
        discovery_by_source: dict[UUID, DiscoveryRunRow] = {}
        if source_ids:
            with self._database.session_factory() as session:
                validations = session.scalars(
                    select(ValidationRunRow)
                    .where(
                        ValidationRunRow.organization_id == organization_id,
                        ValidationRunRow.source_id.in_(source_ids),
                    )
                    .order_by(ValidationRunRow.queued_at.desc())
                )
                discoveries = session.scalars(
                    select(DiscoveryRunRow)
                    .where(
                        DiscoveryRunRow.organization_id == organization_id,
                        DiscoveryRunRow.source_id.in_(source_ids),
                    )
                    .order_by(DiscoveryRunRow.queued_at.desc())
                )
                for validation_row in validations:
                    validation_by_source.setdefault(validation_row.source_id, validation_row)
                for discovery_row in discoveries:
                    discovery_by_source.setdefault(discovery_row.source_id, discovery_row)

        published_versions: dict[UUID, int] = {}
        if source_ids:
            with self._database.session_factory() as session:
                for source_id, version in session.execute(
                    select(SourceManifestRow.source_id, SourceManifestRow.manifest_version).where(
                        SourceManifestRow.organization_id == organization_id,
                        SourceManifestRow.source_id.in_(source_ids),
                        SourceManifestRow.status == "CURRENT",
                    )
                ).all():
                    published_versions[source_id] = int(version)

        items: list[dict[str, Any]] = []
        for item in page.items:
            validation = validation_by_source.get(item.source_id)
            discovery = discovery_by_source.get(item.source_id)
            connector_key = self._connector_key(item.source_type.value)
            latest = discovery or validation
            items.append(
                {
                    "source_id": str(item.source_id),
                    "source_key": item.source_key,
                    "display_name": item.display_name,
                    "connector_key": connector_key,
                    "connector_name": connector_key,
                    "lifecycle": item.lifecycle.value,
                    "validation_state": validation.state if validation else "NOT_RUN",
                    "discovery_state": discovery.state if discovery else "NOT_RUN",
                    "last_run": self._iso(latest.queued_at) if latest else None,
                    "publication_state": (
                        "PUBLISHED" if item.source_id in published_versions else "NOT_PUBLISHED"
                    ),
                    "published_version": published_versions.get(item.source_id),
                    "technical_owner_id": item.technical_owner_id,
                    "business_owner_id": item.business_owner_id,
                    "updated_at": item.updated_at.isoformat(),
                    "allowed_actions": self._source_actions(
                        self._runtime_available(connector_key), validation, discovery
                    ),
                }
            )
        return items, page.next_cursor

    def dashboard_summary(self, organization_id: str) -> dict[str, Any]:
        """Compose organization-scoped operational counts without inventing missing signals."""
        with self._database.session_factory() as session:
            sources = list(
                session.execute(
                    select(SourceRow).where(SourceRow.organization_id == organization_id)
                ).scalars()
            )
            validation_rows = list(
                session.execute(
                    select(ValidationRunRow).where(
                        ValidationRunRow.organization_id == organization_id
                    )
                ).scalars()
            )
            discovery_rows = list(
                session.execute(
                    select(DiscoveryRunRow).where(
                        DiscoveryRunRow.organization_id == organization_id
                    )
                ).scalars()
            )
            candidates = list(
                session.execute(
                    select(ManifestCandidateRow)
                    .where(ManifestCandidateRow.organization_id == organization_id)
                    .order_by(ManifestCandidateRow.created_at.desc())
                ).scalars()
            )
            latest_candidates: dict[UUID, ManifestCandidateRow] = {}
            for candidate in candidates:
                latest_candidates.setdefault(candidate.source_id, candidate)
            eligibility: dict[str, int] = {}
            for candidate in latest_candidates.values():
                for asset in self._candidate_assets(session, candidate):
                    state = str(asset["eligibility_state"])
                    eligibility[state] = eligibility.get(state, 0) + 1
            recent_rows = list(
                session.execute(
                    select(AuditEventRow)
                    .where(AuditEventRow.organization_id == organization_id)
                    .order_by(AuditEventRow.occurred_at.desc())
                    .limit(10)
                ).scalars()
            )
            source_ids = [source.source_id for source in sources]
            manifest_states: dict[str, int] = (
                {
                    str(status): int(count)
                    for status, count in session.execute(
                        select(SourceManifestRow.status, func.count())
                        .where(SourceManifestRow.source_id.in_(source_ids))
                        .group_by(SourceManifestRow.status)
                    ).all()
                }
                if source_ids
                else {}
            )

        def counts(values: list[Any], field: str) -> dict[str, int]:
            result: dict[str, int] = {}
            for value in values:
                key = str(getattr(value, field))
                result[key] = result.get(key, 0) + 1
            return result

        run_rows = [*validation_rows, *discovery_rows]
        return {
            "source_summary": {
                "status": "AVAILABLE",
                "total": len(sources),
                "by_lifecycle": counts(sources, "lifecycle"),
            },
            "run_summary": {
                "status": "AVAILABLE",
                "total": len(run_rows),
                "by_state": counts(run_rows, "state"),
                "validation_by_state": counts(validation_rows, "state"),
                "discovery_by_state": counts(discovery_rows, "state"),
            },
            "manifest_summary": {
                "status": "AVAILABLE",
                "current": int(manifest_states.get("CURRENT", 0)),
                "total": sum(manifest_states.values()),
                "by_status": manifest_states,
            },
            "asset_summary": {
                "status": "AVAILABLE",
                "total": sum(eligibility.values()),
                "by_eligibility": eligibility,
            },
            "approval_summary": {
                "status": "AVAILABLE",
                "awaiting_review": sum(
                    candidate.state in {"READY", "PENDING_APPROVAL"} for candidate in candidates
                ),
                "approved_not_published": sum(
                    candidate.state == "APPROVED" for candidate in candidates
                ),
            },
            # This read model observes no broker/worker; platform health is owned by GET /health
            # (and the Layer 2/3/4 readiness routes), never inferred here.
            "platform_health": {
                "status": "NOT_OBSERVED",
                "source": "/health",
                "detail": "Platform health is reported by GET /health, not by this read model.",
            },
            "recent_activity": [
                {
                    "timestamp": row.occurred_at.isoformat(),
                    "action": row.action,
                    "resource": str(row.source_id or ""),
                    "outcome": row.result,
                    "correlation_id": str(row.correlation_id),
                }
                for row in recent_rows
            ],
        }

    def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
        connector_key = str(body.get("connector_key", ""))
        binding = self._runtimes.for_connector(connector_key)
        organization_id = str(body["organization_id"])
        actor = str(body["requested_by"])
        roles = frozenset(
            item.strip() for item in str(body.get("roles", "")).split(",") if item.strip()
        )
        owner_id = str(body["technical_owner_id"]).strip()
        business_owner_id = str(body["business_owner_id"]).strip()
        if not owner_id or not business_owner_id:
            raise ValueError("technical and business owners are required")
        register = RegisterSource(
            self._uow_factory,
            _RequestOwnerDirectory(organization_id, frozenset({owner_id, business_owner_id})),
            self._vault,
            SystemUuid7Generator(),
            self._descriptors,
        )
        context = self._context(organization_id, actor, roles)
        result = register.execute(
            RegisterSourceInput(
                source_key=SourceKey.parse(str(body["source_key"])),
                display_name=DisplayName.parse(str(body["display_name"])),
                configuration=cast(ConfigurationInput, binding.parse_configuration(body)),
                technical_owner_id=OwnerId(owner_id),
                business_owner_id=OwnerId(business_owner_id),
            ),
            CommandMetadata(
                context=context,
                idempotency_key=str(body["idempotency_key"]),
                occurred_at=datetime.now(UTC),
            ),
        )
        return self.source(str(result.body["source_id"]), organization_id)

    def source(self, source_id: str, organization_id: str = "") -> dict[str, Any]:
        identifier = UUID(source_id)
        with self._database.session_factory() as session:
            source = session.get(SourceRow, identifier)
            if source is None or (organization_id and source.organization_id != organization_id):
                raise LookupError("source was not found")
            query = SqlSourceQueryRepository(session)
            history = list(query.config_history(source.organization_id, identifier))
            validation = self._latest_run(session, ValidationRunRow, identifier)
            discovery = self._latest_run(session, DiscoveryRunRow, identifier)
            assets = self._latest_assets(session, identifier)
            activity = [
                asdict(item) for item in query.audit_history(source.organization_id, identifier)
            ]
        connector_key = {
            "MONGODB": "mongodb",
            "POSTGRESQL": "postgresql",
            "S3_COMPATIBLE": "s3-compatible",
            "GOOGLE_DRIVE": "google-drive",
        }.get(source.source_type, source.source_type.lower())
        return {
            "source_id": str(source.source_id),
            "source_key": source.source_key,
            "display_name": source.display_name,
            "connector_key": connector_key,
            "connector_name": connector_key,
            "lifecycle": source.lifecycle,
            "validation_state": validation.state if validation else "NOT_RUN",
            "discovery_state": discovery.state if discovery else "NOT_RUN",
            "last_run": self._iso((discovery or validation).queued_at)
            if discovery or validation
            else None,
            "technical_owner_id": source.technical_owner_id,
            "business_owner_id": source.business_owner_id,
            "updated_at": self._iso(source.updated_at),
            "credential_ref": str(history[-1]["credential_ref_id"]) if history else "",
            "configuration": history[-1] if history else {},
            "configuration_versions": history,
            "allowed_actions": self._source_actions(
                self._runtime_available(connector_key), validation, discovery
            ),
            "assets": assets,
            "activity": [self._json_safe(item) for item in activity],
            "publication_state": self._publication_state(identifier),
        }

    def request_run(self, source_id: str, kind: str, context: dict[str, Any]) -> dict[str, Any]:
        try:
            durable_kind = {"validate": "validation", "discover": "discovery"}[kind]
        except KeyError as error:
            raise ValueError("unknown run action") from error
        source_uuid = UUID(source_id)
        organization_id = str(context["organization_id"])
        with self._database.session_factory() as session:
            config = session.scalar(
                select(ConfigVersionRow)
                .where(
                    ConfigVersionRow.source_id == source_uuid,
                    ConfigVersionRow.organization_id == organization_id,
                )
                .order_by(ConfigVersionRow.version_no.desc())
                .limit(1)
            )
            if config is None or config.adapter_pin is None:
                raise LookupError("source configuration was not found")
            connector_key = self._connector_key(config.source_type)
            pin = AdapterSnapshot(**config.adapter_pin, connector_key=connector_key)
            binding = self._runtimes.resolve_exact(
                connector_key,
                AdapterPin(pin.key, pin.version, pin.checksum),
            )
        now = datetime.now(UTC)
        snapshot = RunSnapshot(
            organization_id,
            source_uuid,
            config.config_version_id,
            config.canonical_hash,
            pin,
            binding.policy_version,
            ExecutionBudget(max_pages=100, max_items=100_000, max_bytes=50_000_000),
            now,
        )
        run_id = uuid4()
        persisted = self._runs.request(
            durable_kind, snapshot, run_id, str(context["idempotency_key"])
        )
        return self.run(str(persisted), organization_id)

    def run(self, run_id: str, organization_id: str = "") -> dict[str, Any]:
        identifier = UUID(run_id)
        for kind in ("validation", "discovery"):
            run = self._runs.get(kind, identifier)
            if run is not None:
                if organization_id and run.snapshot.organization_id != organization_id:
                    raise LookupError("run was not found")
                return self._run_projection(kind, run)
        raise LookupError("run was not found")

    def list_runs(self, organization_id: str = "") -> tuple[list[dict[str, Any]], str | None]:
        with self._database.session_factory() as session:
            values: list[dict[str, Any]] = []
            for kind, row_type in (("validate", ValidationRunRow), ("discover", DiscoveryRunRow)):
                statement = select(row_type)
                if organization_id:
                    statement = statement.where(row_type.organization_id == organization_id)
                rows = session.execute(
                    statement.order_by(row_type.queued_at.desc()).limit(100)
                ).scalars()
                values.extend(self._row_projection(kind, row) for row in rows)
        values.sort(key=lambda item: str(item["created_at"]), reverse=True)
        return values, None

    def list_assets(self, organization_id: str = "") -> tuple[list[dict[str, Any]], str | None]:
        with self._database.session_factory() as session:
            statement = select(ManifestCandidateRow)
            if organization_id:
                statement = statement.where(ManifestCandidateRow.organization_id == organization_id)
            rows = session.execute(
                statement.order_by(ManifestCandidateRow.created_at.desc())
            ).scalars()
            assets = [asset for row in rows for asset in self._candidate_assets(session, row)]
        return assets, None

    def asset(self, asset_id: str, organization_id: str = "") -> dict[str, Any]:
        items, _ = self.list_assets(organization_id)
        for item in items:
            if item["asset_id"] == asset_id:
                return item
        raise LookupError("asset was not found")

    def list_candidates(
        self,
        organization_id: str = "",
        cursor: str | None = None,
        page_size: int = 50,
    ) -> tuple[list[dict[str, Any]], str | None]:
        bounded = max(1, min(page_size, 200))
        with self._database.session_factory() as session:
            statement = select(ManifestCandidateRow)
            if organization_id:
                statement = statement.where(ManifestCandidateRow.organization_id == organization_id)
            if cursor:
                try:
                    padded = cursor + "=" * (-len(cursor) % 4)
                    created_at_text, candidate_id_text = json.loads(
                        base64.urlsafe_b64decode(padded).decode()
                    )
                    created_at = datetime.fromisoformat(str(created_at_text))
                    candidate_id = UUID(str(candidate_id_text))
                except (
                    ValueError,
                    TypeError,
                    UnicodeDecodeError,
                    binascii.Error,
                    json.JSONDecodeError,
                ) as error:
                    raise ValueError("candidate cursor is invalid") from error
                statement = statement.where(
                    or_(
                        ManifestCandidateRow.created_at < created_at,
                        and_(
                            ManifestCandidateRow.created_at == created_at,
                            ManifestCandidateRow.candidate_id < candidate_id,
                        ),
                    )
                )
            rows = session.execute(
                statement.order_by(
                    ManifestCandidateRow.created_at.desc(),
                    ManifestCandidateRow.candidate_id.desc(),
                ).limit(bounded + 1)
            ).scalars()
            selected = list(rows)
            has_more = len(selected) > bounded
            selected = selected[:bounded]
            values = [self._candidate_list_projection(session, row) for row in selected]
        next_cursor = None
        if has_more and selected:
            material = json.dumps(
                [selected[-1].created_at.isoformat(), str(selected[-1].candidate_id)],
                separators=(",", ":"),
            ).encode()
            next_cursor = base64.urlsafe_b64encode(material).decode().rstrip("=")
        return values, next_cursor

    def candidate(self, candidate_id: str, organization_id: str = "") -> dict[str, Any]:
        with self._database.session_factory() as session:
            row = session.get(ManifestCandidateRow, UUID(candidate_id))
            if row is None or (organization_id and row.organization_id != organization_id):
                raise LookupError("candidate was not found")
            return self._candidate_projection(session, row)

    def publish(
        self,
        candidate_id: str,
        *,
        actor: str,
        reason: str,
        expected_version: int,
        idempotency_key: str,
        organization_id: str = "thesis-org",
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        if not idempotency_key.strip() or not reason.strip():
            raise ValueError("publication idempotency key and reason are required")
        request = {
            "candidate_id": candidate_id,
            "expected_version": expected_version,
            "reason": reason,
        }
        request_hash = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        now = datetime.now(UTC)
        with self._database.session_factory.begin() as session:
            existing = session.scalar(
                select(CommandReceiptRow).where(
                    CommandReceiptRow.organization_id == organization_id,
                    CommandReceiptRow.command_kind == "PUBLISH_CANDIDATE",
                    CommandReceiptRow.key == idempotency_key,
                )
            )
            if existing is not None:
                if existing.request_hash != request_hash:
                    raise ManagementConflict(
                        "M03-IDEMPOTENCY-CONFLICT", "idempotency key payload differs"
                    )
                return {**existing.result, "replayed": True}
            row = self._locked_candidate(session, candidate_id, organization_id)
            if row.state != "APPROVED":
                raise ManagementConflict(
                    "M03-CANDIDATE-NOT-APPROVED", "candidate approval is required"
                )
            if self._unresolved_assets(session, row):
                raise ManagementConflict(
                    "M03-ELIGIBILITY-REVIEW-REQUIRED", "all reviews must be resolved"
                )
            discovery = session.get(DiscoveryRunRow, row.discovery_run_id)
            source = session.get(SourceRow, row.source_id)
            config = session.get(ConfigVersionRow, row.config_version_id)
            if discovery is None or discovery.state != "SUCCEEDED":
                raise ManagementConflict(
                    "M03-PUBLICATION-GATE-FAILED", "successful discovery is required"
                )
            if source is None or config is None or source.organization_id != organization_id:
                raise LookupError("candidate was not found")
            if source.lifecycle in {"DISABLED", "ARCHIVED"} or config.source_id != source.source_id:
                raise ManagementConflict(
                    "M03-BINDING-INVALID", "source/config binding is no longer active"
                )
            current = session.scalar(
                select(SourceManifestRow)
                .where(
                    SourceManifestRow.organization_id == organization_id,
                    SourceManifestRow.source_id == row.source_id,
                    SourceManifestRow.status == "CURRENT",
                )
                .with_for_update()
            )
            current_version = current.manifest_version if current else 0
            if expected_version != current_version:
                raise ManagementConflict("M03-STALE-CANDIDATE", "manifest version has changed")
            assets = [
                item
                for item in self._candidate_assets(session, row)
                if item["eligibility_state"] == "ELIGIBLE"
            ]
            if not assets:
                raise ManagementConflict(
                    "M03-NO-ELIGIBLE-ASSETS", "candidate has no eligible assets"
                )
            adapter = dict(discovery.adapter_snapshot)
            fact = M03PublicationFactV1(
                organization_id=organization_id,
                source_id=row.source_id,
                config_version_id=row.config_version_id,
                validation_run_id=discovery.validation_run_id,
                discovery_run_id=discovery.run_id,
                candidate_id=row.candidate_id,
                candidate_observed_at=row.created_at,
                config_hash=discovery.config_hash,
                structure_fingerprint=row.fingerprint,
                change_type=cast(Any, row.change_type),
                adapter_pin=AdapterPinV1(
                    key=adapter["key"], version=adapter["version"], checksum=adapter["checksum"]
                ),
                adapter_status="ENABLED",
                validation_policy_version=discovery.policy_version,
                discovery_policy_version=discovery.policy_version,
                breaking_acknowledgement_required=row.change_type == "BREAKING",
                breaking_acknowledged=True,
            )
            SqlM03SourcePublicationParticipant().prepare(fact, session)
            if current is not None:
                current.status, current.superseded_at = "SUPERSEDED", now
                active_reference = session.scalar(
                    select(ReadReferenceRow)
                    .where(
                        ReadReferenceRow.organization_id == organization_id,
                        ReadReferenceRow.source_id == row.source_id,
                        ReadReferenceRow.status == "ACTIVE",
                    )
                    .with_for_update()
                )
                if active_reference is not None:
                    active_reference.status = "REVOKED"
                    active_reference.aggregate_version += 1
                    active_reference.terminal_reason = "REPLACED"
                # PostgreSQL partial unique indexes are checked when the INSERT is
                # issued. Persist the supersession/revocation before inserting the
                # replacement CURRENT manifest and ACTIVE reference.
                session.flush()
            manifest_id, reference_id, receipt_id = uuid4(), uuid4(), uuid4()
            version = current_version + 1
            scope = self._sanitized_scope(getattr(config, "scope", {}))
            adapter_pin = AdapterPinV1(
                key=adapter["key"],
                version=adapter["version"],
                checksum=adapter["checksum"],
            )
            canonical_items = tuple(
                self._canonical_item(item, index) for index, item in enumerate(assets)
            )
            structure_bytes = json.dumps(
                [item.model_dump(mode="json", by_alias=True) for item in canonical_items],
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
            source_type = str(
                getattr(source, "source_type", "")
                or ("GOOGLE_DRIVE" if adapter["key"].startswith("google-drive") else "MONGODB")
            )
            manifest = SourceManifestV1(
                manifest_id=manifest_id,
                manifest_version=version,
                organization_id=organization_id,
                source_id=row.source_id,
                source_type=cast(Any, source_type),
                config_version_id=row.config_version_id,
                config_version_no=int(getattr(config, "version_no", 1)),
                config_hash=str(getattr(config, "canonical_hash", discovery.config_hash)),
                adapter_pin=adapter_pin,
                sanitized_scope=scope,
                capabilities=("DISCOVER_STRUCTURE", "READ_METADATA", "READ_PUBLISHED_ASSET"),
                protocol_revision=None,
                discovery_run_id=discovery.run_id,
                canonical_structure=InlineStructureV1(
                    byte_size=len(structure_bytes),
                    checksum=hashlib.sha256(structure_bytes).hexdigest(),
                    items=canonical_items,
                ),
                structure_fingerprint=row.fingerprint,
                discovery_policy_version=discovery.policy_version,
                change_type=cast(Any, row.change_type),
                provenance=ManifestProvenanceV1(
                    validation_run_id=discovery.validation_run_id,
                    discovery_run_id=discovery.run_id,
                    discovery_attempt=1,
                    candidate_id=row.candidate_id,
                    config_hash=discovery.config_hash,
                    adapter_checksum=adapter["checksum"],
                    validation_policy_version=discovery.policy_version,
                    discovery_policy_version=discovery.policy_version,
                ),
                generated_at=now,
                status="CURRENT",
                superseded_at=None,
            )
            manifest_content = manifest.model_dump(mode="json", by_alias=True)
            manifest_checksum = hashlib.sha256(
                json.dumps(manifest_content, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            reference = ConnectorReadReferenceV1(
                reference_id=reference_id,
                aggregate_version=1,
                organization_id=organization_id,
                source_id=row.source_id,
                config_version_id=row.config_version_id,
                manifest_id=manifest_id,
                manifest_version=version,
                adapter_pin=adapter_pin,
                public_connection=self._public_connection(getattr(config, "endpoint", {})),
                sanitized_scope=scope,
                credential_ref_id=config.credential_ref_id,
                tls_profile_ref_id=getattr(config, "tls_profile_ref", None),
                capabilities=("READ_PUBLISHED_ASSET",),
                issued_at=now,
                expires_at=now + timedelta(hours=24),
                status="ACTIVE",
                revoked_at=None,
                revoke_reason=None,
            )
            published_assets = tuple(
                self._published_asset(
                    item,
                    manifest=manifest,
                    reference_id=reference_id,
                )
                for item in assets
            )
            session.add(
                SourceManifestRow(
                    manifest_id=manifest_id,
                    organization_id=organization_id,
                    source_id=row.source_id,
                    config_version_id=row.config_version_id,
                    candidate_id=row.candidate_id,
                    manifest_version=version,
                    content=manifest_content,
                    fingerprint=manifest_checksum,
                    status="CURRENT",
                    published_at=now,
                    superseded_at=None,
                )
            )
            session.add(
                ReadReferenceRow(
                    reference_id=reference_id,
                    organization_id=organization_id,
                    source_id=row.source_id,
                    config_version_id=row.config_version_id,
                    manifest_id=manifest_id,
                    binding={
                        "audience": "layer2-ingestion",
                        "allowed_operations": ["READ_PUBLISHED_ASSET"],
                        "asset_ids": [a["asset_id"] for a in assets],
                        "canonical_reference": reference.model_dump(mode="json"),
                    },
                    status="ACTIVE",
                    aggregate_version=1,
                    issued_at=now,
                    expires_at=now + timedelta(hours=24),
                    terminal_reason=None,
                )
            )
            row.state, row.decision_version = "PUBLISHED", row.decision_version + 1
            handoff = self._handoff_projection(
                manifest_id, version, row, assets, reference_id, now, manifest_checksum
            )
            receipt = {
                "receipt_id": str(receipt_id),
                "candidate_id": candidate_id,
                "manifest_id": str(manifest_id),
                "manifest_version": version,
                "published_at": now.isoformat(),
                "handoff": handoff,
                "replayed": False,
            }
            session.add(
                CommandReceiptRow(
                    receipt_id=receipt_id,
                    organization_id=organization_id,
                    command_kind="PUBLISH_CANDIDATE",
                    key=idempotency_key,
                    request_hash=request_hash,
                    result=receipt,
                    created_at=now,
                    expires_at=now + timedelta(hours=24),
                )
            )
            event_id = uuid4()
            event = EventEnvelopeV1(
                event_id=event_id,
                event_type="layer1.source-manifest.published.v1",
                occurred_at=now,
                organization_id=organization_id,
                aggregate_id=manifest_id,
                aggregate_version=version,
                correlation_id=UUID(correlation_id) if correlation_id else event_id,
                causation_id=None,
                payload=ManifestPublishedPayloadV1(
                    kind="MANIFEST_PUBLISHED",
                    manifest=manifest,
                    read_reference=reference,
                    published_assets=published_assets,
                ),
            )
            session.add(
                OutboxEventRow(
                    event_id=event_id,
                    aggregate_id=manifest_id,
                    aggregate_version=version,
                    event_type="layer1.source-manifest.published.v1",
                    payload=event.model_dump(mode="json", by_alias=True),
                    state="PENDING",
                    attempts=0,
                    lease_owner=None,
                    leased_until=None,
                    next_attempt_at=now,
                    occurred_at=now,
                )
            )
            self._append_audit(session, row, actor, "MANIFEST_PUBLISHED", reason, correlation_id)
            return receipt

    def manifests(
        self, source_id: str, organization_id: str = ""
    ) -> tuple[list[dict[str, Any]], str | None]:
        with self._database.session_factory() as session:
            statement = select(SourceManifestRow).where(
                SourceManifestRow.source_id == UUID(source_id)
            )
            if organization_id:
                statement = statement.where(SourceManifestRow.organization_id == organization_id)
            rows = session.execute(
                statement.order_by(SourceManifestRow.manifest_version.desc())
            ).scalars()
            return [self._manifest_projection(session, row) for row in rows], None

    def handoff(self, manifest_id: str, organization_id: str = "") -> dict[str, Any]:
        with self._database.session_factory() as session:
            manifest = session.get(SourceManifestRow, UUID(manifest_id))
            if manifest is None or (
                organization_id and manifest.organization_id != organization_id
            ):
                raise LookupError("manifest was not found")
            reference = session.scalar(
                select(ReadReferenceRow).where(ReadReferenceRow.manifest_id == manifest.manifest_id)
            )
            if reference is None:
                raise LookupError("read reference was not found")
            source = session.get(SourceRow, manifest.source_id)
            if (
                source is None
                or source.lifecycle in {"DISABLED", "ARCHIVED"}
                or reference.status != "ACTIVE"
                or datetime.now(UTC) >= reference.expires_at
            ):
                raise ManagementConflict(
                    "M03-REFERENCE-UNAVAILABLE", "read reference is no longer valid"
                )
            candidate = session.get(ManifestCandidateRow, manifest.candidate_id)
            if candidate is None:
                raise LookupError("candidate was not found")
            eligible_assets = [
                item
                for item in self._candidate_assets(session, candidate)
                if item["eligibility_state"] == "ELIGIBLE"
            ]
            return self._handoff_projection(
                manifest.manifest_id,
                manifest.manifest_version,
                candidate,
                eligible_assets,
                reference.reference_id,
                manifest.published_at,
                manifest.fingerprint,
                reference,
            )

    def publication_event(self, manifest_id: str, organization_id: str) -> bytes:
        """Create a replay-safe publication event and renew an expired read reference.

        The manifest and published assets remain immutable.  A replay receives a fresh
        event identity so Layer 2's durable inbox does not mistake an operator-requested
        re-handoff for a broker redelivery.
        """
        with self._database.session_factory.begin() as session:
            event = session.scalar(
                select(OutboxEventRow).where(
                    OutboxEventRow.aggregate_id == UUID(manifest_id),
                    OutboxEventRow.event_type == "layer1.source-manifest.published.v1",
                )
            )
            if event is None:
                raise LookupError("publication event was not found")
            payload = EventEnvelopeV1.model_validate(event.payload)
            if payload.organization_id != organization_id:
                raise LookupError("publication event was not found")
            published = ManifestPublishedPayloadV1.model_validate(payload.payload)
            source = session.get(SourceRow, published.manifest.source_id)
            if (
                source is None
                or source.organization_id != organization_id
                or source.lifecycle in {"DISABLED", "ARCHIVED"}
            ):
                raise ManagementConflict(
                    "M03-REFERENCE-UNAVAILABLE", "source is not available for Layer 2"
                )

            now = datetime.now(UTC)
            reference_row = session.scalar(
                select(ReadReferenceRow)
                .where(
                    ReadReferenceRow.organization_id == organization_id,
                    ReadReferenceRow.source_id == published.manifest.source_id,
                    ReadReferenceRow.manifest_id == published.manifest.manifest_id,
                    ReadReferenceRow.status == "ACTIVE",
                )
                .with_for_update()
            )
            reference = (
                ConnectorReadReferenceV1.model_validate(
                    reference_row.binding.get("canonical_reference")
                )
                if reference_row is not None
                and reference_row.binding.get("canonical_reference") is not None
                else published.read_reference
            )
            if reference_row is None or now >= reference_row.expires_at:
                if reference_row is not None:
                    reference_row.status = "EXPIRED"
                    reference_row.aggregate_version += 1
                    reference_row.terminal_reason = "EXPIRED"
                    session.flush()
                reference = reference.model_copy(
                    update={
                        "reference_id": uuid4(),
                        "aggregate_version": reference.aggregate_version + 1,
                        "issued_at": now,
                        "expires_at": now + timedelta(hours=24),
                        "status": "ACTIVE",
                        "revoked_at": None,
                        "revoke_reason": None,
                    }
                )
                session.add(
                    ReadReferenceRow(
                        reference_id=reference.reference_id,
                        organization_id=organization_id,
                        source_id=reference.source_id,
                        config_version_id=reference.config_version_id,
                        manifest_id=reference.manifest_id,
                        binding={
                            "audience": "layer2-ingestion",
                            "allowed_operations": ["READ_PUBLISHED_ASSET"],
                            "asset_ids": [item.asset_id for item in published.published_assets],
                            "canonical_reference": reference.model_dump(mode="json"),
                        },
                        status="ACTIVE",
                        aggregate_version=reference.aggregate_version,
                        issued_at=reference.issued_at,
                        expires_at=reference.expires_at,
                        terminal_reason=None,
                    )
                )

            replay_event_id = uuid4()
            replay = payload.model_copy(
                update={
                    "event_id": replay_event_id,
                    "occurred_at": now,
                    "causation_id": payload.event_id,
                    "payload": published.model_copy(update={"read_reference": reference}),
                }
            )
            return replay.model_dump_json(exclude_none=False).encode("utf-8")

    def asset_provenance(
        self, organization_id: str, asset_ids: Sequence[str]
    ) -> dict[str, dict[str, str]]:
        """Safe provenance of published assets, for Layer 3 lineage (newest publication wins).

        Only identifiers and kinds the publication event already carries: connector key, data
        kind, source and manifest identity. Never provider paths, names or credentials. Assets
        Layer 1 never published are absent from the result.
        """
        wanted = {str(item) for item in asset_ids}
        if not wanted:
            return {}
        with self._database.session_factory() as session:
            payloads = list(
                session.scalars(
                    select(OutboxEventRow.payload).where(
                        OutboxEventRow.event_type == "layer1.source-manifest.published.v1"
                    )
                )
            )
        found: dict[str, tuple[int, dict[str, str]]] = {}
        for raw in payloads:
            envelope = EventEnvelopeV1.model_validate(raw)
            if envelope.organization_id != organization_id:
                continue
            published = ManifestPublishedPayloadV1.model_validate(envelope.payload)
            for asset in published.published_assets:
                prior = found.get(asset.asset_id)
                if asset.asset_id not in wanted or (
                    prior is not None and prior[0] >= asset.manifest_version
                ):
                    continue
                found[asset.asset_id] = (
                    asset.manifest_version,
                    {
                        "connector": asset.adapter_pin.key,
                        "data_kind": asset.data_kind,
                        "source_id": str(asset.source_id),
                        "manifest_id": str(asset.manifest_id),
                        "manifest_version": str(asset.manifest_version),
                    },
                )
        return {asset_id: values for asset_id, (_, values) in found.items()}

    def resolve_published_asset(
        self, organization_id: str, reference_id: object, asset_id: object
    ) -> tuple[ConnectorReadReferenceV1, PublishedAssetV1] | None:
        """Layer 1-owned lookup used by current-publication authorization adapters."""
        with self._database.session_factory() as session:
            reference = session.get(ReadReferenceRow, UUID(str(reference_id)))
            if (
                reference is None
                or reference.organization_id != organization_id
                or reference.status != "ACTIVE"
                or datetime.now(UTC) >= reference.expires_at
            ):
                return None
            event = session.scalar(
                select(OutboxEventRow).where(
                    OutboxEventRow.aggregate_id == reference.manifest_id,
                    OutboxEventRow.event_type == "layer1.source-manifest.published.v1",
                )
            )
            if event is None:
                return None
            envelope = EventEnvelopeV1.model_validate(event.payload)
            payload = ManifestPublishedPayloadV1.model_validate(envelope.payload)
            canonical_reference = reference.binding.get("canonical_reference")
            resolved_reference = (
                ConnectorReadReferenceV1.model_validate(canonical_reference)
                if canonical_reference is not None
                else payload.read_reference
            )
            asset = next(
                (item for item in payload.published_assets if item.asset_id == str(asset_id)),
                None,
            )
            if asset is None:
                return None
            if asset.data_kind == "MONGODB_DOCUMENTS" and not asset.provenance.get("id_bson_type"):
                # Compatibility projection for immutable events published before
                # the v2 reader required an explicit MongoDB key type. The event
                # remains byte-for-byte unchanged; only the authorized read view
                # receives the Mongoose/MongoDB default.
                asset = asset.model_copy(
                    update={
                        "provenance": {
                            **asset.provenance,
                            "id_bson_type": "objectId",
                        }
                    }
                )
            return resolved_reference, asset

    def resolve_published_file(
        self, organization_id: str, reference_id: object, asset_id: object
    ) -> tuple[ConnectorReadReferenceV1, PublishedAssetV1, PublishedFileSnapshotV2] | None:
        current = self.resolve_published_asset(organization_id, reference_id, asset_id)
        if current is None:
            return None
        reference, asset = current
        if (
            asset.data_kind != "FILE_BYTES"
            or asset.mime_type is None
            or asset.size is None
            or asset.checksum is None
        ):
            return None
        modified_at = asset.provenance.get("modified_at") or asset.provenance.get(
            "provider_modified_at"
        )
        if not modified_at:
            return None
        try:
            snapshot = PublishedFileSnapshotV2(
                organization_id=asset.organization_id,
                source_id=asset.source_id,
                config_version_id=asset.config_version_id,
                manifest_id=asset.manifest_id,
                manifest_version=asset.manifest_version,
                reference_id=reference.reference_id,
                asset_id=asset.asset_id,
                adapter_pin=asset.adapter_pin,
                provider_file_id=asset.provider_asset_id,
                provider_version=asset.provider_version,
                provider_modified_at=datetime.fromisoformat(modified_at.replace("Z", "+00:00")),
                mime_type=cast(Any, asset.mime_type),
                size=asset.size,
                provider_checksum=asset.checksum,
                etag=asset.etag,
            )
        except (TypeError, ValueError):
            return None
        return reference, asset, snapshot

    def list_audit(
        self,
        organization_id: str = "",
        *,
        correlation_id: str | None = None,
        source_id: str | None = None,
        since: datetime | None = None,
        cursor: str | None = None,
        limit: int = 200,
    ) -> tuple[list[dict[str, Any]], str | None]:
        """Newest-first Layer 1 audit: L1-M03 (candidates, runs) and L1-M01 (source registry).

        ``cursor`` is the opaque ``<occurred_at ISO>|<event_id>`` of the last item of the
        previous page; filters never widen the organization boundary.
        """
        limit = max(1, min(limit, 500))
        correlation = _optional_uuid(correlation_id)
        source = _optional_uuid(source_id)
        if (correlation_id and correlation is None) or (source_id and source is None):
            return [], None
        position = _audit_position(cursor)
        items: list[dict[str, Any]] = []
        with self._database.session_factory() as session:
            for table, module in (
                (AuditEventRow, "L1-M03"),
                (SourceAuditEventRow, "L1-M01"),
            ):
                statement = select(table)
                if organization_id:
                    statement = statement.where(table.organization_id == organization_id)
                if correlation is not None:
                    statement = statement.where(table.correlation_id == correlation)
                if source is not None:
                    statement = statement.where(table.source_id == source)
                if since is not None:
                    statement = statement.where(table.occurred_at >= since)
                if position is not None:
                    occurred, event = position
                    statement = statement.where(
                        or_(
                            table.occurred_at < occurred,
                            and_(table.occurred_at == occurred, table.event_id < event),
                        )
                    )
                rows = session.execute(
                    statement.order_by(table.occurred_at.desc(), table.event_id.desc()).limit(
                        limit + 1
                    )
                ).scalars()
                items.extend(_audit_projection(row, module) for row in rows)
        items.sort(
            key=lambda item: (datetime.fromisoformat(item["timestamp"]), item["audit_id"]),
            reverse=True,
        )
        page = items[:limit]
        next_cursor = (
            f"{page[-1]['timestamp']}|{page[-1]['audit_id']}"
            if len(items) > limit and page
            else None
        )
        return page, next_cursor

    def review_asset(
        self,
        candidate_id: str,
        asset_id: str,
        *,
        decision: str,
        actor: str,
        reason: str,
        expected_version: int = -1,
        organization_id: str = "thesis-org",
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        if decision not in {"ELIGIBLE", "OUT_OF_SCOPE"} or not reason.strip():
            raise ValueError("review decision and reason are required")
        with self._database.session_factory.begin() as session:
            row = self._locked_candidate(session, candidate_id, organization_id)
            if row.state not in {"READY", "PENDING_APPROVAL"}:
                raise ValueError("candidate is terminal")
            if expected_version != row.decision_version:
                raise ManagementConflict("M03-STALE-CANDIDATE", "candidate version has changed")
            assets = self._candidate_assets(session, row)
            asset = next((item for item in assets if item["asset_id"] == asset_id), None)
            if asset is None:
                raise LookupError("candidate asset was not found")
            if asset["eligibility_state"] != "NEEDS_REVIEW":
                raise ManagementConflict("M03-REVIEW-CONFLICT", "asset review is already resolved")
            row.decision_version += 1
            session.add(
                CandidateReviewRow(
                    review_id=uuid4(),
                    organization_id=organization_id,
                    candidate_id=row.candidate_id,
                    asset_id=asset_id,
                    actor_id=actor,
                    decision=decision,
                    reason=reason.strip(),
                    decision_version=row.decision_version,
                    correlation_id=UUID(correlation_id) if correlation_id else uuid4(),
                    occurred_at=datetime.now(UTC),
                )
            )
            self._append_audit(session, row, actor, "ASSET_REVIEWED", reason, correlation_id)
            session.flush()
            return self._candidate_projection(session, row)

    def decide_candidate(
        self,
        candidate_id: str,
        *,
        action: str,
        actor: str,
        reason: str,
        expected_version: int = -1,
        organization_id: str = "thesis-org",
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        states = {
            "APPROVE": "APPROVED",
            "REJECT": "REJECTED",
            "REQUEST_CHANGES": "NEEDS_CHANGES",
        }
        if action not in states or not reason.strip():
            raise ValueError("candidate decision and reason are required")
        with self._database.session_factory.begin() as session:
            row = self._locked_candidate(session, candidate_id, organization_id)
            if expected_version != row.decision_version:
                raise ManagementConflict("M03-STALE-CANDIDATE", "candidate version has changed")
            if action == "APPROVE" and self._unresolved_assets(session, row):
                raise ManagementConflict(
                    "M03-ELIGIBILITY-REVIEW-REQUIRED", "all reviews must be resolved"
                )
            row.decision_version += 1
            row.state = states[action]
            session.add(
                CandidateReviewRow(
                    review_id=uuid4(),
                    organization_id=organization_id,
                    candidate_id=row.candidate_id,
                    asset_id=None,
                    actor_id=actor,
                    decision=action,
                    reason=reason.strip(),
                    decision_version=row.decision_version,
                    correlation_id=UUID(correlation_id) if correlation_id else uuid4(),
                    occurred_at=datetime.now(UTC),
                )
            )
            self._append_audit(
                session, row, actor, f"CANDIDATE_{states[action]}", reason, correlation_id
            )
            session.flush()
            return self._candidate_projection(session, row)

    def cancel(self, run_id: str, organization_id: str = "") -> dict[str, Any]:
        identifier = UUID(run_id)
        for kind in ("validation", "discovery"):
            current = self._runs.get(kind, identifier)
            if current is not None:
                if organization_id and current.snapshot.organization_id != organization_id:
                    raise LookupError("run was not found")
                return self._run_projection(
                    kind, self._runs.cancel(kind, identifier, datetime.now(UTC))
                )
        raise LookupError("run was not found")

    def retry(self, run_id: str, organization_id: str = "") -> dict[str, Any]:
        """Resume only a durable PARTIAL discovery with its original immutable snapshot."""
        identifier = UUID(run_id)
        discovery = self._runs.get("discovery", identifier)
        if discovery is None:
            raise LookupError("run was not found")
        if organization_id and discovery.snapshot.organization_id != organization_id:
            raise LookupError("run was not found")
        if discovery.state is not RunState.PARTIAL:
            raise ValueError("only a partial discovery run can resume")
        resumed = self._runs.resume(identifier, discovery.snapshot)
        return self._run_projection("discovery", resumed)

    def execute_validation(self, run_id: UUID) -> None:
        def handler(run: RunAggregate) -> RunAggregate:
            runtime: _MetadataRuntime | None = None
            binding: ConnectorRuntimeBinding | None = None
            try:
                binding, runtime = self._runtime_for(run)
                _, failure = runtime.validate()
                return run.finish(
                    RunState.FAILED if failure else RunState.SUCCEEDED,
                    now=datetime.now(UTC),
                    code=failure.code if failure else None,
                )
            except Exception as error:
                return run.finish(
                    RunState.FAILED,
                    now=datetime.now(UTC),
                    code=self._safe_provider_code(error),
                )
            finally:
                if runtime is not None and binding is not None:
                    binding.cleanup(runtime)

        self._runs.execute(
            "validation",
            run_id,
            worker_id=self._worker_id(run_id, "validation"),
            now=datetime.now(UTC),
            handler=handler,
        )

    def execute_discovery(self, run_id: UUID) -> None:
        def handler(run: RunAggregate) -> RunAggregate:
            runtime: _MetadataRuntime | None = None
            binding: ConnectorRuntimeBinding | None = None
            items: list[dict[str, object]] = []
            cursor: str | None = None
            try:
                binding, runtime = self._runtime_for(run)
                if callable(getattr(runtime, "discover_checkpoint", None)):
                    return self._execute_checkpointed_discovery(
                        run, cast(_CheckpointedMetadataRuntime, runtime)
                    )
                while True:
                    current = self._runs.get("discovery", run.run_id)
                    now = datetime.now(UTC)
                    if current is not None and current.state is RunState.CANCELLED:
                        return run.finish(RunState.CANCELLED, now=now, code="CANCELLED_BY_CALLER")
                    if now >= run.snapshot.deadline:
                        return run.finish(RunState.EXPIRED, now=now, code="DEADLINE_EXPIRED")
                    page = runtime.discover(cursor, page_size=200)
                    items.extend(self._candidate_item(run, item) for item in page.items)
                    if len(items) > run.snapshot.budget.max_items:
                        return run.finish(
                            RunState.PARTIAL, now=datetime.now(UTC), code="MAX_ITEMS_EXCEEDED"
                        )
                    cursor = page.next_cursor
                    if cursor is None:
                        break
                self._save_candidate(run, items)
                return run.finish(RunState.SUCCEEDED, now=datetime.now(UTC))
            except Exception as error:
                checkpoint = self._drive_checkpoints.load(run.run_id)
                return run.finish(
                    RunState.PARTIAL if checkpoint is not None else RunState.FAILED,
                    now=datetime.now(UTC),
                    code=self._safe_provider_code(error),
                )
            finally:
                if runtime is not None and binding is not None:
                    binding.cleanup(runtime)

        self._runs.execute(
            "discovery",
            run_id,
            worker_id=self._worker_id(run_id, "discovery"),
            now=datetime.now(UTC),
            handler=handler,
        )

    def _execute_checkpointed_discovery(
        self, run: RunAggregate, runtime: _CheckpointedMetadataRuntime
    ) -> RunAggregate:
        stored = self._drive_checkpoints.load(run.run_id)
        checkpoint, items = stored if stored is not None else (runtime.initial_checkpoint(), [])
        while not checkpoint.complete:
            now = datetime.now(UTC)
            persisted = self._runs.get("discovery", run.run_id)
            if persisted is not None and persisted.state is RunState.CANCELLED:
                return run.finish(RunState.CANCELLED, now=now, code="CANCELLED_BY_CALLER")
            if now >= run.snapshot.deadline:
                return run.finish(RunState.EXPIRED, now=now, code="DEADLINE_EXPIRED")
            if checkpoint.processed_pages >= run.snapshot.budget.max_pages:
                return run.finish(RunState.PARTIAL, now=now, code="MAX_PAGES_EXCEEDED")
            if checkpoint.processed_items >= run.snapshot.budget.max_items:
                return run.finish(RunState.PARTIAL, now=now, code="MAX_ITEMS_EXCEEDED")
            if checkpoint.processed_bytes >= run.snapshot.budget.max_bytes:
                return run.finish(RunState.PARTIAL, now=now, code="MAX_BYTES_EXCEEDED")

            page = runtime.discover_checkpoint(checkpoint, page_size=200)
            page_items = [self._candidate_item(run, item) for item in page.items]
            items.extend(page_items)
            checkpoint = page.checkpoint
            self._drive_checkpoints.save(run.run_id, checkpoint, items, datetime.now(UTC))

        self._save_candidate(
            run,
            items,
            discovery_metrics={"trashed_items_excluded": checkpoint.excluded_trashed_items},
        )
        return run.finish(RunState.SUCCEEDED, now=datetime.now(UTC))

    def _save_candidate(
        self,
        run: RunAggregate,
        items: list[dict[str, object]],
        *,
        discovery_metrics: dict[str, int] | None = None,
    ) -> None:
        if not items:
            raise ValueError("empty discovery cannot produce a candidate")
        now = datetime.now(UTC)
        persisted_run = self._runs.get("discovery", run.run_id)
        if (
            run.state is not RunState.RUNNING
            or (
                persisted_run is not None
                and persisted_run.state
                in {RunState.CANCELLED, RunState.EXPIRED, RunState.FAILED, RunState.PARTIAL}
            )
            or now >= run.snapshot.deadline
        ):
            raise ValueError("candidate requires a live, valid discovery run")
        with self._database.session_factory.begin() as session:
            repository = SqlArtefactRepository(session, run.snapshot.organization_id)
            previous_candidate = repository.latest_candidate(run.snapshot.source_id)
            previous = None
            if previous_candidate is not None:
                if previous_candidate.structure.inline is None:
                    raise ValueError("previous candidate structure is not durably readable")
                previous = json.loads(previous_candidate.structure.inline)
            candidate = build_candidate(
                candidate_id=uuid4(),
                source_id=run.snapshot.source_id,
                config_version_id=run.snapshot.config_version_id,
                discovery_run_id=run.run_id,
                items=items,
                previous=previous,
                config_changed=(
                    previous_candidate is not None
                    and previous_candidate.config_version_id != run.snapshot.config_version_id
                ),
                created_at=now,
                artefacts=SqlImmutableArtefactStore(
                    session,
                    run.snapshot.organization_id,
                    run.snapshot.source_id,
                    run.snapshot.config_version_id,
                ),
                policy_version=ELIGIBILITY_POLICY_VERSION,
                provenance={
                    "source_id": str(run.snapshot.source_id),
                    "config_version_id": str(run.snapshot.config_version_id),
                    "discovery_run_id": str(run.run_id),
                    "connector_key": run.snapshot.connector_key,
                    "adapter": {
                        "key": run.snapshot.adapter.key,
                        "version": run.snapshot.adapter.version,
                        "checksum": run.snapshot.adapter.checksum,
                    },
                    "config_hash": run.snapshot.config_hash,
                    "fact_origin": "DISCOVERED",
                    "metrics": discovery_metrics or {},
                },
            )
            repository.save_candidate(candidate)

    @staticmethod
    def _candidate_item(run: RunAggregate, item: Any) -> dict[str, object]:
        metadata = Layer1ManagementFacade._normalize_metadata(dict(item.attributes))
        decision = evaluate_asset(run.snapshot.connector_key, item.kind.value, metadata)
        return {
            "kind": item.kind.value,
            "identity": item.qualified_name,
            "parent": item.parent_qualified_name,
            "technical_metadata": metadata,
            "eligibility_state": decision.state,
            "eligibility_reason": decision.reason,
            "publishable_asset": decision.publishable_asset,
            "fact_origin": "DISCOVERED",
            "provenance": {
                "provider_identity": item.qualified_name,
                "source_id": str(run.snapshot.source_id),
                "config_version_id": str(run.snapshot.config_version_id),
                "discovery_run_id": str(run.run_id),
                "connector_key": run.snapshot.connector_key,
                "policy_version": ELIGIBILITY_POLICY_VERSION,
            },
        }

    @classmethod
    def _normalize_metadata(cls, value: dict[str, Any]) -> dict[str, Any]:
        forbidden = {
            "body",
            "bytes",
            "content",
            "credential",
            "credentials",
            "password",
            "private_key",
            "secret",
            "token",
        }
        if forbidden & {key.lower() for key in value}:
            raise ValueError("content and credential fields are forbidden in candidate metadata")
        normalized: dict[str, Any] = {}
        for key in sorted(value):
            item = value[key]
            if key in {"created_at", "modified_at"} and isinstance(item, str) and item:
                try:
                    parsed = datetime.fromisoformat(item.replace("Z", "+00:00"))
                    item = parsed.astimezone(UTC).isoformat().replace("+00:00", "Z")
                except ValueError:
                    item = None
            normalized[key] = cls._json_safe(item)
        return normalized

    def _runtime_for(self, run: RunAggregate) -> tuple[ConnectorRuntimeBinding, _MetadataRuntime]:
        pin = AdapterPin(
            run.snapshot.adapter.key,
            run.snapshot.adapter.version,
            run.snapshot.adapter.checksum,
        )
        binding = self._runtimes.resolve_exact(run.snapshot.connector_key, pin)
        config = self._m03_source.operational_config(
            run.snapshot.source_id, run.snapshot.config_version_id
        )
        runtime = self._runtimes.create_runtime(binding, config)
        return binding, cast(_MetadataRuntime, runtime)

    @staticmethod
    def _context(organization_id: str, principal_id: str, roles: frozenset[str]) -> AccessContext:
        return AccessContext(organization_id, principal_id, roles, uuid4(), uuid4())

    @staticmethod
    def _latest_run(session: Any, row_type: Any, source_id: UUID) -> Any:
        return session.scalar(
            select(row_type)
            .where(row_type.source_id == source_id)
            .order_by(row_type.queued_at.desc())
            .limit(1)
        )

    @staticmethod
    def _source_actions(runtime_available: bool, validation: Any, discovery: Any) -> list[str]:
        if not runtime_available:
            return []
        actions = ["VALIDATE"]
        if validation is not None and validation.state == "SUCCEEDED":
            actions.append("DISCOVER")
        if discovery is not None and discovery.state in {"QUEUED", "RUNNING"}:
            actions = []
        return actions

    def _latest_assets(self, session: Any, source_id: UUID) -> list[dict[str, Any]]:
        row = session.scalar(
            select(ManifestCandidateRow)
            .where(ManifestCandidateRow.source_id == source_id)
            .order_by(ManifestCandidateRow.created_at.desc())
            .limit(1)
        )
        return self._candidate_assets(session, row) if row is not None else []

    @staticmethod
    def _candidate_assets(
        session: Any, row: ManifestCandidateRow | None = None
    ) -> list[dict[str, Any]]:
        if row is None:
            row = cast(ManifestCandidateRow, session)
            session = None
        inline = row.structure.get("inline")
        if inline is None:
            if session is None:
                return []
            uri = str(row.structure.get("artefact_uri") or "")
            store = SqlImmutableArtefactStore(
                session, row.organization_id, row.source_id, row.config_version_id
            )
            inline = b"".join(store.get(uri)).decode()
        values = json.loads(str(inline))
        reviews = (
            session.execute(
                select(CandidateReviewRow)
                .where(
                    CandidateReviewRow.organization_id == row.organization_id,
                    CandidateReviewRow.candidate_id == row.candidate_id,
                    CandidateReviewRow.asset_id.is_not(None),
                )
                .order_by(CandidateReviewRow.decision_version)
            ).scalars()
            if session is not None
            else ()
        )
        resolved = {review.asset_id: review for review in reviews}
        candidate_provenance = getattr(row, "provenance", {}) or {}
        assets: list[dict[str, Any]] = []
        for item in values:
            asset_id = hashlib.sha256(
                f"{row.candidate_id}:{item['identity']}".encode()
            ).hexdigest()[:32]
            item_provenance = item.get("provenance")
            provenance = {
                **candidate_provenance,
                **(item_provenance if isinstance(item_provenance, dict) else {}),
            }
            # Candidates persisted before per-asset provenance was introduced still need to
            # satisfy the public management contract. Rebuild the immutable binding from the
            # candidate row instead of requiring a destructive data migration.
            provenance.setdefault("source_id", str(row.source_id))
            provenance.setdefault("candidate_id", str(row.candidate_id))
            if config_version_id := getattr(row, "config_version_id", None):
                provenance.setdefault("config_version_id", str(config_version_id))
            if discovery_run_id := getattr(row, "discovery_run_id", None):
                provenance.setdefault("discovery_run_id", str(discovery_run_id))

            asset = {
                **item,
                "asset_id": asset_id,
                "source_id": str(row.source_id),
                "hierarchy": Layer1ManagementFacade._hierarchy(item),
                "provenance": provenance,
                "candidate_id": str(row.candidate_id),
                "candidate_checksum": getattr(row, "fingerprint", ""),
                "candidate_version": getattr(row, "change_type", ""),
                "candidate_created_at": getattr(row, "created_at", datetime.min).isoformat(),
                "policy_version": str(candidate_provenance.get("policy_version") or ""),
                "candidate_provenance": candidate_provenance,
                "eligibility_reason": item.get(
                    "eligibility_reason", "Metadata eligibility has not been evaluated."
                ),
            }
            review = resolved.get(asset_id)
            if review is not None:
                asset.update(
                    {
                        "eligibility_state": review.decision,
                        "eligibility_reason": review.reason,
                        "review": {
                            "actor": review.actor_id,
                            "timestamp": review.occurred_at.isoformat(),
                        },
                    }
                )
            assets.append(asset)
        return assets

    @classmethod
    def _candidate_projection(cls, session: Any, row: ManifestCandidateRow) -> dict[str, Any]:
        assets = cls._candidate_assets(session, row)
        review_required = any(item["eligibility_state"] == "NEEDS_REVIEW" for item in assets)
        source = session.get(SourceRow, row.source_id)
        business_owner_ready = bool(source and source.business_owner_id)
        current_version = session.scalar(
            select(func.coalesce(func.max(SourceManifestRow.manifest_version), 0)).where(
                SourceManifestRow.source_id == row.source_id
            )
        )
        allowed: list[str] = []
        if row.state in {"READY", "PENDING_APPROVAL"}:
            allowed = ["REVIEW_ASSET", "REJECT", "REQUEST_CHANGES"]
            if not review_required:
                allowed.append("APPROVE")
        elif row.state == "APPROVED" and business_owner_ready:
            allowed = ["PUBLISH"]
        publication_blockers = [] if business_owner_ready else ["BUSINESS_OWNER_REQUIRED"]
        return {
            "candidate_id": str(row.candidate_id),
            "source_id": str(row.source_id),
            "config_version_id": str(row.config_version_id),
            "discovery_run_id": str(row.discovery_run_id),
            "state": row.state,
            "change_type": row.change_type,
            "checksum": row.fingerprint,
            "created_at": row.created_at.isoformat(),
            "policy_version": str(row.provenance.get("policy_version") or ""),
            "provenance": row.provenance,
            "assets": assets,
            "decision_version": row.decision_version,
            "expected_manifest_version": int(current_version or 0),
            "publication_gate": (
                "BUSINESS_OWNER_REQUIRED"
                if not business_owner_ready
                else "REVIEW_REQUIRED"
                if review_required
                else "READY_FOR_PUBLICATION"
                if row.state == "APPROVED"
                else "READY_FOR_REVIEW"
            ),
            "publication_blockers": publication_blockers,
            "allowed_actions": allowed,
        }

    @staticmethod
    def _candidate_list_projection(session: Any, row: ManifestCandidateRow) -> dict[str, Any]:
        source = session.get(SourceRow, row.source_id)
        business_owner_ready = bool(source and source.business_owner_id)
        current_version = session.scalar(
            select(func.coalesce(func.max(SourceManifestRow.manifest_version), 0)).where(
                SourceManifestRow.source_id == row.source_id
            )
        )
        return {
            "candidate_id": str(row.candidate_id),
            "source_id": str(row.source_id),
            "config_version_id": str(row.config_version_id),
            "discovery_run_id": str(row.discovery_run_id),
            "state": row.state,
            "change_type": row.change_type,
            "checksum": row.fingerprint,
            "created_at": row.created_at.isoformat(),
            "decision_version": row.decision_version,
            "expected_manifest_version": int(current_version or 0),
            "publication_gate": (
                "BUSINESS_OWNER_REQUIRED"
                if not business_owner_ready
                else "READY_FOR_PUBLICATION"
                if row.state == "APPROVED"
                else "READY_FOR_REVIEW"
            ),
            "publication_blockers": ([] if business_owner_ready else ["BUSINESS_OWNER_REQUIRED"]),
            # The list projection deliberately avoids loading every candidate
            # asset. Publishing is the only action that can be decided from
            # candidate state and source ownership alone; review actions remain
            # on the detail projection where asset eligibility is available.
            "allowed_actions": (
                ["PUBLISH"] if row.state == "APPROVED" and business_owner_ready else []
            ),
        }

    @staticmethod
    def _locked_candidate(
        session: Any, candidate_id: str, organization_id: str
    ) -> ManifestCandidateRow:
        row = session.scalar(
            select(ManifestCandidateRow)
            .where(
                ManifestCandidateRow.candidate_id == UUID(candidate_id),
                ManifestCandidateRow.organization_id == organization_id,
            )
            .with_for_update()
        )
        if row is None:
            raise LookupError("candidate was not found")
        return cast(ManifestCandidateRow, row)

    @classmethod
    def _unresolved_assets(cls, session: Any, row: ManifestCandidateRow) -> bool:
        return any(
            item["eligibility_state"] == "NEEDS_REVIEW"
            for item in cls._candidate_assets(session, row)
        )

    @staticmethod
    def _append_audit(
        session: Any,
        row: ManifestCandidateRow,
        actor: str,
        action: str,
        reason: str,
        correlation_id: str | None,
    ) -> None:
        session.add(
            AuditEventRow(
                event_id=uuid4(),
                organization_id=row.organization_id,
                source_id=row.source_id,
                action=action,
                result="COMMITTED",
                metadata_json={"actor": actor, "reason": reason},
                request_id=uuid4(),
                correlation_id=UUID(correlation_id) if correlation_id else uuid4(),
                occurred_at=datetime.now(UTC),
            )
        )

    @staticmethod
    def _manifest_projection(session: Any, row: SourceManifestRow) -> dict[str, Any]:
        reference = session.scalar(
            select(ReadReferenceRow).where(ReadReferenceRow.manifest_id == row.manifest_id)
        )
        content = dict(row.content)
        canonical_structure = content.get("canonical_structure", {})
        items = (
            canonical_structure.get("items", []) if isinstance(canonical_structure, dict) else []
        )
        return {
            "manifest_id": str(row.manifest_id),
            "manifest_version": row.manifest_version,
            "source_id": str(row.source_id),
            "config_version_id": str(row.config_version_id),
            "candidate_id": str(row.candidate_id),
            "checksum": row.fingerprint,
            "status": row.status,
            "published_at": row.published_at.isoformat(),
            "handoff_state": reference.status if reference is not None else "UNAVAILABLE",
            "adapter": content.get("adapter_pin"),
            "assets": items,
            "provenance": content.get("provenance", {}),
            "canonical_manifest": content,
        }

    @staticmethod
    def _sanitized_scope(value: object) -> SanitizedScopeV1:
        scope = value if isinstance(value, dict) else {}

        def values(*keys: str) -> tuple[str, ...]:
            result: list[str] = []
            for key in keys:
                raw = scope.get(key)
                if isinstance(raw, str):
                    result.append(raw)
                elif isinstance(raw, (list, tuple)):
                    result.extend(str(item) for item in raw if str(item))
            return tuple(dict.fromkeys(result))

        return SanitizedScopeV1(
            entries=values("entries", "collections", "root_folder_ids"),
            namespaces=values("namespaces", "database", "collections"),
            paths=values("paths", "root_folder_ids"),
            resource_patterns=values("resource_patterns", "include_collections"),
            operation_ids=values("operation_ids"),
        )

    @staticmethod
    def _public_connection(value: object) -> PublicConnectionV1:
        endpoint = value if isinstance(value, dict) else {}
        host = endpoint.get("host") or endpoint.get("srv_host")
        return PublicConnectionV1(
            host=str(host) if host else None,
            port=int(endpoint["port"]) if endpoint.get("port") else None,
            database=str(endpoint["database"]) if endpoint.get("database") else None,
            base_url=str(endpoint["base_url"]) if endpoint.get("base_url") else None,
            bucket=str(endpoint["bucket"]) if endpoint.get("bucket") else None,
            drive_id=str(endpoint["drive_id"]) if endpoint.get("drive_id") else None,
            server_name=str(host) if host else None,
        )

    @staticmethod
    def _canonical_item(item: dict[str, Any], ordinal: int) -> CanonicalItemV1:
        metadata = item.get("technical_metadata", {})
        modified_at = metadata.get("modified_at")
        return CanonicalItemV1(
            kind=str(item.get("kind") or "OBJECT"),
            identity=str(item["identity"]),
            parent_identity=str(item["parent"]) if item.get("parent") else None,
            ordinal=ordinal,
            attributes=CanonicalAttributesV1(
                relation_kind=str(metadata["relation_kind"])
                if metadata.get("relation_kind")
                else None,
                size=int(metadata["size"]) if metadata.get("size") is not None else None,
                version_id=str(metadata["version_id"])
                if metadata.get("version_id") is not None
                else None,
                etag=str(metadata["etag"]) if metadata.get("etag") else None,
                checksum=str(metadata["checksum"]) if metadata.get("checksum") else None,
                mime_type=str(metadata["mime_type"]) if metadata.get("mime_type") else None,
                modified_at=modified_at,
            ),
        )

    @staticmethod
    def _published_asset(
        item: dict[str, Any], *, manifest: SourceManifestV1, reference_id: UUID
    ) -> PublishedAssetV1:
        del reference_id
        metadata = item.get("technical_metadata", {})
        is_drive = manifest.source_type.value == "GOOGLE_DRIVE"
        provider_asset_id = (
            str(metadata.get("file_id") or "") if is_drive else str(item["identity"])
        )
        provider_version = str(
            metadata.get("version_id") or metadata.get("checksum") or manifest.structure_fingerprint
        )
        provenance = {
            str(key): str(value)
            for key, value in dict(item.get("provenance") or {}).items()
            if value is not None
        }
        for key in ("modified_at", "id_bson_type", "id_bson_type_source"):
            if metadata.get(key) is not None:
                provenance[key] = str(metadata[key])
        # Historical MongoDB candidates predate per-collection identity observation. Keep the
        # marker-less default only as a legacy signal; the reader treats that exact legacy shape
        # as auto, while new discoveries persist both the observed type and its source marker.
        if not is_drive:
            provenance.setdefault("id_bson_type", "objectId")
        return PublishedAssetV1(
            asset_id=str(item["asset_id"]),
            organization_id=manifest.organization_id,
            source_id=manifest.source_id,
            config_version_id=manifest.config_version_id,
            manifest_id=manifest.manifest_id,
            manifest_version=manifest.manifest_version,
            adapter_pin=manifest.adapter_pin,
            provider_asset_id=provider_asset_id,
            data_kind="FILE_BYTES" if is_drive else "MONGODB_DOCUMENTS",
            provider_version=provider_version,
            mime_type=str(metadata["mime_type"]) if metadata.get("mime_type") else None,
            size=int(metadata["size"]) if metadata.get("size") is not None else None,
            checksum=str(metadata["checksum"]) if metadata.get("checksum") else None,
            etag=str(metadata["etag"]) if metadata.get("etag") else None,
            eligibility_decision="ELIGIBLE",
            provenance=provenance,
        )

    @staticmethod
    def _handoff_projection(
        manifest_id: UUID,
        version: int,
        candidate: ManifestCandidateRow,
        assets: list[dict[str, Any]],
        reference_id: UUID,
        published_at: datetime,
        checksum: str,
        reference: ReadReferenceRow | None = None,
    ) -> dict[str, Any]:
        state = "ACTIVE"
        expires_at = (published_at + timedelta(hours=24)).isoformat()
        if reference is not None:
            state, expires_at = reference.status, reference.expires_at.isoformat()
        return {
            "handoff_id": str(manifest_id),
            "manifest_identity": str(manifest_id),
            "manifest_version": version,
            "source_reference": str(candidate.source_id),
            "config_reference": str(candidate.config_version_id),
            "eligible_assets": [
                {
                    "asset_id": a["asset_id"],
                    "file_id": a.get("technical_metadata", {}).get("file_id"),
                    "mime_type": a.get("technical_metadata", {}).get("mime_type"),
                    "parent": a.get("parent"),
                    "path": a.get("technical_metadata", {}).get("path"),
                    "checksum": a.get("candidate_checksum"),
                    "provenance": a.get("provenance"),
                    "eligibility": a.get("eligibility_state"),
                    "read_reference_id": str(reference_id),
                }
                for a in assets
            ],
            "read_reference": {
                "reference_id": str(reference_id),
                "audience": "layer2-ingestion",
                "allowed_operation": "READ_PUBLISHED_ASSET",
                "expires_at": expires_at,
                "revocation_state": state,
            },
            "publication_timestamp": published_at.isoformat(),
            "integrity_checksum": checksum,
            "delivery_state": "PENDING_OUTBOX",
        }

    @staticmethod
    def _run_projection(kind: str, run: RunAggregate) -> dict[str, Any]:
        progress = {RunState.QUEUED: 0, RunState.RUNNING: 50}.get(run.state, 100)
        return {
            "run_id": str(run.run_id),
            "source_id": str(run.snapshot.source_id),
            "kind": "validate" if kind == "validation" else "discover",
            "state": run.state.value,
            "progress": progress,
            "current_step": run.terminal_code or run.state.value,
            "created_at": run.snapshot.queued_at.isoformat(),
            "updated_at": (run.completed_at or run.snapshot.queued_at).isoformat(),
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "correlation_id": str(run.run_id),
            "allowed_actions": (
                ["CANCEL"]
                if run.state in {RunState.QUEUED, RunState.RUNNING}
                else ["RETRY"]
                if run.state is RunState.PARTIAL
                else []
            ),
        }

    @staticmethod
    def _row_projection(kind: str, row: Any) -> dict[str, Any]:
        progress = 0 if row.state == "QUEUED" else 50 if row.state == "RUNNING" else 100
        return {
            "run_id": str(row.run_id),
            "source_id": str(row.source_id),
            "kind": kind,
            "state": row.state,
            "progress": progress,
            "current_step": row.terminal_code or row.state,
            "created_at": row.queued_at.isoformat(),
            "updated_at": (row.completed_at or row.queued_at).isoformat(),
            "completed_at": row.completed_at.isoformat() if row.completed_at else None,
            "correlation_id": str(row.run_id),
            "allowed_actions": (
                ["CANCEL"]
                if row.state in {"QUEUED", "RUNNING"}
                else ["RETRY"]
                if row.state == "PARTIAL"
                else []
            ),
        }

    @staticmethod
    def _iso(value: datetime) -> str:
        return value.isoformat()

    @classmethod
    def _json_safe(cls, value: Any) -> Any:
        if isinstance(value, (UUID, datetime)):
            return str(value)
        if isinstance(value, dict):
            return {key: cls._json_safe(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [cls._json_safe(item) for item in value]
        return value

    @staticmethod
    def _safe_provider_code(error: Exception) -> str:
        message = str(error).lower()
        if "durable inline storage limit" in message:
            return "L1-CANDIDATE-STORAGE-LIMIT"
        if "empty discovery" in message:
            return "L1-CANDIDATE-EMPTY"
        name = type(error).__name__.upper()
        if "AUTH" in name or "OPERATIONFAILURE" in name:
            return "L1-CREDENTIAL-FAILED"
        if "TIMEOUT" in name or "SELECTION" in name:
            return "L1-PROVIDER-TIMEOUT"
        return "L1-PROVIDER-FAILED"

    @staticmethod
    def _descriptor_reader(registry: ConnectorRuntimeRegistry) -> CatalogDescriptorReader:
        bindings = tuple(
            AdapterBinding(binding.descriptor, object) for binding in registry.bindings()
        )
        return CatalogDescriptorReader(AdapterCatalog(bindings))

    @staticmethod
    def _connector_key(source_type: str) -> str:
        mapping = {
            "MONGODB": "mongodb",
            "GOOGLE_DRIVE": "google-drive",
            "S3_COMPATIBLE": "s3-compatible",
            "POSTGRESQL": "postgresql",
        }
        return mapping.get(source_type, source_type.lower().replace("_", "-"))

    def _runtime_available(self, connector_key: str) -> bool:
        try:
            self._runtimes.for_connector(connector_key)
        except ConnectorRuntimeUnavailable:
            return False
        return True

    def _worker_id(self, run_id: UUID, kind: str) -> str:
        getter = getattr(self._runs, "get", None)
        run = getter(kind, run_id) if callable(getter) else None
        connector_key = run.snapshot.connector_key if run is not None else "connector"
        return f"{connector_key}-{kind}-{run_id}"

    @staticmethod
    def _hierarchy(item: dict[str, Any]) -> list[dict[str, str]]:
        identity = str(item.get("identity", ""))
        kind = str(item.get("kind", "ASSET"))
        parent = str(item.get("parent") or "")
        metadata = item.get("technical_metadata")
        facts = metadata if isinstance(metadata, dict) else {}
        values: list[dict[str, str]] = []

        if identity.startswith("gdrive://"):
            drive_id = str(facts.get("drive_id") or "")
            root_id = str(facts.get("root_folder_id") or "")
            if drive_id:
                values.append({"kind": "DRIVE", "identity": f"gdrive://{drive_id}"})
            if root_id:
                values.append(
                    {"kind": "ROOT", "identity": f"gdrive://{drive_id or 'my-drive'}/{root_id}"}
                )
            if parent and parent not in {
                f"gdrive://{drive_id or 'my-drive'}/{root_id}",
                identity,
            }:
                values.append({"kind": "FOLDER", "identity": parent})
        elif kind in {"COLLECTION", "INDEX"}:
            parts = identity.split(".")
            database = str(facts.get("database") or (parts[0] if parts else ""))
            if database:
                values.append({"kind": "DATABASE", "identity": database})
            collection = str(
                facts.get("collection")
                or (parent if kind == "INDEX" else identity if len(parts) > 1 else "")
            )
            if kind == "INDEX" and collection:
                values.append({"kind": "COLLECTION", "identity": collection})
        elif parent:
            values.append({"kind": "CONTAINER", "identity": parent})

        values.append({"kind": kind, "identity": identity})
        return values

    def _publication_state(self, source_id: UUID) -> str:
        with self._database.session_factory() as session:
            current = session.scalar(
                select(SourceManifestRow.manifest_id).where(
                    SourceManifestRow.source_id == source_id,
                    SourceManifestRow.status == "CURRENT",
                )
            )
        return "PUBLISHED" if current is not None else "UNAVAILABLE"


# Temporary import compatibility for consumers outside this repository. Remove in contract v2.
MongoManagementFacade = Layer1ManagementFacade


__all__ = [
    "GOOGLE_DRIVE_ADAPTER_CHECKSUM",
    "MONGODB_ADAPTER_CHECKSUM",
    "MONGODB_FACADE_COMPATIBILITY_REMOVAL",
    "Layer1ManagementFacade",
    "MongoManagementFacade",
    "mongodb_descriptor_reader",
]
