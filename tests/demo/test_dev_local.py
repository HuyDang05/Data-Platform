from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from scripts import dev_local

pytestmark = pytest.mark.unit


def test_prepare_runs_safe_migrations_then_seeds_and_checks_health(monkeypatch: object) -> None:
    calls: list[str] = []
    runtime = SimpleNamespace(
        foundation=SimpleNamespace(
            database=SimpleNamespace(engine="engine"),
            migration=SimpleNamespace(require_compatible=lambda: calls.append("compatible")),
            health=SimpleNamespace(execute=lambda _: SimpleNamespace(status="healthy")),
        ),
        service=SimpleNamespace(prepare_demo_source=lambda: calls.append("seed")),
    )
    patch = pytest.MonkeyPatch()
    patch.setattr(
        dev_local,
        "MigrationRunner",
        lambda _: SimpleNamespace(upgrade=lambda: calls.append("foundation")),
    )
    patch.setattr(dev_local.command, "upgrade", lambda *_: calls.append("layer1"))
    patch.setattr(
        dev_local,
        "prepare_demo_business_data",
        lambda _: calls.append("business-data") or {"demo_customers": 3},
    )
    try:
        report = dev_local.prepare_demo(runtime, project_root=Path.cwd(), seed=True)
    finally:
        patch.undo()

    assert calls == ["foundation", "layer1", "compatible", "business-data", "seed"]
    assert report["health"] == "healthy"
    assert report["layer1_migration"] == "l1m03_0002"
    assert report["demo_rows"] == {"demo_customers": 3}


def test_main_prepare_only_closes_runtime_without_starting_server(monkeypatch: object) -> None:
    calls: list[str] = []
    runtime = SimpleNamespace(close=lambda: calls.append("close"))
    patch = pytest.MonkeyPatch()
    patch.setattr(dev_local, "build_demo_runtime", lambda: runtime)
    patch.setattr(dev_local, "prepare_demo", lambda *_, **__: {"health": "healthy"})
    patch.setattr(dev_local.uvicorn, "run", lambda *_, **__: calls.append("serve"))
    try:
        result = dev_local.main(["--prepare-only"])
    finally:
        patch.undo()

    assert result == 0
    assert calls == ["close"]
