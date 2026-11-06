"""Sanitized in-memory audit and bounded-label metric adapter."""

from data_platform.layer2.semantic_enrichment.ports.audit import AuditRecord

_ALLOWED_LABELS = {"mode", "result_code", "provider_code", "operation"}


class InMemoryAuditAdapter:
    def __init__(self) -> None:
        self.records: list[AuditRecord] = []
        self.metrics: list[tuple[str, int, tuple[tuple[str, str], ...]]] = []

    def record(self, event: AuditRecord) -> None:
        if any(key not in _ALLOWED_LABELS for key, _ in event.labels):
            raise ValueError("audit labels are not allowlisted")
        self.records.append(event)

    def observe(self, metric: str, value: int, labels: tuple[tuple[str, str], ...]) -> None:
        if value < 0 or any(key not in _ALLOWED_LABELS for key, _ in labels):
            raise ValueError("metric value or labels are invalid")
        self.metrics.append((metric, value, labels))


__all__ = ["InMemoryAuditAdapter"]
