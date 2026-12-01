"""Validate reader open/close business state without retrieving payload."""

from datetime import datetime
from uuid import UUID

from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterCapability,
    AdapterPin,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.reader import (
    ReaderHandle,
    ReaderReference,
)


def open_reader(
    reference: ReaderReference,
    *,
    handle_id: UUID,
    pin: AdapterPin,
    capability: AdapterCapability,
    scope_fingerprint: str,
    now: datetime,
) -> ReaderHandle:
    reference.validate_open(
        pin=pin, capability=capability, scope_fingerprint=scope_fingerprint, now=now
    )
    return ReaderHandle(handle_id, reference)


def close_reader(handle: ReaderHandle) -> ReaderHandle:
    return handle.close()
