"""L2-M02 NoSQL Ingestion public and composition surface."""

from .composition import (
    NoSqlIngestionComposition,
    NoSqlIngestionGate,
    build_nosql_ingestion_composition,
)

__all__ = [
    "NoSqlIngestionComposition", "NoSqlIngestionGate", "build_nosql_ingestion_composition",
]
