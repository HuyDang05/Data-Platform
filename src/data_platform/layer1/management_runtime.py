"""Provider-neutral production facade for Layer 1 management and durable runs."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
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
from data_platform.layer1.validation_discovery.domain.asset_policy import (
    ELIGIBILITY_POLICY_VERSION,
    evaluate_asset,
)
from data_platform.layer1.validation_discovery.domain.runs import RunAggregate
from data_platform.layer1.validation_discovery.domain.values import (
    AdapterSnapshot,
    ExecutionBudget,
    RunSnapshot,
    RunState,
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


class _RejectingExternalArtefactStore:
    """Make the current durable inline-only management boundary fail explicitly."""

    def put_immutable(self, chunks: Iterable[bytes], checksum: str) -> str:
        del chunks, checksum
        raise ValueError("candidate structure exceeds the durable inline storage limit")

    def get(self, uri: str) -> Iterable[bytes]:
        raise ValueError(f"external candidate artefact is unavailable: {uri}")

    def checksum(self, uri: str) -> str:
        raise ValueError(f"external candidate artefact is unavailable: {uri}")

    def delete_candidate(self, uri: str) -> None:
        raise ValueError(f"external candidate artefact is unavailable: {uri}")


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

    def list_candidates(self) -> tuple[list[dict[str, Any]], str | None]:
        with self._database.session_factory() as session:
            rows = session.execute(
                select(ManifestCandidateRow).order_by(ManifestCandidateRow.created_at.desc())
            ).scalars()
            values = [self._candidate_projection(row) for row in rows]
        return values, None

    def candidate(self, candidate_id: str) -> dict[str, Any]:
        with self._database.session_factory() as session:
            row = session.get(ManifestCandidateRow, UUID(candidate_id))
            if row is None:
                raise LookupError("candidate was not found")
            return self._candidate_projection(row)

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
                    current = self._runs.get("discovery", run.run_id)
                    now = datetime.now(UTC)
                    if current is not None and current.state is RunState.CANCELLED:
                        return run.finish(
                            RunState.CANCELLED, now=now, code="CANCELLED_BY_CALLER"
                        )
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
                artefacts=_RejectingExternalArtefactStore(),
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
                "candidate_id": str(row.candidate_id),
                "candidate_checksum": getattr(row, "fingerprint", ""),
                "candidate_version": getattr(row, "change_type", ""),
                "candidate_created_at": getattr(row, "created_at", datetime.min).isoformat(),
                "policy_version": str(
                    getattr(row, "provenance", {}).get("policy_version") or ""
                ),
                "candidate_provenance": getattr(row, "provenance", {}),
                "eligibility_reason": item.get(
                    "eligibility_reason", "Metadata eligibility has not been evaluated."
                ),
            }
            for item in values
        ]

    @classmethod
    def _candidate_projection(cls, row: ManifestCandidateRow) -> dict[str, Any]:
        assets = cls._candidate_assets(row)
        review_required = any(item["eligibility_state"] == "NEEDS_REVIEW" for item in assets)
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
            "expected_manifest_version": 0,
            "publication_gate": "REVIEW_REQUIRED" if review_required else "READY_FOR_REVIEW",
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
