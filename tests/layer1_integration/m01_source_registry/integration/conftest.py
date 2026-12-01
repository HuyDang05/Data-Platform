"""Module-local API composition using deterministic public-port fakes."""

from dataclasses import dataclass
from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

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
from data_platform.layer1_integration.m01_source_registry.application.queries.history import (
    GetAuditHistory,
    GetConfigHistory,
)
from data_platform.layer1_integration.m01_source_registry.application.queries.sources import (
    GetSource,
    ListSources,
)
from data_platform.layer1_integration.m01_source_registry.composition import (
    create_source_registry_app,
)
from tests.layer1_integration.m01_source_registry.unit.fakes import (
    AdapterDescriptorFake,
    CredentialDirectoryFake,
    MemoryState,
    MemoryUoWFactory,
    OwnerDirectoryFake,
    PublishFactReaderFake,
    UuidSequence,
)
from tests.layer1_integration.m01_source_registry.unit.helpers import NOW


@dataclass(frozen=True, slots=True)
class FixedClock:
    value: datetime = NOW

    def now(self) -> datetime:
        return self.value


@pytest.fixture
def api_runtime() -> tuple[TestClient, MemoryState, PublishFactReaderFake]:
    state = MemoryState()
    factory = MemoryUoWFactory(state)
    ids = UuidSequence()
    publish_facts = PublishFactReaderFake()
    container = SimpleNamespace(
        clock=FixedClock(),
        register_source=RegisterSource(
            factory,
            OwnerDirectoryFake(),
            CredentialDirectoryFake(),
            ids,
            AdapterDescriptorFake(),
        ),
        create_config_version=CreateConfigVersion(
            factory, CredentialDirectoryFake(), ids, AdapterDescriptorFake()
        ),
        update_source=UpdateSource(factory, OwnerDirectoryFake(), ids),
        publish_config_version=PublishConfigVersion(
            factory, AdapterDescriptorFake(), publish_facts, ids
        ),
        disable_source=DisableSource(factory, ids),
        create_archive_confirmation=CreateArchiveConfirmation(factory, ids),
        archive_source=ArchiveSource(factory, ids),
        get_source=GetSource(factory),
        list_sources=ListSources(factory),
        get_config_history=GetConfigHistory(factory),
        get_audit_history=GetAuditHistory(factory),
    )
    app: FastAPI = create_source_registry_app(container)  # type: ignore[arg-type]
    return TestClient(app), state, publish_facts
