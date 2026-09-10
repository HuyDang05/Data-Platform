"""Behavioral tests for the bounded, session-locked migration runner."""

from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from alembic.config import Config
from sqlalchemy import Connection, Engine

from data_platform.foundation.application.use_cases.check_migration import (
    MigrationCompatibilityError,
)
from data_platform.foundation.infrastructure.db import migrations
from data_platform.foundation.infrastructure.db.migrations import (
    MIGRATION_ADVISORY_LOCK_KEY,
    MigrationExecutionFailed,
    MigrationLockTimeout,
    MigrationRunner,
    SqlMigrationHeadReader,
)


def _engine_and_connection() -> tuple[MagicMock, MagicMock]:
    engine = MagicMock(spec=Engine)
    connection = MagicMock(spec=Connection)
    engine.connect.return_value.__enter__.return_value = connection
    return engine, connection


@pytest.mark.unit
def test_head_reader_distinguishes_blank_and_populated_version_table() -> None:
    engine, connection = _engine_and_connection()
    missing = MagicMock()
    missing.scalar.return_value = None
    connection.execute.return_value = missing

    assert SqlMigrationHeadReader(engine).read_current_heads() == frozenset()

    present = MagicMock()
    present.scalar.return_value = "alembic_version_foundation"
    rows = MagicMock()
    rows.scalars.return_value = ["f000_0001"]
    connection.execute.side_effect = [present, rows]

    assert SqlMigrationHeadReader(engine).read_current_heads() == frozenset({"f000_0001"})


@pytest.mark.unit
def test_runner_applies_once_and_returns_only_sanitized_revision_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine, connection = _engine_and_connection()
    runner = MigrationRunner(engine)
    monkeypatch.setattr(runner, "_acquire_lock", MagicMock(return_value=True))
    release = MagicMock()
    monkeypatch.setattr(runner, "_release_lock", release)
    monkeypatch.setattr(
        migrations,
        "_read_heads",
        MagicMock(side_effect=[frozenset(), frozenset({"f000_0001"})]),
    )
    upgrade = MagicMock()
    monkeypatch.setattr(
        "data_platform.foundation.infrastructure.db.migrations.command.upgrade", upgrade
    )

    result = runner.upgrade()

    assert result.as_dict() == {
        "status": "succeeded",
        "applied": True,
        "previous_heads": [],
        "current_heads": ["f000_0001"],
        "expected_heads": ["f000_0001"],
        "lock_wait_ms": pytest.approx(0, abs=20),
        "elapsed_ms": pytest.approx(0, abs=100),
    }
    upgrade.assert_called_once()
    connection.commit.assert_called()
    release.assert_called_once_with(connection)


@pytest.mark.unit
def test_runner_wraps_upgrade_failure_and_releases_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine, connection = _engine_and_connection()
    runner = MigrationRunner(engine)
    monkeypatch.setattr(runner, "_acquire_lock", MagicMock(return_value=True))
    release = MagicMock()
    monkeypatch.setattr(runner, "_release_lock", release)
    monkeypatch.setattr(migrations, "_read_heads", MagicMock(return_value=frozenset()))
    monkeypatch.setattr(
        "data_platform.foundation.infrastructure.db.migrations.command.upgrade",
        MagicMock(side_effect=RuntimeError("dsn")),
    )

    with pytest.raises(MigrationExecutionFailed) as caught:
        runner.upgrade()

    assert caught.value.code == "MIGRATION_UPGRADE_FAILED"
    assert caught.value.details == {
        "current_revision": None,
        "expected_revision": "f000_0001",
    }
    assert "dsn" not in caught.value.message
    release.assert_called_once_with(connection)


@pytest.mark.unit
def test_runner_rejects_unknown_or_unexpected_heads_without_mutating_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine, connection = _engine_and_connection()
    runner = MigrationRunner(engine)
    monkeypatch.setattr(runner, "_acquire_lock", MagicMock(return_value=True))
    release = MagicMock()
    monkeypatch.setattr(runner, "_release_lock", release)
    monkeypatch.setattr(
        migrations,
        "_read_heads",
        MagicMock(return_value=frozenset({"future_9999"})),
    )
    upgrade = MagicMock()
    monkeypatch.setattr(
        "data_platform.foundation.infrastructure.db.migrations.command.upgrade", upgrade
    )

    with pytest.raises(MigrationCompatibilityError) as caught:
        runner.upgrade()

    assert caught.value.code == "MIGRATION_INCOMPATIBLE"
    assert caught.value.details["current_revision"] == "future_9999"
    upgrade.assert_not_called()
    release.assert_called_once_with(connection)

    monkeypatch.setattr(
        migrations,
        "_read_heads",
        MagicMock(side_effect=[frozenset(), frozenset({"unexpected"})]),
    )
    monkeypatch.setattr(runner, "_validate_known_heads", MagicMock())
    with pytest.raises(MigrationExecutionFailed, match="supported revision"):
        runner.upgrade()


@pytest.mark.unit
def test_lock_polling_is_bounded_and_release_tolerates_failed_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine, connection = _engine_and_connection()
    runner = MigrationRunner(engine, lock_timeout_seconds=0.01)
    response = MagicMock()
    response.scalar_one.side_effect = [False, True]
    connection.execute.return_value = response
    monkeypatch.setattr(
        "data_platform.foundation.infrastructure.db.migrations.time.sleep", MagicMock()
    )

    assert runner._acquire_lock(connection, time.monotonic()) is True
    assert connection.execute.call_args_list[-1].args[1] == {
        "lock_key": MIGRATION_ADVISORY_LOCK_KEY
    }

    response.scalar_one.return_value = False
    response.scalar_one.side_effect = None
    monkeypatch.setattr(
        "data_platform.foundation.infrastructure.db.migrations.time.monotonic",
        MagicMock(side_effect=[0.0, 0.0, 0.02]),
    )
    with pytest.raises(MigrationLockTimeout) as caught:
        runner._acquire_lock(connection, 0.0)
    assert caught.value.retryable is True

    connection.execute.side_effect = RuntimeError("aborted transaction")
    runner._release_lock(connection)
    assert connection.rollback.call_count >= 1


@pytest.mark.unit
def test_migration_budget_and_script_head_invariants() -> None:
    engine, connection = _engine_and_connection()
    with pytest.raises(ValueError, match="within 10"):
        MigrationRunner(engine, lock_timeout_seconds=11)
    with pytest.raises(ValueError, match="at most 60"):
        MigrationRunner(engine, lock_timeout_seconds=10, overall_timeout_seconds=61)

    runner = MigrationRunner(engine)
    config = runner._alembic_config(connection)
    assert config.attributes["connection"] is connection
    assert runner._expected_head(config) == "f000_0001"

    invalid = Config(str(Path("alembic.ini")))
    scripts = MagicMock()
    scripts.get_heads.return_value = ["one", "two"]
    with pytest.MonkeyPatch.context() as patcher:
        patcher.setattr(
            "data_platform.foundation.infrastructure.db.migrations.ScriptDirectory.from_config",
            MagicMock(return_value=scripts),
        )
        with pytest.raises(MigrationExecutionFailed) as caught:
            runner._expected_head(invalid)
    assert caught.value.code == "MIGRATION_SCRIPT_HEADS_INVALID"
