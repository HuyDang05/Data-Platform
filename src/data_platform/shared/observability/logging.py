"""Structured JSON logging with bounded context and centralized redaction."""

from __future__ import annotations

import contextvars
import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from time import perf_counter

from data_platform.shared.observability.redaction import redact

_LOG_CONTEXT: contextvars.ContextVar[dict[str, object] | None] = contextvars.ContextVar(
    "data_platform_log_context", default=None
)
_CONTEXT_KEYS = frozenset(
    {"tenant_id", "source_id", "asset_id", "run_id", "agent_id", "correlation_id"}
)
_STANDARD_RECORD_KEYS = frozenset(logging.makeLogRecord({}).__dict__)


@contextmanager
def bind_log_context(**values: object) -> Iterator[None]:
    """Bind only approved trace identifiers for the current execution context."""
    current = _LOG_CONTEXT.get() or {}
    accepted = {key: value for key, value in values.items() if key in _CONTEXT_KEYS}
    token = _LOG_CONTEXT.set({**current, **accepted})
    try:
        yield
    finally:
        _LOG_CONTEXT.reset(token)


class JsonFormatter(logging.Formatter):
    """Serialize allowlisted context and sanitized structured extras as one JSON event."""

    def format(self, record: logging.LogRecord) -> str:
        event: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
            **(_LOG_CONTEXT.get() or {}),
        }
        for key, value in record.__dict__.items():
            if key not in _STANDARD_RECORD_KEYS and key not in {"message", "asctime"}:
                event[key] = value
        if record.exc_info:
            event["exception"] = record.exc_info[1] or Exception("unknown")
        return json.dumps(redact(event), separators=(",", ":"), ensure_ascii=False)


def configure_logging(*, level: int = logging.INFO) -> None:
    """Install the project JSON formatter on the root logger."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)


@contextmanager
def log_operation(logger: logging.Logger, operation: str) -> Iterator[None]:
    """Log a bounded operation duration and a normalized completion state."""
    started = perf_counter()
    try:
        yield
    except Exception:
        logger.exception(
            "operation failed",
            extra={
                "operation": operation,
                "state": "failed",
                "duration_ms": (perf_counter() - started) * 1000,
            },
        )
        raise
    else:
        logger.info(
            "operation completed",
            extra={
                "operation": operation,
                "state": "succeeded",
                "duration_ms": (perf_counter() - started) * 1000,
            },
        )
