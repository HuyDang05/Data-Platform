"""Discovery metadata and reader state remain separate."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1_integration.m02_connector_adapters.application.open_reader import (
    close_reader,
    open_reader,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterCapability,
    AdapterPin,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.reader import (
    ReaderReference,
    ReferenceStatus,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.technical_metadata import (
    TechnicalItem,
    TechnicalItemKind,
    canonical_order,
)


def test_metadata_is_ordered_and_rejects_payload() -> None:
    items = [
        TechnicalItem(TechnicalItemKind.COLUMN, "z"),
        TechnicalItem(TechnicalItemKind.RELATION, "a"),
    ]
    assert [item.qualified_name for item in canonical_order(items)] == ["a", "z"]
    with pytest.raises(ValueError, match="payload"):
        TechnicalItem(TechnicalItemKind.RELATION, "a", attributes={"payload": []})


def test_reader_open_close_validates_binding_without_payload() -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    pin = AdapterPin("postgresql", "1.0.0", "a" * 64)
    reference = ReaderReference(
        UUID(int=1),
        UUID(int=2),
        UUID(int=3),
        pin,
        AdapterCapability.READ_RECORDS,
        "b" * 64,
        ReferenceStatus.ACTIVE,
        now + timedelta(minutes=1),
    )
    handle = open_reader(
        reference,
        handle_id=UUID(int=4),
        pin=pin,
        capability=AdapterCapability.READ_RECORDS,
        scope_fingerprint="b" * 64,
        now=now,
    )
    assert close_reader(handle).state.value == "CLOSED"
