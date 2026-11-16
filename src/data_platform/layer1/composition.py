"""Production Layer 1 composition boundary.

The runtime is deliberately capability-gated: catalog/readiness can be composed while provider
execution remains unavailable. This module never imports the legacy demo service.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar, Protocol, cast
from uuid import UUID, uuid4

from celery import Celery

from data_platform.foundation.infrastructure.db.session import DatabaseRuntime
from data_platform.layer1.connector_adapters.application.descriptor_reader import (
    CatalogDescriptorReader,
)
from data_platform.layer1.connector_adapters.application.runtime_registry import (
    ConnectorRuntimeBinding,
    ConnectorRuntimeRegistry,
    ConnectorRuntimeUnavailable,
)
from data_platform.layer1.connector_adapters.composition import build_connector_catalog_service
from data_platform.layer1.connector_adapters.domain.descriptors import (
    AdapterBinding,
    AdapterCapability,
    AdapterDescriptor,
    AdapterStatus,
)
from data_platform.layer1.connector_adapters.domain.descriptors import (
    SourceType as AdapterSourceType,
)
from data_platform.layer1.connector_adapters.domain.registry import AdapterCatalog
from data_platform.layer1.connector_adapters.infrastructure.asset_readers import (
    GoogleDrivePublishedAssetReader,
    MongoPublishedAssetReader,
)
from data_platform.layer1.connector_adapters.infrastructure.current_asset_authorization import (
    CurrentPublishedAssetAuthorization,
    CurrentPublishedFileAuthorization,
)
from data_platform.layer1.connector_adapters.infrastructure.google_drive import (
    GoogleDriveClientFactory,
)
from data_platform.layer1.connector_adapters.infrastructure.runtime_factories import (
    GoogleDriveRuntimeFactory,
    MongoDBRuntimeFactory,
)
from data_platform.layer1.connector_adapters.infrastructure.wave_a import DriveMetadataClient
from data_platform.layer1.contracts.v1 import PublishedStructuredAssetReaderV2
from data_platform.layer1.contracts.v2 import PublishedFileAssetReaderV2
from data_platform.layer1.management_runtime import (
    GOOGLE_DRIVE_ADAPTER_CHECKSUM,
    MONGODB_ADAPTER_CHECKSUM,
    Layer1ManagementFacade,
)
from data_platform.layer1.source_registry.application.models import (
    AccessContext,
    ConfigurationInput,
)
from data_platform.layer1.source_registry.application.ports.facts import (
    AdapterDescriptorFact,
    ConnectorActionDecisionFact,
)
from data_platform.layer1.source_registry.application.ports.persistence import UnitOfWorkFactory
from data_platform.layer1.source_registry.application.projections import SourceFilter
from data_platform.layer1.source_registry.application.queries.sources import ListSources
from data_platform.layer1.source_registry.domain.configuration import AdapterPin as M01AdapterPin
from data_platform.layer1.source_registry.domain.endpoints import (
    GoogleDriveEndpoint,
    MongoDBEndpoint,
)
from data_platform.layer1.source_registry.domain.enums import SourceType, TlsMode
from data_platform.layer1.source_registry.domain.scopes import GoogleDriveScope, MongoDBScope
from data_platform.layer1.source_registry.infrastructure.credentials import (
    EncryptedFileCredentialVault,
    ServiceAccountMaterial,
)
from data_platform.layer1.source_registry.infrastructure.db.unit_of_work import SqlUnitOfWork
from data_platform.layer1.validation_discovery.application.durable_workflow import (
    DurableRunCoordinator,
    RunDispatcher,
)
from data_platform.layer1.validation_discovery.contracts.v1 import OperationalSourceConfigV1
from data_platform.layer1.validation_discovery.infrastructure.db.durable_run_store import (
    SqlDurableRunStore,
)
from data_platform.layer1.validation_discovery.workers import register_run_tasks
from data_platform.layer5.management_gateway.application import (
    CredentialVault,
    GatewayService,
    SourceReader,
)


@dataclass(frozen=True, slots=True)
class Layer1Composition:
    database: DatabaseRuntime
    celery: Celery
    management_gateway: GatewayService
    durable_runs: DurableRunCoordinator
    provider_execution_ready: bool
    structured_asset_reader: PublishedStructuredAssetReaderV2
    file_asset_reader: PublishedFileAssetReaderV2
    current_asset_lookup: Callable[[str, object, object], object | None]

    @property
    def ready(self) -> bool:
        """Management reads are ready even while all providers remain non-AVAILABLE."""
        return True


def build_layer1_composition(
    *,
    database: DatabaseRuntime,
    celery: Celery,
    credential_store_root: Path | None = None,
    enable_google_drive_runtime: bool = False,
    google_drive_client_factory: Callable[
        [ServiceAccountMaterial, OperationalSourceConfigV1], DriveMetadataClient
    ]
    | None = None,
) -> Layer1Composition:
    catalog = build_connector_catalog_service(
        frozenset({"google-drive"}) if enable_google_drive_runtime else frozenset()
    )
    if credential_store_root is None:
        raise ValueError("credential_store_root is required for production source management")
    credential_vault = EncryptedFileCredentialVault(credential_store_root)
    durable_runs = DurableRunCoordinator(
        SqlDurableRunStore(database.session_factory), CeleryRunDispatcher(celery)
    )
    resolved_drive_client_factory = google_drive_client_factory
    if enable_google_drive_runtime and resolved_drive_client_factory is None:
        resolved_drive_client_factory = GoogleDriveClientFactory()
    drive_factory = GoogleDriveRuntimeFactory(resolved_drive_client_factory)
    runtime_registry = ConnectorRuntimeRegistry(
        (
            ConnectorRuntimeBinding(
                connector_key="mongodb",
                descriptor=_runtime_descriptor(
                    "mongodb-metadata",
                    AdapterSourceType.MONGODB,
                    MONGODB_ADAPTER_CHECKSUM,
                ),
                config_schema_version="1.0",
                parse_configuration=_parse_mongodb_configuration,
                resolve_credential=lambda value: credential_vault.resolve_username_password(
                    cast(OperationalSourceConfigV1, value).credential_ref_id,
                    cast(OperationalSourceConfigV1, value).organization_id,
                ),
                runtime_factory=MongoDBRuntimeFactory(),
                policy_version="mongodb-metadata-v1",
                cleanup=_close_runtime,
            ),
            ConnectorRuntimeBinding(
                connector_key="google-drive",
                descriptor=_runtime_descriptor(
                    "google-drive-metadata",
                    AdapterSourceType.GOOGLE_DRIVE,
                    GOOGLE_DRIVE_ADAPTER_CHECKSUM,
                ),
                config_schema_version="1.0",
                parse_configuration=_parse_google_drive_configuration,
                resolve_credential=lambda value: credential_vault.resolve_service_account(
                    cast(OperationalSourceConfigV1, value).credential_ref_id,
                    cast(OperationalSourceConfigV1, value).organization_id,
                ),
                runtime_factory=drive_factory,
                policy_version="google-drive-metadata-v1",
                cleanup=_close_runtime,
                executable=enable_google_drive_runtime and drive_factory.available,
            ),
        )
    )

    descriptor_reader = _ExecutableRuntimeDescriptorReader(runtime_registry)
    source_reader = Layer1ManagementFacade(
        database,
        credential_vault,
        durable_runs,
        runtime_registry,
        descriptor_reader,
    )
    now = lambda: datetime.now(UTC)  # noqa: E731 - protocol-compatible clock callback
    structured_asset_reader = MongoPublishedAssetReader(
        credential_vault,
        current_authorizer=CurrentPublishedAssetAuthorization(
            source_reader.resolve_published_asset,
            now,
        ),
    )
    file_asset_reader = GoogleDrivePublishedAssetReader(
        credential_vault,
        current_file_authorizer=CurrentPublishedFileAuthorization(
            source_reader.resolve_published_file,
            now,
        ),
    )

    def execute_validation(run_id: UUID) -> None:
        source_reader.execute_validation(run_id)

    def execute_discovery(run_id: UUID) -> None:
        source_reader.execute_discovery(run_id)

    register_run_tasks(celery, execute_validation, execute_discovery)
    return Layer1Composition(
        database=database,
        celery=celery,
        management_gateway=GatewayService(
            catalog,
            cast(SourceReader, source_reader),
            cast(CredentialVault, credential_vault),
        ),
        durable_runs=durable_runs,
        provider_execution_ready=any(
            item.runtime_status.value == "AVAILABLE" for item in catalog.list_definitions()
        ),
        structured_asset_reader=structured_asset_reader,
        file_asset_reader=file_asset_reader,
        current_asset_lookup=source_reader.resolve_published_asset,
    )


class CeleryRunDispatcher(RunDispatcher):
    TASKS: ClassVar[dict[str, str]] = {
        "validation": "layer1.m03.execute_validation",
        "discovery": "layer1.m03.execute_discovery",
    }

    def __init__(self, celery: Celery) -> None:
        self._celery = celery

    def dispatch(self, kind: str, run_id: UUID) -> None:
        try:
            task_name = self.TASKS[kind]
        except KeyError as error:
            raise ValueError("unknown run kind") from error
        self._celery.send_task(
            task_name,
            args=[str(run_id)],
            queue="layer1.m03.runs.v1",
            ignore_result=True,
        )


class _Closable(Protocol):
    def close(self) -> None: ...


class _ExecutableRuntimeDescriptorReader:
    """M01 consumer adapter aligned with the active runtime profile, not catalog marketing state."""

    def __init__(self, registry: ConnectorRuntimeRegistry) -> None:
        self._registry = registry
        self._delegate = CatalogDescriptorReader(
            AdapterCatalog(
                tuple(
                    # The business catalog resolves descriptor facts only; provider creation stays
                    # behind ConnectorRuntimeRegistry.
                    _adapter_binding(binding)
                    for binding in registry.bindings()
                )
            )
        )

    def select_for_new_config(
        self, source_type: SourceType, required_major: int
    ) -> AdapterDescriptorFact | None:
        return self._delegate.select_for_new_config(source_type, required_major)

    def get_exact(
        self, source_type: SourceType, adapter_pin: M01AdapterPin
    ) -> AdapterDescriptorFact | None:
        return self._delegate.get_exact(source_type, adapter_pin)

    def evaluate_connector_action(
        self, source_type: SourceType, action: str
    ) -> ConnectorActionDecisionFact:
        connector_key = {
            SourceType.MONGODB: "mongodb",
            SourceType.GOOGLE_DRIVE: "google-drive",
        }.get(source_type)
        if connector_key is None:
            return ConnectorActionDecisionFact(
                None,
                action,
                False,
                "L1-CONNECTOR-NOT-AVAILABLE",
                "connector runtime is not available",
                frozenset(),
            )
        try:
            self._registry.for_connector(connector_key)
        except ConnectorRuntimeUnavailable:
            return ConnectorActionDecisionFact(
                connector_key,
                action,
                False,
                "L1-CONNECTOR-NOT-AVAILABLE",
                "connector runtime is not available",
                frozenset(),
            )
        allowed_actions = frozenset({"CREATE_SOURCE", "VALIDATE", "DISCOVER"})
        allowed = action in allowed_actions
        return ConnectorActionDecisionFact(
            connector_key,
            action,
            allowed,
            "L1-CONNECTOR-ACTION-ALLOWED" if allowed else "L1-CONNECTOR-ACTION-DENIED",
            "action is allowed by the active runtime profile"
            if allowed
            else "action is not provided by the active runtime profile",
            allowed_actions,
        )


def _adapter_binding(binding: ConnectorRuntimeBinding) -> AdapterBinding:
    return AdapterBinding(binding.descriptor, object)


def _close_runtime(runtime: object) -> None:
    cast(_Closable, runtime).close()


def _runtime_descriptor(
    key: str, source_type: AdapterSourceType, checksum: str
) -> AdapterDescriptor:
    return AdapterDescriptor(
        key=key,
        version="1.0.0",
        source_type=source_type,
        checksum=checksum,
        status=AdapterStatus.ENABLED,
        capabilities=frozenset(
            {AdapterCapability.VALIDATE_CONNECTION, AdapterCapability.DISCOVER_STRUCTURE}
        ),
        supported_config_versions=frozenset({"1.0"}),
    )


def _parse_mongodb_configuration(body: Any) -> ConfigurationInput:
    endpoint = cast(dict[str, Any], body["endpoint"])
    scope = cast(dict[str, Any], body["scope"])
    return ConfigurationInput(
        source_type=SourceType.MONGODB,
        endpoint=MongoDBEndpoint(
            database=str(endpoint["database"]),
            tls_mode=TlsMode.REQUIRE,
            srv_host=str(endpoint["srv_host"]),
        ),
        scope=MongoDBScope(
            database=str(scope["database"]),
            include_collections=tuple(scope.get("include_collections") or ()),
            exclude_collections=tuple(scope.get("exclude_collections") or ()),
            id_bson_type=str(scope.get("id_bson_type") or "auto"),
        ),
        credential_ref_id=UUID(str(body["credential_ref"])),
    )


def _parse_google_drive_configuration(body: Any) -> ConfigurationInput:
    endpoint = cast(dict[str, Any], body["endpoint"])
    scope = cast(dict[str, Any], body["scope"])
    return ConfigurationInput(
        source_type=SourceType.GOOGLE_DRIVE,
        endpoint=GoogleDriveEndpoint(shared_drive_id=endpoint.get("shared_drive_id")),
        scope=GoogleDriveScope(
            root_folder_ids=tuple(scope.get("root_folder_ids") or ()),
            include_mime_types=tuple(scope.get("include_mime_types") or ()),
            include_shared_drives=bool(scope.get("include_shared_drives", False)),
            recursive=bool(scope.get("recursive", True)),
            include_shortcuts=bool(scope.get("include_shortcuts", False)),
            max_depth=int(scope.get("max_depth", 20)),
        ),
        credential_ref_id=UUID(str(body["credential_ref"])),
    )


class SourceRegistryQueryFacade:
    """Assembly adapter mapping M01 application projections to public gateway values."""

    def __init__(self, database: DatabaseRuntime) -> None:
        def new_uow() -> SqlUnitOfWork:
            return SqlUnitOfWork(database.session_factory)

        self._list = ListSources(cast(UnitOfWorkFactory, new_uow))

    def list_sources(
        self,
        organization_id: str,
        principal_id: str,
        roles: frozenset[str],
        page_size: int,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        context = AccessContext(organization_id, principal_id, roles, uuid4(), uuid4())
        page = self._list.execute(
            SourceFilter(
                organization_id=organization_id, page_size=page_size, cursor=cursor
            ),
            context,
        )
        return [asdict(item) for item in page.items], page.next_cursor


__all__ = ["Layer1Composition", "build_layer1_composition"]
