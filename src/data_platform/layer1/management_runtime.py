"""Provider-neutral production facade for Layer 1 management and durable runs."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

from sqlalchemy import select

from data_platform.foundation.infrastructure.db.session import DatabaseRuntime
from data_platform.layer1.connector_adapters.application.descriptor_reader import (
    CatalogDescriptorReader,
)
from data_platform.layer1.connector_adapters.application.runtime_registry import (
    ConnectorRuntimeBinding,
    ConnectorRuntimeRegistry,
    ConnectorRuntimeUnavailable,
)
from data_platform.layer1.connector_adapters.domain.descriptors import (
    AdapterBinding,
    AdapterCapability,
    AdapterDescriptor,
    AdapterPin,
    AdapterStatus,
)
from data_platform.layer1.connector_adapters.domain.descriptors import (
    SourceType as AdapterSourceType,
)
from data_platform.layer1.connector_adapters.domain.drive_traversal import (
    DriveTraversalCheckpointV1,
)
from data_platform.layer1.connector_adapters.domain.registry import AdapterCatalog
from data_platform.layer1.source_registry.application.commands.register_source import RegisterSource
from data_platform.layer1.source_registry.application.models import (
    AccessContext,
    CommandMetadata,
    ConfigurationInput,
    RegisterSourceInput,
)
from data_platform.layer1.source_registry.application.ports.facts import (
    AdapterDescriptorReader,
    OwnerFact,
)
from data_platform.layer1.source_registry.application.ports.persistence import UnitOfWorkFactory
from data_platform.layer1.source_registry.application.projections import SourceFilter
from data_platform.layer1.source_registry.application.queries.sources import ListSources
from data_platform.layer1.source_registry.domain.identifiers import DisplayName, OwnerId, SourceKey
from data_platform.layer1.source_registry.infrastructure.credentials import (
    EncryptedFileCredentialVault,
)
from data_platform.layer1.source_registry.infrastructure.db.m03_gateway import (
    SqlM03SourceRegistryGateway,
)
from data_platform.layer1.source_registry.infrastructure.db.models import (
    ConfigVersionRow,
    SourceRow,
)
from data_platform.layer1.source_registry.infrastructure.db.query_repository import (
    SqlSourceQueryRepository,
)
from data_platform.layer1.source_registry.infrastructure.db.unit_of_work import SqlUnitOfWork
from data_platform.layer1.source_registry.infrastructure.uuid7 import SystemUuid7Generator
from data_platform.layer1.validation_discovery.application.commands.build_candidate import (
    build_candidate,
)
from data_platform.layer1.validation_discovery.application.durable_workflow import (
    DurableRunCoordinator,
)
from data_platform.layer1.validation_discovery.domain.runs import RunAggregate
from data_platform.layer1.validation_discovery.domain.values import (
    AdapterSnapshot,
    ExecutionBudget,
    RunSnapshot,
    RunState,
)
from data_platform.layer1.validation_discovery.infrastructure.artefacts.store import (
    InMemoryArtefactStore,
)
from data_platform.layer1.validation_discovery.infrastructure.db.artefact_repository import (
    SqlArtefactRepository,
)
from data_platform.layer1.validation_discovery.infrastructure.db.drive_checkpoint_store import (
    SqlDriveCheckpointStore,
)
from data_platform.layer1.validation_discovery.infrastructure.db.models import (
    DiscoveryRunRow,
    ManifestCandidateRow,
    SourceManifestRow,
    ValidationRunRow,
)

MONGODB_ADAPTER_CHECKSUM = hashlib.sha256(b"mongodb-metadata-adapter:1.0.0").hexdigest()
GOOGLE_DRIVE_ADAPTER_CHECKSUM = hashlib.sha256(b"google-drive-metadata-adapter:1.0.0").hexdigest()
MONGODB_FACADE_COMPATIBILITY_REMOVAL = "2.0"
# Compatibility re-export for callers that historically imported this enum from the facade.
SourceType = AdapterSourceType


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
        self, organization_id: str, principal_id: str, roles: frozenset[str], page_size: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        context = self._context(organization_id, principal_id, roles)
        page = self._list.execute(
            SourceFilter(organization_id=organization_id, page_size=page_size), context
        )
        return [self.source(str(item.source_id)) for item in page.items], page.next_cursor

    def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
        connector_key = str(body.get("connector_key", ""))
        binding = self._runtimes.for_connector(connector_key)
        organization_id = str(body["organization_id"])
        actor = str(body["requested_by"])
        roles = frozenset(
            item.strip() for item in str(body.get("roles", "")).split(",") if item.strip()
        )
        owner_id = str(body["technical_owner_id"])
        register = RegisterSource(
            self._uow_factory,
            _RequestOwnerDirectory(organization_id, frozenset({owner_id})),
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
                business_owner_id=None,
            ),
            CommandMetadata(
                context=context,
                idempotency_key=str(body["idempotency_key"]),
                occurred_at=datetime.now(UTC),
            ),
        )
        return self.source(str(result.body["source_id"]))

    def source(self, source_id: str) -> dict[str, Any]:
        identifier = UUID(source_id)
        with self._database.session_factory() as session:
            source = session.get(SourceRow, identifier)
            if source is None:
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
        return self.run(str(persisted))

    def run(self, run_id: str) -> dict[str, Any]:
        identifier = UUID(run_id)
        for kind in ("validation", "discovery"):
            run = self._runs.get(kind, identifier)
            if run is not None:
                return self._run_projection(kind, run)
        raise LookupError("run was not found")

    def list_runs(self) -> tuple[list[dict[str, Any]], str | None]:
        with self._database.session_factory() as session:
            values: list[dict[str, Any]] = []
            for kind, row_type in (("validate", ValidationRunRow), ("discover", DiscoveryRunRow)):
                rows = session.execute(
                    select(row_type).order_by(row_type.queued_at.desc()).limit(100)
                ).scalars()
                values.extend(self._row_projection(kind, row) for row in rows)
        values.sort(key=lambda item: str(item["created_at"]), reverse=True)
        return values, None

    def list_assets(self) -> tuple[list[dict[str, Any]], str | None]:
        with self._database.session_factory() as session:
            rows = session.execute(
                select(ManifestCandidateRow).order_by(ManifestCandidateRow.created_at.desc())
            ).scalars()
            assets = [asset for row in rows for asset in self._candidate_assets(row)]
        return assets, None

    def asset(self, asset_id: str) -> dict[str, Any]:
        items, _ = self.list_assets()
        for item in items:
            if item["asset_id"] == asset_id:
                return item
        raise LookupError("asset was not found")

    def cancel(self, run_id: str) -> dict[str, Any]:
        identifier = UUID(run_id)
        for kind in ("validation", "discovery"):
            if self._runs.get(kind, identifier) is not None:
                return self._run_projection(
                    kind, self._runs.cancel(kind, identifier, datetime.now(UTC))
                )
        raise LookupError("run was not found")

    def retry(self, run_id: str) -> dict[str, Any]:
        """Resume only a durable PARTIAL discovery with its original immutable snapshot."""
        identifier = UUID(run_id)
        discovery = self._runs.get("discovery", identifier)
        if discovery is None:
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
                    page = runtime.discover(cursor, page_size=200)
                    items.extend(
                        {
                            "kind": item.kind.value,
                            "identity": item.qualified_name,
                            "parent": item.parent_qualified_name,
                            "technical_metadata": item.attributes,
                            "eligibility_state": self._eligibility_state(
                                run.snapshot.connector_key, item.attributes
                            ),
                            "eligibility_reason": self._eligibility_reason(
                                run.snapshot.connector_key, item.attributes
                            ),
                            "fact_origin": "DISCOVERED",
                        }
                        for item in page.items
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
            page_items = [
                {
                    "kind": item.kind.value,
                    "identity": item.qualified_name,
                    "parent": item.parent_qualified_name,
                    "technical_metadata": item.attributes,
                    "eligibility_state": self._eligibility_state(
                        run.snapshot.connector_key, item.attributes
                    ),
                    "eligibility_reason": self._eligibility_reason(
                        run.snapshot.connector_key, item.attributes
                    ),
                    "fact_origin": "DISCOVERED",
                }
                for item in page.items
            ]
            items.extend(page_items)
            checkpoint = page.checkpoint
            self._drive_checkpoints.save(run.run_id, checkpoint, items, datetime.now(UTC))

        self._save_candidate(run, items)
        return run.finish(RunState.SUCCEEDED, now=datetime.now(UTC))

    def _save_candidate(self, run: RunAggregate, items: list[dict[str, object]]) -> None:
        candidate = build_candidate(
            candidate_id=uuid4(),
            source_id=run.snapshot.source_id,
            config_version_id=run.snapshot.config_version_id,
            discovery_run_id=run.run_id,
            items=items,
            previous=None,
            created_at=datetime.now(UTC),
            artefacts=InMemoryArtefactStore(),
        )
        with self._database.session_factory.begin() as session:
            SqlArtefactRepository(session, run.snapshot.organization_id).save_candidate(candidate)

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
        return self._candidate_assets(row) if row is not None else []

    @staticmethod
    def _candidate_assets(row: ManifestCandidateRow) -> list[dict[str, Any]]:
        inline = row.structure.get("inline")
        if inline is None:
            return []
        values = json.loads(str(inline))
        return [
            {
                **item,
                "asset_id": hashlib.sha256(
                    f"{row.candidate_id}:{item['identity']}".encode()
                ).hexdigest()[:32],
                "source_id": str(row.source_id),
                "hierarchy": Layer1ManagementFacade._hierarchy(item),
                "eligibility_reason": item.get(
                    "eligibility_reason", "Metadata eligibility has not been evaluated."
                ),
            }
            for item in values
        ]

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
            "allowed_actions": ["CANCEL"]
            if run.state in {RunState.QUEUED, RunState.RUNNING}
            else [],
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
            "allowed_actions": ["CANCEL"] if row.state in {"QUEUED", "RUNNING"} else [],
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
                values.append({"kind": "ROOT", "identity": f"gdrive://{root_id}"})
            if parent and parent not in {f"gdrive://{root_id}", identity}:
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

    @staticmethod
    def _eligibility_state(connector_key: str, metadata: dict[str, Any]) -> str:
        if connector_key != "google-drive":
            return "ELIGIBLE"
        mime = str(metadata.get("mime_type") or "")
        if mime == "application/vnd.google-apps.shortcut":
            return "NEEDS_REVIEW"
        if mime in {
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "text/plain",
        }:
            return "ELIGIBLE"
        return "OUT_OF_SCOPE"

    @classmethod
    def _eligibility_reason(cls, connector_key: str, metadata: dict[str, Any]) -> str:
        state = cls._eligibility_state(connector_key, metadata)
        return {
            "ELIGIBLE": "Metadata matches the connector eligibility policy.",
            "NEEDS_REVIEW": "Shortcut metadata requires an explicit review decision.",
            "OUT_OF_SCOPE": "Metadata type is outside the current connector contract.",
        }[state]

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
