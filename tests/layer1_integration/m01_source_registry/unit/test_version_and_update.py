"""Application tests for immutable config versions and metadata updates."""

import pytest

from data_platform.layer1_integration.m01_source_registry.application.commands.create_config_version import (
    CreateConfigVersion,
    CreateConfigVersionInput,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.update_source import (
    UpdateSource,
    UpdateSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import DisplayName

from .fakes import (
    AdapterDescriptorFake,
    CredentialDirectoryFake,
    MemoryState,
    MemoryUoWFactory,
    OwnerDirectoryFake,
    UuidSequence,
)
from .helpers import configuration_input, metadata, source


def seeded_state() -> tuple[MemoryState, object]:
    aggregate = source()
    state = MemoryState(
        sources={(aggregate.organization_id.value, aggregate.source_id.value): aggregate}
    )
    return state, aggregate


def test_creates_next_immutable_configuration_version() -> None:
    state, aggregate = seeded_state()
    service = CreateConfigVersion(
        MemoryUoWFactory(state),
        CredentialDirectoryFake(),
        UuidSequence(),
        AdapterDescriptorFake(),
    )

    result = service.execute(
        CreateConfigVersionInput(aggregate.source_id.value, configuration_input(), "Rotate access"),
        metadata(if_match=aggregate.etag),
    )

    assert result.status_code == 201
    assert tuple(aggregate.versions) == (1, 2)
    assert aggregate.versions[1].change_summary == "Initial registration"
    assert aggregate.versions[2].change_summary == "Rotate access"
    assert aggregate.versions[2].configuration.adapter_pin is not None
    assert aggregate.versions[2].configuration.adapter_pin.version == "1.0.0"


def test_update_requires_current_etag() -> None:
    state, aggregate = seeded_state()
    service = UpdateSource(MemoryUoWFactory(state), OwnerDirectoryFake(), UuidSequence())

    with pytest.raises(SourceRegistryError) as caught:
        service.execute(
            UpdateSourceInput(aggregate.source_id.value, DisplayName.parse("CRM Updated")),
            metadata(if_match='"stale"'),
        )

    assert caught.value.code == "L1-VERSION-CONFLICT"
    assert caught.value.current_etag == aggregate.etag


def test_updates_metadata_without_mutating_configuration_history() -> None:
    state, aggregate = seeded_state()
    original_config = aggregate.versions[1]
    service = UpdateSource(MemoryUoWFactory(state), OwnerDirectoryFake(), UuidSequence())

    result = service.execute(
        UpdateSourceInput(aggregate.source_id.value, DisplayName.parse("CRM Updated")),
        metadata(if_match=aggregate.etag),
    )

    assert result.body["display_name"] == "CRM Updated"
    assert aggregate.versions[1] is original_config
    assert aggregate.row_version == 2
