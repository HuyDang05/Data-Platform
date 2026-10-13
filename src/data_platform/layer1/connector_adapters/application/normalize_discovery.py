"""Normalize deterministic metadata pages into the M03-owned candidate contract."""

from uuid import UUID

from data_platform.layer1.connector_adapters.contracts.v1 import (
    TechnicalAttributesV1,
    TechnicalDiscoveryV1,
    TechnicalItemKind,
    TechnicalItemV1,
)
from data_platform.layer1.connector_adapters.domain.cursors import ProviderCursor
from data_platform.layer1.connector_adapters.domain.descriptors import AdapterPin
from data_platform.layer1.connector_adapters.domain.technical_metadata import (
    TechnicalItem,
    canonical_order,
)

from .models import pin_to_contract


def normalize_discovery(
    *,
    pin: AdapterPin,
    source_id: UUID,
    config_version_id: UUID,
    run_id: UUID,
    items: tuple[TechnicalItem, ...],
    next_cursor: ProviderCursor | None = None,
) -> TechnicalDiscoveryV1:
    contract_items = tuple(
        TechnicalItemV1(
            kind=TechnicalItemKind(item.kind.value),
            qualified_name=item.qualified_name,
            parent_qualified_name=item.parent_qualified_name,
            attributes=TechnicalAttributesV1.model_validate(item.attributes),
        )
        for item in canonical_order(list(items))
    )
    cursor = None
    if next_cursor is not None:
        from data_platform.layer1.connector_adapters.contracts.v1 import ProviderCursorV1

        cursor = ProviderCursorV1(
            adapter_pin=pin_to_contract(next_cursor.adapter_pin),
            source_id=next_cursor.source_id,
            config_version_id=next_cursor.config_version_id,
            run_id=next_cursor.run_id,
            cursor_kind=next_cursor.cursor_kind,
            opaque_value=next_cursor.opaque_value,
            checksum=next_cursor.checksum,
            expires_at=next_cursor.expires_at,
        )
    return TechnicalDiscoveryV1(
        adapter_pin=pin_to_contract(pin),
        source_id=source_id,
        config_version_id=config_version_id,
        run_id=run_id,
        items=contract_items,
        ordering="CANONICAL_QUALIFIED_NAME",
        next_cursor=cursor,
    )
