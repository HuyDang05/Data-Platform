"""Opt-in Demo-0..3 composition over foundation, M01 and the PostgreSQL metadata adapter."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import FastAPI

from data_platform import __version__
from data_platform.bootstrap import RuntimeContainer, build_runtime
from data_platform.demo.management_console import DemoManagementService, create_demo_app
from data_platform.layer1.connector_adapters.infrastructure.postgresql.composition import (
    build_operational_postgresql_adapter,
)
from data_platform.layer1.source_registry.application.ports.facts import (
    AdapterDescriptorFact,
    AdapterDescriptorStatus,
    ConnectorActionDecisionFact,
    CredentialFact,
    OwnerFact,
    PublishFact,
)
from data_platform.layer1.source_registry.composition import (
    SourceRegistryContainer,
    build_source_registry_container,
)
from data_platform.layer1.source_registry.domain.configuration import AdapterPin
from data_platform.layer1.source_registry.domain.enums import CredentialType, SourceType
from data_platform.layer1.source_registry.domain.events import OutboxFact
from data_platform.layer1.source_registry.infrastructure.db.m03_gateway import (
    SqlM03SourceRegistryGateway,
)
from data_platform.layer1.source_registry.infrastructure.db.publication_participant import (
    SqlSourcePublicationParticipant,
)
from data_platform.layer1.validation_discovery.infrastructure.synchronous_workflow import (
    SynchronousPostgreSQLWorkflow,
)
from data_platform.shared.kernel.build import ApplicationBuild


class DemoOwnerDirectory:
    def __init__(self, organization_id: str) -> None:
        self._organization_id = organization_id

    def get_owner(self, owner_id: str) -> OwnerFact:
        return OwnerFact(owner_id, self._organization_id, True)


class DemoCredentialDirectory:
    def __init__(self, organization_id: str, reference_id: UUID) -> None:
        self._organization_id = organization_id
        self._reference_id = reference_id

    def get_credential(self, reference_id: UUID) -> CredentialFact | None:
        if reference_id != self._reference_id:
            return None
        return CredentialFact(
            reference_id,
            self._organization_id,
            CredentialType.USERNAME_PASSWORD,
            "configured-operational-secret-v1",
            True,
        )


class DemoAdapterDescriptorDirectory:
    _CAPABILITIES = frozenset({"VALIDATE_CONNECTION", "DISCOVER_STRUCTURE"})

    @staticmethod
    def _descriptor(source_type: SourceType) -> AdapterDescriptorFact | None:
        if source_type is not SourceType.POSTGRESQL:
            return None
        return AdapterDescriptorFact(
            source_type=source_type,
            key="postgresql",
            version="1.0.0-demo",
            checksum="d" * 64,
            status=AdapterDescriptorStatus.ENABLED,
            capabilities=DemoAdapterDescriptorDirectory._CAPABILITIES,
        )

    def select_for_new_config(
        self, source_type: SourceType, required_major: int
    ) -> AdapterDescriptorFact | None:
        return self._descriptor(source_type) if required_major == 1 else None

    def get_exact(
        self, source_type: SourceType, adapter_pin: AdapterPin
    ) -> AdapterDescriptorFact | None:
        descriptor = self._descriptor(source_type)
        if descriptor is None:
            return None
        expected = (descriptor.key, descriptor.version, descriptor.checksum)
        actual = (adapter_pin.key, adapter_pin.version, adapter_pin.checksum)
        return descriptor if actual == expected else None

    def evaluate_connector_action(
        self, source_type: SourceType, action: str
    ) -> ConnectorActionDecisionFact:
        descriptor = self._descriptor(source_type)
        allowed = descriptor is not None and action in {
            "CREATE_SOURCE",
            "VALIDATE",
            "DISCOVER",
            "PUBLISH",
        }
        return ConnectorActionDecisionFact(
            "postgresql" if descriptor else None,
            action,
            allowed,
            "LEGACY_DEMO_ALLOWED" if allowed else "LEGACY_DEMO_UNSUPPORTED",
            "legacy demo profile decision",
            frozenset({"CREATE_SOURCE", "VALIDATE", "DISCOVER", "PUBLISH"})
            if allowed
            else frozenset(),
        )


class DemoPublishFactReader:
    def __init__(self) -> None:
        self._validations: dict[tuple[UUID, UUID], UUID] = {}
        self._discoveries: dict[tuple[UUID, UUID], tuple[UUID, datetime]] = {}

    def record_validation(self, source_id: UUID, config_id: UUID, fact_id: UUID) -> None:
        self._validations[(source_id, config_id)] = fact_id

    def record_discovery(self, source_id: UUID, config_id: UUID, fact_id: UUID) -> None:
        self._discoveries[(source_id, config_id)] = (fact_id, datetime.now(UTC))

    def get_publish_fact(self, source_id: UUID, config_version_id: UUID) -> PublishFact | None:
        key = (source_id, config_version_id)
        validation_id = self._validations.get(key)
        discovery = self._discoveries.get(key)
        if validation_id is None or discovery is None:
            return None
        discovery_id, observed_at = discovery
        return PublishFact(
            source_id=source_id,
            config_version_id=config_version_id,
            validation_fact_id=validation_id,
            discovery_fact_id=discovery_id,
            validation_succeeded=True,
            discovery_succeeded=True,
            candidate_observed_at=observed_at,
        )


class DisabledDemoOutboxPublisher:
    def publish(self, event: OutboxFact) -> None:
        del event
        raise RuntimeError("outbox dispatch is outside the Demo-0..3 profile")


@dataclass(slots=True)
class DemoRuntime:
    foundation: RuntimeContainer
    source_registry: SourceRegistryContainer
    service: DemoManagementService
    m03: SynchronousPostgreSQLWorkflow

    def close(self) -> None:
        self.foundation.database.close()


def local_demo_build() -> ApplicationBuild:
    """Return a visibly synthetic identity for the opt-in, non-production demo process."""
    return ApplicationBuild(
        application_name="data-platform",
        application_version=__version__,
        source_revision="0" * 40,
        built_at=datetime.now(UTC),
        supported_migration_heads=frozenset({"f000_0001"}),
    )


def build_demo_runtime() -> DemoRuntime:
    foundation = build_runtime(build=local_demo_build())
    reference_id = uuid5(
        NAMESPACE_URL,
        f"data-platform:{foundation.settings.tenant_id}:operational-postgresql",
    )
    publish_facts = DemoPublishFactReader()
    source_registry = build_source_registry_container(
        session_factory=foundation.database.session_factory,
        clock=foundation.clock,
        owners=DemoOwnerDirectory(foundation.settings.tenant_id),
        credentials=DemoCredentialDirectory(foundation.settings.tenant_id, reference_id),
        adapters=DemoAdapterDescriptorDirectory(),
        publish_facts=publish_facts,
        publisher=DisabledDemoOutboxPublisher(),
    )
    connector = build_operational_postgresql_adapter(
        credential_ref_id=reference_id,
        username=foundation.settings.operational_user,
        password_file=foundation.settings.operational_password_file,
        descriptor_version="1.0.0-demo",
        descriptor_checksum="d" * 64,
    )
    m03 = SynchronousPostgreSQLWorkflow(
        session_factory=foundation.database.session_factory,
        sources=SqlM03SourceRegistryGateway(foundation.database.session_factory),
        publisher=SqlSourcePublicationParticipant(),
        connector=connector,
    )
    service = DemoManagementService(source_registry, foundation.settings, m03)
    return DemoRuntime(foundation, source_registry, service, m03)


def create_demo_process(runtime: DemoRuntime | None = None) -> FastAPI:
    active = runtime or build_demo_runtime()
    static_dir = Path(__file__).resolve().parents[3] / "frontend" / "management-console"
    app = create_demo_app(
        service=active.service,
        health=active.foundation.health,
        static_dir=static_dir,
        workflow=active.m03,
    )
    app.state.demo_runtime = active
    return app
