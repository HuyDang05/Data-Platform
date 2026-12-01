"""L2-M02 Database, API & MCP Ingestion public and composition surface."""

from .composition import (
    DatabaseApiMcpIngestionComposition,
    DatabaseApiMcpIngestionGate,
    build_database_api_mcp_ingestion_composition,
)

__all__ = [
    "DatabaseApiMcpIngestionComposition",
    "DatabaseApiMcpIngestionGate",
    "build_database_api_mcp_ingestion_composition",
]
