"""Redacted audit sink port."""

from typing import Protocol

from data_platform.layer2.processing_workflow.domain.decisions import OrchestrationDecision


class AuditSink(Protocol):
    def append(self, decision: OrchestrationDecision) -> None: ...


__all__ = ["AuditSink"]
