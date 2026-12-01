from datetime import timedelta

import pytest

from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    ConfigLifecycle,
    SourceLifecycle,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.source import SourceConfigVersion

from .helpers import NOW, postgres_configuration, source, uuid7


def test_publish_requires_business_owner() -> None:
    aggregate = source(business_owner=False)
    aggregate.versions[1] = aggregate.versions[1].validate(
        validation_fact_id=uuid7(10), discovery_fact_id=uuid7(11), occurred_at=NOW
    )
    with pytest.raises(SourceRegistryError) as captured:
        aggregate.publish(1, NOW)
    assert captured.value.failed_gates == ("BUSINESS_OWNER_REQUIRED",)


def test_new_draft_preserves_current_publication() -> None:
    aggregate = source()
    aggregate.versions[1] = aggregate.versions[1].validate(
        validation_fact_id=uuid7(10), discovery_fact_id=uuid7(11), occurred_at=NOW
    )
    aggregate.publish(1, NOW)
    published_id = aggregate.published_config_version_id
    second = SourceConfigVersion(
        uuid7(4),
        aggregate.source_id,
        aggregate.organization_id,
        2,
        ConfigLifecycle.DRAFT,
        postgres_configuration(),
        "b" * 64,
        "Narrow scope",
        "engineer",
        NOW + timedelta(minutes=1),
    )
    aggregate.add_config(second, NOW + timedelta(minutes=1))
    assert aggregate.published_config_version_id == published_id
    assert aggregate.versions[1].status is ConfigLifecycle.PUBLISHED
    assert aggregate.versions[2].status is ConfigLifecycle.DRAFT


def test_disable_reactivate_and_terminal_archive() -> None:
    aggregate = source()
    aggregate.versions[1] = aggregate.versions[1].validate(
        validation_fact_id=uuid7(10), discovery_fact_id=uuid7(11), occurred_at=NOW
    )
    aggregate.publish(1, NOW)
    aggregate.disable("Business access revoked", NOW)
    assert aggregate.lifecycle is SourceLifecycle.DISABLED
    aggregate.reactivate(NOW)
    assert aggregate.lifecycle is SourceLifecycle.ACTIVE
    aggregate.disable("Business access revoked", NOW)
    aggregate.archive(NOW)
    with pytest.raises(SourceRegistryError, match="archived"):
        aggregate.update_metadata(
            display_name=None,
            technical_owner_id=None,
            business_owner_id=None,
            change_business_owner=False,
            occurred_at=NOW,
        )
