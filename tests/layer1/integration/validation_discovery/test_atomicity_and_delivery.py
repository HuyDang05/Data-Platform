from uuid import UUID

import pytest

from data_platform.layer1.validation_discovery.domain.delivery import (
    DeliveryIdentity,
    outbox_dedupe_key,
)


@pytest.mark.integration
def test_outbox_effect_identity_is_stable() -> None:
    event = DeliveryIdentity(UUID(int=1), UUID(int=2), 3, "published", "a" * 64)
    assert outbox_dedupe_key(event) == (UUID(int=2), 3, "published")
