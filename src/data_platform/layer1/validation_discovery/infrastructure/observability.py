"""Sanitize-before-sink M03 logging and low-cardinality metrics."""

from __future__ import annotations

from typing import Any

FORBIDDEN = ("password", "secret", "token", "authorization", "cookie", "dsn")
ALLOWED_LABELS = frozenset({"operation", "outcome", "source_type", "error_code"})


def sanitize(values: dict[str, Any]) -> dict[str, Any]:
    return {
        key: ("[REDACTED]" if any(word in key.lower() for word in FORBIDDEN) else value)
        for key, value in values.items()
    }


def metric_labels(values: dict[str, str]) -> dict[str, str]:
    return {key: values[key] for key in sorted(values) if key in ALLOWED_LABELS}
