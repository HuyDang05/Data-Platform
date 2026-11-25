"""Process-role tests for migration compatibility and safe diagnostics."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from data_platform import bootstrap
from data_platform.foundation.application.use_cases.check_migration import (
    MigrationCompatibility,
    MigrationCompatibilityError,
)
from data_platform.foundation.infrastructure.db.migrations import (
    MigrationExecutionFailed,
    MigrationRunResult,
)


def _runtime(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    runtime = MagicMock()
    runtime.settings.bind_host = "127.0.0.1"
    runtime.settings.api_port = 8000
    monkeypatch.setattr(bootstrap, "build_runtime", MagicMock(return_value=runtime))
    monkeypatch.setattr(bootstrap, "build_migration_runtime", MagicMock(return_value=runtime))
    return runtime


@pytest.mark.unit
@pytest.mark.parametrize("role", ["api", "worker"])
def test_api_and_worker_refuse_incompatible_database_before_starting(
    role: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    runtime = _runtime(monkeypatch)
    runtime.migration.require_compatible.side_effect = MigrationCompatibilityError(
        code="MIGRATION_INCOMPATIBLE",
        message="Foundation database revision is incompatible",
        details={"current_revision": "future_9999", "expected_revision": "f000_0001"},
    )
    serve = MagicMock()
    monkeypatch.setattr("data_platform.bootstrap.uvicorn.run", serve)

    assert bootstrap.main([role]) == 2

    payload = json.loads(capsys.readouterr().out)
    assert payload["code"] == "MIGRATION_INCOMPATIBLE"
    assert payload["details"] == {
        "current_revision": "future_9999",
        "expected_revision": "f000_0001",
    }
    serve.assert_not_called()
    runtime.celery.worker_main.assert_not_called()
    runtime.database.close.assert_called_once()


@pytest.mark.unit
def test_compatible_api_and_worker_reach_their_process_shells(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = _runtime(monkeypatch)
    app = MagicMock()
    monkeypatch.setattr(bootstrap, "create_api_process", MagicMock(return_value=app))
    serve = MagicMock()
    monkeypatch.setattr("data_platform.bootstrap.uvicorn.run", serve)

    assert bootstrap.main(["api"]) == 0
    serve.assert_called_once_with(app, host="127.0.0.1", port=8000, log_config=None)

    assert bootstrap.main(["worker"]) == 0
    runtime.celery.worker_main.assert_called_once_with(
        bootstrap._worker_arguments(platform="win32")
    )


@pytest.mark.unit
def test_windows_worker_uses_solo_pool_while_linux_keeps_default_pool() -> None:
    assert bootstrap._worker_arguments(platform="win32") == [
        "worker",
        "--loglevel=INFO",
        "--queues="
        "foundation.smoke.v1,layer1.m03.runs.v1,layer2.processing-workflow.v1,"
        "layer2.m02.nosql-ingestion.v1,layer2.m03.document-extraction.v1,"
        "layer2.m04.normalization.v1,layer2.m04.recovery.v1,"
        "layer2.m05.entity-resolution.v1,layer2.m06.semantic-enrichment.v1,"
        "layer2.m07.chunking-embedding.v1,layer2.m08.quality-review.v1,"
        "layer2.status.v1,layer2.recovery.v1,layer2.maintenance.v1",
        "--without-gossip",
        "--without-mingle",
        "--without-heartbeat",
        "--pool=solo",
    ]
    assert bootstrap._worker_arguments(platform="linux") == [
        "worker",
        "--loglevel=INFO",
        "--queues="
        "foundation.smoke.v1,layer1.m03.runs.v1,layer2.processing-workflow.v1,"
        "layer2.m02.nosql-ingestion.v1,layer2.m03.document-extraction.v1,"
        "layer2.m04.normalization.v1,layer2.m04.recovery.v1,"
        "layer2.m05.entity-resolution.v1,layer2.m06.semantic-enrichment.v1,"
        "layer2.m07.chunking-embedding.v1,layer2.m08.quality-review.v1,"
        "layer2.status.v1,layer2.recovery.v1,layer2.maintenance.v1",
        "--without-gossip",
        "--without-mingle",
        "--without-heartbeat",
    ]


@pytest.mark.unit
def test_worker_can_be_scoped_to_one_queue_group() -> None:
    assert bootstrap._worker_arguments(
        platform="win32",
        queues="layer2.m03.document-extraction.v1",
        concurrency=1,
        worker_name="local-m03-1",
    ) == [
        "worker",
        "--loglevel=INFO",
        "--queues=layer2.m03.document-extraction.v1",
        "--without-gossip",
        "--without-mingle",
        "--without-heartbeat",
        "--hostname=local-m03-1@%h",
        "--pool=solo",
        "--concurrency=1",
    ]

    with pytest.raises(ValueError, match="multiple processes"):
        bootstrap._worker_arguments(platform="win32", concurrency=2)


@pytest.mark.unit
def test_worker_resets_inherited_database_pool_after_fork(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = _runtime(monkeypatch)
    connected = MagicMock()
    disconnected = MagicMock()
    monkeypatch.setattr("data_platform.bootstrap.worker_process_init.connect", connected)
    monkeypatch.setattr("data_platform.bootstrap.worker_process_init.disconnect", disconnected)

    assert bootstrap.main(["worker"]) == 0

    handler = connected.call_args.args[0]
    assert connected.call_args.kwargs == {"weak": False}
    handler(sender=object())
    runtime.database.reset_after_fork.assert_called_once_with()
    disconnected.assert_called_once_with(handler)
    runtime.database.close.assert_called_once_with()


@pytest.mark.unit
def test_migrate_and_status_roles_emit_machine_readable_safe_results(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    runtime = _runtime(monkeypatch)
    result = MigrationRunResult(
        status="succeeded",
        applied=False,
        previous_heads=frozenset({"f000_0001"}),
        current_heads=frozenset({"f000_0001"}),
        expected_heads=frozenset({"f000_0001"}),
        lock_wait_ms=1,
        elapsed_ms=4,
    )
    runner = MagicMock()
    runner.upgrade.return_value = (result, result, result, result)
    monkeypatch.setattr(bootstrap, "OrderedMigrationRunner", MagicMock(return_value=runner))

    assert bootstrap.main(["migrate"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["foundation"]["current_heads"] == ["f000_0001"]
    assert output["layer1"]["current_heads"] == ["f000_0001"]
    assert output["layer2"]["current_heads"] == ["f000_0001"]
    assert output["layer3"]["current_heads"] == ["f000_0001"]

    runtime.migration.execute.return_value = MigrationCompatibility(
        status="compatible",
        current_heads=frozenset({"f000_0001"}),
        expected_heads=frozenset({"f000_0001"}),
    )
    assert bootstrap.main(["migration-status"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "compatible"
    bootstrap.build_runtime.assert_not_called()
    assert bootstrap.build_migration_runtime.call_count == 2


@pytest.mark.unit
def test_failed_migration_role_never_prints_raw_exception(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    runtime = _runtime(monkeypatch)
    runner = MagicMock()
    runner.upgrade.side_effect = MigrationExecutionFailed(
        code="MIGRATION_UPGRADE_FAILED",
        message="Foundation migration upgrade failed",
        details={"current_revision": None, "expected_revision": "f000_0001"},
    )
    monkeypatch.setattr(bootstrap, "OrderedMigrationRunner", MagicMock(return_value=runner))

    assert bootstrap.main(["migrate"]) == 2
    output = capsys.readouterr().out
    assert "password" not in output.lower()
    assert json.loads(output)["code"] == "MIGRATION_UPGRADE_FAILED"
    runtime.database.close.assert_called_once()
