"""Redacted decision/evidence sink."""

from typing import Protocol

from data_platform.layer2.database_api_mcp_ingestion.domain.observations import IngestionDecision


class AuditSink(Protocol):
    def append(self, decision: IngestionDecision) -> None: ...


__all__ = ["AuditSink"]
