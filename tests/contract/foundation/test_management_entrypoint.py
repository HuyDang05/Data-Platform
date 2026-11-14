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
