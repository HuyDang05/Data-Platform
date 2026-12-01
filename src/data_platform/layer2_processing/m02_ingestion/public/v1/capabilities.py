"""Public capability matrix for the canonical L2-M02 boundary."""

from __future__ import annotations

from enum import StrEnum

from data_platform.layer2_processing.contracts.v1.common import StrictContract

ROUTE_NOT_IMPLEMENTED = "L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED"


class IngestionRoute(StrEnum):
    MONGODB = "MONGODB"
    POSTGRESQL = "POSTGRESQL"
    REST_OPENAPI = "REST_OPENAPI"
    MCP_READ_ONLY = "MCP_READ_ONLY"


class CapabilityStatus(StrEnum):
    IMPLEMENTED = "IMPLEMENTED"
    PLANNED_NOT_IMPLEMENTED = "PLANNED_NOT_IMPLEMENTED"
    UNSUPPORTED = "UNSUPPORTED"


class IngestionCapabilityV1(StrictContract):
    capability_version: str = "1.0"
    route: IngestionRoute
    source_family: str
    provider: str
    data_kind: str
    status: CapabilityStatus
    supported_operations: tuple[str, ...] = ("INGEST_RECORDS",)
    required_layer1_capability: str = "READ_PUBLISHED_ASSET"
    public_reader_contract: str
    output_payload_kind: str
    reason_code: str | None = None


CAPABILITIES: tuple[IngestionCapabilityV1, ...] = (
    IngestionCapabilityV1(
        route=IngestionRoute.MONGODB,
        source_family="DOCUMENT_DATABASE",
        provider="MONGODB_ATLAS",
        data_kind="MONGODB_DOCUMENTS",
        status=CapabilityStatus.IMPLEMENTED,
        public_reader_contract="PublishedStructuredAssetReaderV1",
        output_payload_kind="BSON_DOCUMENT",
    ),
    IngestionCapabilityV1(
        route=IngestionRoute.POSTGRESQL,
        source_family="RELATIONAL_DATABASE",
        provider="POSTGRESQL",
        data_kind="POSTGRESQL_ROWS",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        public_reader_contract="RecordReaderAdapterV1",
        output_payload_kind="SQL_ROW",
        reason_code=ROUTE_NOT_IMPLEMENTED,
    ),
    IngestionCapabilityV1(
        route=IngestionRoute.REST_OPENAPI,
        source_family="REST_API",
        provider="REST_OPENAPI",
        data_kind="REST_API_ITEMS",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        public_reader_contract="ApiOperationReaderV1",
        output_payload_kind="REST_ITEM",
        reason_code=ROUTE_NOT_IMPLEMENTED,
    ),
    IngestionCapabilityV1(
        route=IngestionRoute.MCP_READ_ONLY,
        source_family="MCP",
        provider="MCP",
        data_kind="MCP_READ_RESULTS",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        public_reader_contract="McpReadAdapterV1",
        output_payload_kind="MCP_RESULT",
        reason_code=ROUTE_NOT_IMPLEMENTED,
    ),
)

_BY_DATA_KIND = {item.data_kind: item for item in CAPABILITIES}


def capability_for_data_kind(data_kind: str) -> IngestionCapabilityV1 | None:
    return _BY_DATA_KIND.get(data_kind)


__all__ = [
    "CAPABILITIES",
    "ROUTE_NOT_IMPLEMENTED",
    "CapabilityStatus",
    "IngestionCapabilityV1",
    "IngestionRoute",
    "capability_for_data_kind",
]
