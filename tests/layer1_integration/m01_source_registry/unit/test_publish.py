"""Application tests for fail-closed publication gates."""

import pytest

from data_platform.layer1_integration.m01_source_registry.application.commands.publish_config_version import (
    PublishConfigVersion,
    PublishConfigVersionInput,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorStatus,
    PublishFact,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    ConfigLifecycle,
    SourceLifecycle,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError

from .fakes import (
    AdapterDescriptorFake,
    MemoryState,
    MemoryUoWFactory,
    PublishFactReaderFake,
    UuidSequence,
)
from .helpers import NOW, metadata, source, uuid7


def test_publish_requires_matching_external_facts() -> None:
    aggregate = source()
    state = MemoryState(sources={("acme-data", aggregate.source_id.value): aggregate})
    service = PublishConfigVersion(
        MemoryUoWFactory(state), AdapterDescriptorFake(), PublishFactReaderFake(), UuidSequence()
    )

    with pytest.raises(SourceRegistryError) as caught:
        service.execute(
            PublishConfigVersionInput(aggregate.source_id.value, 1),
            metadata(if_match=aggregate.etag),
        )

    assert caught.value.code == "L1-PUBLISH-PRECONDITION-FAILED"
    assert "PUBLISH_FACT_REQUIRED" in caught.value.failed_gates


def test_publish_activates_source_and_persists_fact_provenance() -> None:
    aggregate = source()
    target = aggregate.versions[1]
    fact = PublishFact(
        aggregate.source_id.value,
        target.config_version_id,
        uuid7(20),
        uuid7(21),
        True,
        True,
        NOW,
    )
    state = MemoryState(sources={("acme-data", aggregate.source_id.value): aggregate})
    service = PublishConfigVersion(
        MemoryUoWFactory(state),
        AdapterDescriptorFake(),
        PublishFactReaderFake(fact),
        UuidSequence(),
    )

    result = service.execute(
        PublishConfigVersionInput(aggregate.source_id.value, 1),
        metadata(if_match=aggregate.etag),
    )

    assert result.status_code == 200
    assert aggregate.lifecycle is SourceLifecycle.ACTIVE
    assert aggregate.versions[1].status is ConfigLifecycle.PUBLISHED
    assert aggregate.versions[1].validation_fact_id == fact.validation_fact_id
    assert aggregate.versions[1].discovery_fact_id == fact.discovery_fact_id


def test_publish_rejects_disabled_exact_pin_without_upgrade() -> None:
    aggregate = source()
    target = aggregate.versions[1]
    fact = PublishFact(
        aggregate.source_id.value,
        target.config_version_id,
        uuid7(20),
        uuid7(21),
        True,
        True,
        NOW,
    )
    state = MemoryState(sources={("acme-data", aggregate.source_id.value): aggregate})
    service = PublishConfigVersion(
        MemoryUoWFactory(state),
        AdapterDescriptorFake(AdapterDescriptorStatus.DISABLED),
        PublishFactReaderFake(fact),
        UuidSequence(),
    )
    with pytest.raises(SourceRegistryError) as caught:
        service.execute(
            PublishConfigVersionInput(aggregate.source_id.value, 1),
            metadata(if_match=aggregate.etag),
        )
    assert "ADAPTER_DISABLED" in caught.value.failed_gates
