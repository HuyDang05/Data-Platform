"""Provider-neutral application values and contract mappings."""

from __future__ import annotations

from data_platform.layer1.connector_adapters.contracts.v1 import AdapterPinV1
from data_platform.layer1.connector_adapters.domain.descriptors import AdapterPin


def pin_from_contract(value: AdapterPinV1) -> AdapterPin:
    return AdapterPin(value.key, value.version, value.checksum)


def pin_to_contract(value: AdapterPin) -> AdapterPinV1:
    return AdapterPinV1(key=value.key, version=value.version, checksum=value.checksum)
