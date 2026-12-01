"""Module-local L1-M01 composition used by tests and the gated CP01 surface."""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer1_integration.m01_source_registry.api.errors import (
    request_validation_error_handler,
    source_registry_error_handler,
)
from data_platform.layer1_integration.m01_source_registry.api.router import router
from data_platform.layer1_integration.m01_source_registry.application.commands.archive_source import (
    ArchiveSource,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.create_archive_confirmation import (
    CreateArchiveConfirmation,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.create_config_version import (
    CreateConfigVersion,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.disable_source import (
    DisableSource,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.publish_config_version import (
    PublishConfigVersion,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.register_source import (
    RegisterSource,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.update_source import (
    UpdateSource,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorReader,
    CredentialDirectory,
    OwnerDirectory,
    PublishFactReader,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.runtime import (
    Clock,
    EventPublisher,
)
from data_platform.layer1_integration.m01_source_registry.application.queries.history import (
    GetAuditHistory,
    GetConfigHistory,
)
from data_platform.layer1_integration.m01_source_registry.application.queries.sources import (
    GetSource,
    ListSources,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.unit_of_work import (
    SqlUnitOfWork,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.outbox_dispatcher import (
    OutboxDispatcher,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.uuid7 import (
    SystemUuid7Generator,
)


@dataclass(frozen=True, slots=True)
class SourceRegistryContainer:
    clock: Clock
    register_source: RegisterSource
    create_config_version: CreateConfigVersion
    update_source: UpdateSource
    publish_config_version: PublishConfigVersion
    disable_source: DisableSource
    create_archive_confirmation: CreateArchiveConfirmation
    archive_source: ArchiveSource
    get_source: GetSource
    list_sources: ListSources
    get_config_history: GetConfigHistory
    get_audit_history: GetAuditHistory
    outbox_dispatcher: OutboxDispatcher


def build_source_registry_container(
    *,
    session_factory: sessionmaker[Session],
    clock: Clock,
    owners: OwnerDirectory,
    credentials: CredentialDirectory,
    adapters: AdapterDescriptorReader,
    publish_facts: PublishFactReader,
    publisher: EventPublisher,
) -> SourceRegistryContainer:
    def new_uow() -> SqlUnitOfWork:
        return SqlUnitOfWork(session_factory)

    uow_factory = cast(UnitOfWorkFactory, new_uow)
    uuid7 = SystemUuid7Generator()
    return SourceRegistryContainer(
        clock=clock,
        register_source=RegisterSource(uow_factory, owners, credentials, uuid7, adapters),
        create_config_version=CreateConfigVersion(uow_factory, credentials, uuid7, adapters),
        update_source=UpdateSource(uow_factory, owners, uuid7),
        publish_config_version=PublishConfigVersion(uow_factory, adapters, publish_facts, uuid7),
        disable_source=DisableSource(uow_factory, uuid7),
        create_archive_confirmation=CreateArchiveConfirmation(uow_factory, uuid7),
        archive_source=ArchiveSource(uow_factory, uuid7),
        get_source=GetSource(uow_factory),
        list_sources=ListSources(uow_factory),
        get_config_history=GetConfigHistory(uow_factory),
        get_audit_history=GetAuditHistory(uow_factory),
        outbox_dispatcher=OutboxDispatcher(session_factory, publisher),
    )


def create_source_registry_app(container: SourceRegistryContainer) -> FastAPI:
    app = FastAPI(title="L1-M01 Source Registry Management API", version="1.0.0")
    app.state.source_registry = container
    app.add_exception_handler(SourceRegistryError, source_registry_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, request_validation_error_handler)  # type: ignore[arg-type]
    app.include_router(router)
    return app
