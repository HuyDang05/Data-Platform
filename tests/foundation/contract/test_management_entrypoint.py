import subprocess
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest


def _entrypoint_module() -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "src" / "scripts" / "dev_management.py"
    spec = spec_from_file_location("dev_management", path)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_management_entrypoint_exposes_migration_api_worker_and_frontend() -> None:
    completed = subprocess.run(
        [sys.executable, "src/scripts/dev_management.py", "--dry-run"],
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
    monkeypatch.delenv("DATA_PLATFORM_NOSQL_INGESTION_WORKER_PROCESSES", raising=False)
    monkeypatch.delenv("DATA_PLATFORM_DOCUMENT_EXTRACTION_WORKER_PROCESSES", raising=False)

    workers = module.worker_commands()
    queue_arguments = [
        next(part for part in command if part.startswith("--queues=")) for command in workers
    ]

    assert len([item for item in queue_arguments if "document-extraction" in item]) == 2
    assert len(workers) == 14
    assert len([item for item in queue_arguments if "normalization" in item]) == 1
    assert len([item for item in queue_arguments if "entity-resolution" in item]) == 1
    assert len([item for item in queue_arguments if "m02.nosql-ingestion.v1" in item]) == 1
    assert all(
        not ("m02.nosql-ingestion.v1" in item and "document-extraction" in item)
        for item in queue_arguments
    )
    assert any(
        "foundation.smoke.v1" in item and "processing-workflow" in item for item in queue_arguments
    )
    assert any(
        "quality-review" in item and "entity-resolution" not in item for item in queue_arguments
    )
    assert any("layer2.maintenance.v1" in item for item in queue_arguments)
    control = [item for item in queue_arguments if item == "--queues=layer3.m04.v1"]
    stores = [item for item in queue_arguments if "layer3.m01.routes.v1" in item]
    assert len(control) == 2 and len(stores) == 4  # M04 never waits behind store routes
    assert all("layer3.m03.routes.v1" in item and "m04" not in item for item in stores)
    assert all("--concurrency=1" in command for command in workers)


def test_management_entrypoint_rejects_invalid_worker_process_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    monkeypatch.setenv("DATA_PLATFORM_NOSQL_INGESTION_WORKER_PROCESSES", "0")

    with pytest.raises(RuntimeError, match="between 1 and 16"):
        module.worker_commands()


def test_management_entrypoint_rejects_worker_total_above_connection_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    monkeypatch.setenv("DATA_PLATFORM_DOCUMENT_EXTRACTION_WORKER_PROCESSES", "5")

    with pytest.raises(RuntimeError, match="exceeds the safe connection budget"):
        module.worker_commands()


def test_default_workers_fit_the_configured_redis_connection_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    monkeypatch.delenv("DATA_PLATFORM_BROKER_MAX_CLIENTS", raising=False)
    monkeypatch.delenv("DATA_PLATFORM_DOCUMENT_EXTRACTION_WORKER_PROCESSES", raising=False)

    workers = module.worker_commands()

    assert module.broker_max_clients() == 256
    assert module.broker_client_estimate(len(workers)) <= 256 - module.BROKER_CLIENT_HEADROOM


def test_management_entrypoint_rejects_workers_above_redis_client_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    monkeypatch.setenv("DATA_PLATFORM_BROKER_MAX_CLIENTS", "30")

    with pytest.raises(RuntimeError, match="Redis client total 62 exceeds"):  # 4 + 2 + 14 * 4
        module.worker_commands()


def test_supervisor_restarts_an_unexpectedly_exited_worker(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = _entrypoint_module()
    monkeypatch.setattr(module, "PROCESS_LOG_ROOT", tmp_path)
    launched: list[tuple[str, ...]] = []

    class Process:
        def __init__(self, command: tuple[str, ...], **_: object) -> None:
            launched.append(command)

        def poll(self) -> None:
            return None

    monkeypatch.setattr(module.subprocess, "Popen", Process)
    dead = SimpleNamespace(poll=lambda: 1)
    command = ("python", "-m", "data_platform.bootstrap", "worker", "--worker-name=local-m04-1")
    managed = [module.ManagedProcess("local-m04-1", command, Path("."), {}, 0, dead)]

    module._supervise(managed, sleep=lambda _: None, clock=lambda: 0.0, max_cycles=2)

    assert launched == [command]
    assert isinstance(managed[0].process, Process)
    assert len(managed[0].restarts) == 1


def test_supervisor_stops_a_crash_loop_instead_of_flapping(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = _entrypoint_module()
    monkeypatch.setattr(module, "PROCESS_LOG_ROOT", tmp_path)
    monkeypatch.setattr(
        module.subprocess, "Popen", lambda *_args, **_kwargs: SimpleNamespace(poll=lambda: 1)
    )
    managed = [
        module.ManagedProcess(
            "local-nosql_ingestion-1",
            ("worker",),
            Path("."),
            {},
            0,
            SimpleNamespace(poll=lambda: 1),
        )
    ]

    with pytest.raises(RuntimeError, match="local-nosql_ingestion-1 exited 6 times"):
        module._supervise(managed, sleep=lambda _: None, clock=lambda: 0.0)


def test_supabase_runtime_uses_transaction_pooler_without_changing_migration() -> None:
    module = _entrypoint_module()
    base = {
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST": ("aws-0-ap-southeast-1.pooler.supabase.com"),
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
    # Only the API fans out concurrent reads, so only it gets the larger client pool.
    assert api_environment["DATA_PLATFORM_DATABASE_POOL_SIZE"] == "8"
    assert api_environment["DATA_PLATFORM_DATABASE_MAX_OVERFLOW"] == "8"
    assert "DATA_PLATFORM_DATABASE_POOL_SIZE" not in worker_environment
    explicit = module._command_environment(api, {**base, "DATA_PLATFORM_DATABASE_POOL_SIZE": "3"})
    assert explicit["DATA_PLATFORM_DATABASE_POOL_SIZE"] == "3"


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
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST": ("aws.example.pooler.supabase.com"),
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT": "5432",
    }


def test_management_entrypoint_rejects_stale_listener_before_false_readiness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    monkeypatch.setattr(module, "_port_is_listening", lambda host, port: port == 8000)

    with pytest.raises(RuntimeError, match=r"8000.*previous runtime"):
        module._require_free_management_ports()


def test_management_entrypoint_gracefully_stops_windows_process_group(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    signals: list[object] = []
    waits: list[int] = []
    monkeypatch.setattr(module.signal, "CTRL_BREAK_EVENT", 21, raising=False)
    process = SimpleNamespace(
        pid=1234,
        poll=lambda: None,
        send_signal=signals.append,
        wait=lambda timeout: waits.append(timeout),
    )

    module._terminate_process_tree(process, platform="nt")

    assert signals == [21]
    assert waits == [20]


def test_management_entrypoint_force_kills_only_after_graceful_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _entrypoint_module()
    calls: list[tuple[tuple[str, ...], dict[str, object]]] = []
    monkeypatch.setattr(module.signal, "CTRL_BREAK_EVENT", 21, raising=False)
    monkeypatch.setattr(module.shutil, "which", lambda command: "taskkill.exe")
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda command, **kwargs: calls.append((tuple(command), kwargs)),
    )

    def timed_out(*, timeout: int) -> None:
        raise subprocess.TimeoutExpired(("worker",), timeout)

    process = SimpleNamespace(
        pid=1234,
        poll=lambda: None,
        send_signal=lambda _signal: None,
        wait=timed_out,
    )

    module._terminate_process_tree(process, platform="nt")

    assert calls[0][0] == ("taskkill.exe", "/PID", "1234", "/T", "/F")


def test_management_entrypoint_reports_keyboard_cancel_without_parent_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _entrypoint_module()

    def cancel(*, keep_quick_edit: bool = False) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(module, "run", cancel)

    assert module.main([]) == 130
    assert "Startup cancelled by user" in capsys.readouterr().err


def test_management_entrypoint_reports_startup_timeout(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _entrypoint_module()

    def time_out(*, keep_quick_edit: bool = False) -> None:
        raise subprocess.TimeoutExpired(("python", "migrate"), 120)

    monkeypatch.setattr(module, "run", time_out)

    assert module.main([]) == 2
    output = capsys.readouterr().err
    assert "timed out after 120 seconds" in output
    assert "migrate" in output


def test_management_entrypoint_starts_frontend_only_after_api_is_ready(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = _entrypoint_module()
    monkeypatch.setattr(module, "PROCESS_LOG_ROOT", tmp_path)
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

    def stop(_managed: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(module, "_supervise", stop)
    monkeypatch.setattr(module.subprocess, "Popen", Process)
    monkeypatch.setattr(module.shutil, "which", lambda _: None)

    module.run()

    assert events.index("api-ready") < events.index("frontend")


def test_backend_output_is_persisted_per_process(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = _entrypoint_module()
    monkeypatch.setattr(module, "PROCESS_LOG_ROOT", tmp_path)
    command = (
        sys.executable,
        "-c",
        "print('consumer: Cannot connect to broker'); raise SystemExit(3)",
        "--worker-name=local-nosql_ingestion-1",
    )

    managed = module._launch(command, Path("."), dict(__import__("os").environ), 0)
    assert managed.process.wait(timeout=30) == 3
    for _ in range(50):
        log = tmp_path / "local-nosql_ingestion-1.log"
        if log.exists() and b"Cannot connect" in log.read_bytes():
            break
        __import__("time").sleep(0.1)

    content = (tmp_path / "local-nosql_ingestion-1.log").read_bytes()
    assert b"===== started" in content
    assert b"consumer: Cannot connect to broker" in content


def test_a_paused_console_never_blocks_child_output_or_its_log(tmp_path: Path) -> None:
    """A console that stops reading (QuickEdit "Select") drops lines instead of stalling."""
    module = _entrypoint_module()
    release = __import__("threading").Event()

    class PausedConsole:
        def __init__(self) -> None:
            self.lines: list[bytes] = []

        def write(self, data: bytes) -> int:
            release.wait(timeout=10)
            self.lines.append(data)
            return len(data)

        def flush(self) -> None:
            return None

    console = PausedConsole()
    sink = module.ConsoleSink(lambda: console, capacity=3)
    stream = __import__("io").BytesIO(b"".join(f"line {i}\n".encode() for i in range(50)))
    log = tmp_path / "local-api.log"
    module._pump_output(stream, log, sink)  # returns although the console never read a line
    assert log.read_bytes().count(b"line ") == 50
    assert sink.dropped >= 40
    release.set()
    for _ in range(200):
        if any(b"console was paused" in line for line in console.lines):
            break
        __import__("time").sleep(0.05)
    assert any(b"console was paused" in line for line in console.lines)


def test_main_forwards_keep_quick_edit(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _entrypoint_module()
    seen: list[bool] = []
    monkeypatch.setattr(
        module, "run", lambda *, keep_quick_edit=False: seen.append(keep_quick_edit)
    )
    assert module.main(["--keep-quick-edit"]) == 0
    assert module.main([]) == 0
    assert seen == [True, False]
