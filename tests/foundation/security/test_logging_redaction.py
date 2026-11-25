"""Security tests for centralized redaction and structured logging."""

from __future__ import annotations

import json
import logging
from io import StringIO
from typing import cast

import pytest

from data_platform.shared.observability.logging import JsonFormatter, bind_log_context
from data_platform.shared.observability.redaction import REDACTED, redact


@pytest.mark.security
def test_redact_removes_dsn_password_bearer_and_sensitive_headers() -> None:
    canary = "secret-canary-9d48"
    value = {
        "database_url": f"postgresql://platform:{canary}@operational-db:5432/platform",
        "authorization": f"Bearer {canary}",
        "headers": {"X-Api-Key": canary, "Accept": "application/json"},
    }

    redacted = cast(dict[str, object], redact(value))
    headers = cast(dict[str, object], redacted["headers"])
    rendered = json.dumps(redacted)

    assert canary not in rendered
    assert redacted["authorization"] == REDACTED
    assert headers["X-Api-Key"] == REDACTED
    assert headers["Accept"] == "application/json"
    assert "platform:***@operational-db" in cast(str, redacted["database_url"])


@pytest.mark.security
def test_raw_exception_is_reduced_to_type_and_safe_message() -> None:
    canary = "database-password-canary"

    redacted = redact(RuntimeError(f"connection failed password={canary}"))

    assert redacted == {"error_type": "RuntimeError", "message": "Internal error"}


@pytest.mark.security
def test_json_formatter_emits_allowlisted_bound_context_and_redacts_extra() -> None:
    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("tests.structured")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.INFO)

    with bind_log_context(correlation_id="corr-1", tenant_id="tenant-1", forbidden="drop-me"):
        logger.info(
            "dependency checked",
            extra={
                "operation": "health.check",
                "duration_ms": 12.5,
                "authorization": "Bearer secret-canary",
            },
        )

    event = json.loads(stream.getvalue())
    rendered = json.dumps(event)
    assert event["message"] == "dependency checked"
    assert event["correlation_id"] == "corr-1"
    assert event["tenant_id"] == "tenant-1"
    assert "forbidden" not in event
    assert "secret-canary" not in rendered
    assert event["authorization"] == REDACTED
