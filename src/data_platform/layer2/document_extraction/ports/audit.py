"""Redacted audit port accepting only safe observations."""

from typing import Protocol

from data_platform.layer2.document_extraction.domain import ExtractionObservation


class AuditSink(Protocol):
    def append(self, observation: ExtractionObservation) -> None: ...


__all__ = ["AuditSink"]
