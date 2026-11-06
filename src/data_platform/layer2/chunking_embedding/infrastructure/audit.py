"""Sanitized bounded-label audit and metric adapter."""

from __future__ import annotations

from collections.abc import Mapping

_ALLOWED = frozenset(
    {
        "organization_id",
        "module",
        "operation",
        "state",
        "reason_code",
        "profile_root",
        "artifact_ref",
        "checksum",
        "count",
        "retryable",
    }
)


class SafeAuditAdapter:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, str | int | bool | None]]] = []
        self.metrics: dict[tuple[str, tuple[tuple[str, str], ...]], int] = {}

    def record(self, event: str, fields: Mapping[str, str | int | bool | None]) -> None:
        if not set(fields) <= _ALLOWED:
            raise ValueError("unsafe audit field")
        self.events.append((event, dict(fields)))

    def increment(self, metric: str, labels: Mapping[str, str], value: int = 1) -> None:
        if len(labels) > 6 or not set(labels) <= _ALLOWED:
            raise ValueError("unbounded metric labels")
        key = (metric, tuple(sorted(labels.items())))
        self.metrics[key] = self.metrics.get(key, 0) + value


__all__ = ["SafeAuditAdapter"]
