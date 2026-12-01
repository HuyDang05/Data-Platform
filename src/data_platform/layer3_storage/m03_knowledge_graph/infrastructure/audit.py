"""Structured audit adapter with a strict safe-field allowlist."""

from collections.abc import Callable, Mapping

SAFE_FIELDS = frozenset(
    {
        "organization_id",
        "route_id",
        "scope_key",
        "page_key",
        "status",
        "error_code",
        "retryable",
        "attempt",
        "duration_ms",
        "count",
        "query_family",
        "depth",
        "capability_state",
        "migration_version",
    }
)


class RedactedAuditSink:
    def __init__(
        self, emit_record: Callable[[str, dict[str, str | int | bool | None]], None]
    ) -> None:
        self._emit_record = emit_record

    def emit(self, event: str, fields: Mapping[str, str | int | bool | None]) -> None:
        safe = {key: value for key, value in fields.items() if key in SAFE_FIELDS}
        self._emit_record(event, safe)


__all__ = ["SAFE_FIELDS", "RedactedAuditSink"]
