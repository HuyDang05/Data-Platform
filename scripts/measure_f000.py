"""Measure final F000 acceptance budgets on one isolated reference profile."""

from __future__ import annotations

import json
import time
from datetime import datetime
from typing import cast
from uuid import uuid4

from scripts.dev import (
    PROJECT_ROOT,
    ProfileConfig,
    _artifact_write,
    _free_local_port,
    _source_revision,
    bootstrap_environment,
    collect_doctor_report,
    collect_toolchain_versions,
    observe_health,
    record_bootstrap_result,
    submit_smoke,
)


def _elapsed_seconds(started_at: float) -> float:
    return round(time.monotonic() - started_at, 3)


def _utc(value: object) -> datetime:
    if not isinstance(value, str):
        raise RuntimeError("smoke response timestamp is missing")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _metric(value: float, limit: float) -> dict[str, float | bool]:
    return {"value": value, "limit": limit, "within_budget": value <= limit}


def measure() -> dict[str, object]:
    """Run two bootstraps plus health/migration/smoke/shutdown with real dependencies."""
    config = ProfileConfig.for_profile(
        "test",
        run_id=str(uuid4()),
        api_port=_free_local_port(),
        project_root=PROJECT_ROOT,
    )
    shutdown_seconds: float | None = None
    try:
        first = bootstrap_environment(config, report=collect_doctor_report(config))
        second = bootstrap_environment(config, report=collect_doctor_report(config))
        record_bootstrap_result(config, second)

        started_at = time.monotonic()
        health = observe_health(config, "healthy")
        health_seconds = _elapsed_seconds(started_at)

        migration = config.orchestrator.migrate()
        migration_seconds = float(cast(int, migration["elapsed_ms"])) / 1000
        migration_lock_seconds = float(cast(int, migration["lock_wait_ms"])) / 1000

        nonce = uuid4()
        key = f"performance-{uuid4().hex}"
        started_at = time.monotonic()
        accepted = submit_smoke(config, nonce=nonce, idempotency_key=key, wait=False)
        publish_seconds = _elapsed_seconds(started_at)

        started_at = time.monotonic()
        completed = submit_smoke(config, nonce=nonce, idempotency_key=key, wait=True)
        observation_seconds = _elapsed_seconds(started_at)
        if accepted.get("task_id") != completed.get("task_id"):
            raise RuntimeError("performance smoke run lost its logical task identity")
        if completed.get("state") != "succeeded":
            raise RuntimeError("performance smoke run did not succeed")
        worker_seconds = round(
            (
                _utc(completed.get("completed_at")) - _utc(completed.get("created_at"))
            ).total_seconds(),
            3,
        )

        started_at = time.monotonic()
        config.orchestrator.down()
        shutdown_seconds = _elapsed_seconds(started_at)

        metrics = {
            "cached_bootstrap_seconds": _metric(second.elapsed_seconds, 120),
            "health_seconds": _metric(health_seconds, 5),
            "migration_lock_seconds": _metric(migration_lock_seconds, 10),
            "migration_total_seconds": _metric(migration_seconds, 60),
            "publish_seconds": _metric(publish_seconds, 5),
            "worker_completion_seconds": _metric(worker_seconds, 60),
            "terminal_observation_seconds": _metric(observation_seconds, 65),
            "shutdown_seconds": _metric(shutdown_seconds, 30),
        }
        return {
            "schema_version": 1,
            "feature": "F000",
            "source_revision": _source_revision(PROJECT_ROOT),
            "profile": "isolated-reference-test",
            "run_id": config.run_id,
            "toolchain": collect_toolchain_versions().as_dict(),
            "first_bootstrap": {
                "startup_mode": first.startup_mode,
                "elapsed_seconds": first.elapsed_seconds,
            },
            "second_bootstrap": {
                "startup_mode": second.startup_mode,
                "elapsed_seconds": second.elapsed_seconds,
                "secret_fingerprints_preserved": (
                    first.secret_fingerprints == second.secret_fingerprints
                ),
            },
            "health_status": health.get("status"),
            "migration_status": migration.get("status"),
            "smoke_state": completed.get("state"),
            "metrics": metrics,
            "status": (
                "passed"
                if all(cast(bool, metric["within_budget"]) for metric in metrics.values())
                else "failed"
            ),
            "secret_values_recorded": False,
        }
    finally:
        if shutdown_seconds is None and config.manifest_path.exists():
            config.orchestrator.down()
        if config.manifest_path.exists():
            config.orchestrator.destroy_test_resources()


def main() -> int:
    payload = measure()
    destination = PROJECT_ROOT / "artifacts" / "f000" / "performance.json"
    _artifact_write(destination, payload)
    print(json.dumps({"ok": payload["status"] == "passed", "artifact": str(destination)}))
    return 0 if payload["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
