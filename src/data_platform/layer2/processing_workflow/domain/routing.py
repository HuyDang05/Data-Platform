"""Explicit provider-neutral Layer 2 asset routing used by M01 preflight."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class AssetRoute:
    target_module: Literal["L2-M02", "L2-M03"]
    operation: Literal["INGEST_RECORDS", "EXTRACT_DOCUMENT"]
    support_status: Literal["IMPLEMENTED", "PLANNED_NOT_IMPLEMENTED"]
    reason_code: str | None = None


_ROUTES = {
    "MONGODB_DOCUMENTS": AssetRoute("L2-M02", "INGEST_RECORDS", "IMPLEMENTED"),
    "POSTGRESQL_ROWS": AssetRoute(
        "L2-M02",
        "INGEST_RECORDS",
        "PLANNED_NOT_IMPLEMENTED",
        "L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED",
    ),
    "REST_API_ITEMS": AssetRoute(
        "L2-M02",
        "INGEST_RECORDS",
        "PLANNED_NOT_IMPLEMENTED",
        "L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED",
    ),
    "MCP_READ_RESULTS": AssetRoute(
        "L2-M02",
        "INGEST_RECORDS",
        "PLANNED_NOT_IMPLEMENTED",
        "L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED",
    ),
    "FILE_BYTES": AssetRoute("L2-M03", "EXTRACT_DOCUMENT", "IMPLEMENTED"),
}


def resolve_asset_route(data_kind: str) -> AssetRoute:
    try:
        return _ROUTES[data_kind]
    except KeyError as exc:
        raise ValueError("L2-WORKFLOW-NOT-SUPPORTED") from exc


__all__ = ["AssetRoute", "resolve_asset_route"]
