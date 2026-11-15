import subprocess
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest


def _entrypoint_module() -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "scripts" / "dev_management.py"
    spec = spec_from_file_location("dev_management", path)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_management_entrypoint_exposes_migration_api_worker_and_frontend() -> None:
    completed = subprocess.run(
        [sys.executable, "scripts/dev_management.py", "--dry-run"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    output = completed.stdout
    assert "data_platform.bootstrap migrate" in output
    assert "data_platform.bootstrap api" in output
    assert "data_platform.bootstrap worker" in output
    assert "npm" in output and "run dev" in output


def test_management_entrypoint_starts_queue_scoped_windows_workers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    monkeypatch.delenv("DATA_PLATFORM_INGESTION_WORKER_PROCESSES", raising=False)

    workers = module.worker_commands()
    queue_arguments = [
        next(part for part in command if part.startswith("--queues=")) for command in workers
    ]

    assert len([item for item in queue_arguments if "document-extraction" in item]) == 3
    assert len(workers) == 9
    assert len([item for item in queue_arguments if "normalization" in item]) == 2
    assert len([item for item in queue_arguments if "entity-resolution" in item]) == 1
    assert len([item for item in queue_arguments if "m02.nosql-ingestion.v1" in item]) == 3
    assert all(
        "m02.nosql-ingestion.v1" in item
        for item in queue_arguments
        if "document-extraction" in item
    )
    assert any(
        "foundation.smoke.v1" in item and "processing-workflow" in item
        for item in queue_arguments
    )
    assert any(
        "quality-review" in item and "entity-resolution" not in item
        for item in queue_arguments
    )
    assert any("layer2.maintenance.v1" in item for item in queue_arguments)
    assert all("--concurrency=1" in command for command in workers)


def test_management_entrypoint_rejects_invalid_worker_process_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    monkeypatch.setenv("DATA_PLATFORM_INGESTION_WORKER_PROCESSES", "0")

    with pytest.raises(RuntimeError, match="between 1 and 16"):
        module.worker_commands()


def test_management_entrypoint_rejects_worker_total_above_connection_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    monkeypatch.setenv("DATA_PLATFORM_INGESTION_WORKER_PROCESSES", "5")

    with pytest.raises(RuntimeError, match="exceeds the safe connection budget"):
        module.worker_commands()


def test_supabase_runtime_uses_transaction_pooler_without_changing_migration() -> None:
    module = _entrypoint_module()
    base = {
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST": (
            "aws-0-ap-southeast-1.pooler.supabase.com"
        ),
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT": "5432",
    }
    api = (sys.executable, "-m", "data_platform.bootstrap", "api")
    worker = (sys.executable, "-m", "data_platform.bootstrap", "worker")

    api_environment = module._command_environment(api, base)
    worker_environment = module._command_environment(worker, base)

    assert base["DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT"] == "5432"
    assert api_environment["DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT"] == "6543"
    assert worker_environment["DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT"] == "6543"
    assert api_environment["DATA_PLATFORM_DATABASE_POOL_MODE"] == "transaction"
    assert worker_environment["DATA_PLATFORM_DATABASE_POOL_MODE"] == "transaction"


def test_non_supabase_runtime_keeps_configured_database_endpoint() -> None:
    module = _entrypoint_module()
    base = {
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST": "127.0.0.1",
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT": "5432",
    }

    result = module._command_environment(
        (sys.executable, "-m", "data_platform.bootstrap", "api"), base
    )

    assert result == base


def test_launcher_reads_only_non_secret_database_routing_from_dotenv(
    tmp_path: Path,
) -> None:
    module = _entrypoint_module()
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST=aws.example.pooler.supabase.com\n"
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT=5432\n"
        "DATA_PLATFORM_OPERATIONAL_PASSWORD_FILE=secret-path\n",
        encoding="utf-8",
    )

    result = module._hydrate_launcher_database_environment({}, env_file)

    assert result == {
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST": (
            "aws.example.pooler.supabase.com"
        ),
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT": "5432",
    }


def test_management_entrypoint_rejects_stale_listener_before_false_readiness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    monkeypatch.setattr(module, "_port_is_listening", lambda host, port: port == 8000)

    with pytest.raises(RuntimeError, match=r"8000.*previous runtime"):
        module._require_free_management_ports()


def test_management_entrypoint_terminates_the_complete_windows_process_tree(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    calls: list[tuple[tuple[str, ...], dict[str, object]]] = []
    monkeypatch.setattr(module.shutil, "which", lambda command: "taskkill.exe")
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda command, **kwargs: calls.append((tuple(command), kwargs)),
    )
    process = SimpleNamespace(pid=1234, poll=lambda: None)

    module._terminate_process_tree(process, platform="nt")

    assert calls[0][0] == ("taskkill.exe", "/PID", "1234", "/T", "/F")


def test_management_entrypoint_reports_keyboard_cancel_without_parent_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _entrypoint_module()

    def cancel() -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(module, "run", cancel)

    assert module.main([]) == 130
    assert "Startup cancelled by user" in capsys.readouterr().err


def test_management_entrypoint_reports_startup_timeout(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _entrypoint_module()

    def time_out() -> None:
        raise subprocess.TimeoutExpired(("python", "migrate"), 120)

    monkeypatch.setattr(module, "run", time_out)

    assert module.main([]) == 2
    output = capsys.readouterr().err
    assert "timed out after 120 seconds" in output
    assert "migrate" in output


def test_management_entrypoint_starts_frontend_only_after_api_is_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    events: list[str] = []

    class Process:
        def __init__(self, command: tuple[str, ...], **_: object) -> None:
            events.append("frontend" if command[-2:] == ("run", "dev") else command[-1])
            self.pid = len(events)

        def wait(self) -> None:
            if events[-1] == "frontend":
                raise KeyboardInterrupt

        def poll(self) -> int:
            return 0

    monkeypatch.setattr(module, "_require_free_management_ports", lambda: None)
    monkeypatch.setattr(module, "_run_migration", lambda *_: events.append("migration"))
    monkeypatch.setattr(module, "_wait_ready", lambda *_: events.append("api-ready"))
    monkeypatch.setattr(module.subprocess, "Popen", Process)
    monkeypatch.setattr(module.shutil, "which", lambda _: None)

    module.run()

    assert events.index("api-ready") < events.index("frontend")
