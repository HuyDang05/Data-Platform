"""Append-only, value-bounded audit use-case tests."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from data_platform.foundation.application.use_cases.audit import AuditCommand, RecordAudit
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 11, tzinfo=UTC)
AUDIT_ID = UUID("11111111-1111-4111-8111-111111111111")
CORRELATION_ID = UUID("22222222-2222-4222-8222-222222222222")


def _recorder(appender: MagicMock) -> RecordAudit:
    return RecordAudit(
        appender,
        FixedClock(NOW),
        ApplicationBuild(
            application_name="data-platform",
            application_version="0.1.0",
            source_revision="a" * 40,
            built_at=NOW,
            supported_migration_heads=frozenset({"f000_0001"}),
        ),
        id_factory=lambda: AUDIT_ID,
    )


@pytest.mark.unit
def test_audit_command_appends_only_bounded_identity_context_and_result() -> None:
    appender = MagicMock()
    _recorder(appender).execute(
        AuditCommand(
            actor_id="local-developer",
            action="smoke.submit",
            target_type="smoke_run",
            target_id=AUDIT_ID,
            environment_id="f000-development",
            tenant_id="tenant-development",
            correlation_id=CORRELATION_ID,
            result="allowed",
        )
    )

    event = appender.append.call_args.args[0]
    assert event["id"] == AUDIT_ID
    assert event["occurred_at"] == NOW
    assert event["build_version"] == "0.1.0"
    assert set(event) == {
        "id",
        "schema_version",
        "actor_id",
        "action",
        "target_type",
        "target_id",
        "environment_id",
        "tenant_id",
        "correlation_id",
        "result",
        "error_code",
        "occurred_at",
        "build_version",
    }
    assert not any(word in event for word in ("payload", "password", "secret", "token"))


@pytest.mark.unit
def test_audit_rejects_unbounded_or_secret_bearing_identity_values() -> None:
    recorder = _recorder(MagicMock())
    with pytest.raises(ValueError, match="actor_id"):
        recorder.execute(
            AuditCommand(
                actor_id="Bearer unsafe value",
                action="smoke.submit",
                target_type="smoke_run",
                environment_id="f000-development",
                tenant_id=None,
                correlation_id=CORRELATION_ID,
                result="denied",
            )
        )
