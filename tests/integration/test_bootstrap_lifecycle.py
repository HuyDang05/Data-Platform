"""Real Docker acceptance test for clean, repeated, stopped, and restarted bootstrap."""

from __future__ import annotations

import os
import socket
from pathlib import Path
from uuid import uuid4

import pytest
from scripts.dev import (
    ProfileConfig,
    bootstrap_environment,
    collect_doctor_report,
    compose_inventory,
    write_bootstrap_evidence,
)


def _docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def _free_port() -> int:
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


@pytest.mark.integration
@pytest.mark.skipif(not _docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_clean_repeat_stop_start_restart_preserves_exact_resources() -> None:
    config = ProfileConfig.for_profile(
        "test",
        run_id=str(uuid4()),
        api_port=_free_port(),
        project_root=Path.cwd(),
    )
    try:
        first = bootstrap_environment(config, report=collect_doctor_report(config))
        first_inventory = compose_inventory(config)
        second = bootstrap_environment(config, report=collect_doctor_report(config))
        second_inventory = compose_inventory(config)

        assert first.status == "ready"
        assert second.status == "ready"
        assert first_inventory.service_names == {
            "api",
            "worker",
            "operational-db",
            "crm-db",
            "redis",
        }
        assert second_inventory.resource_ids == first_inventory.resource_ids
        assert second.secret_fingerprints == first.secret_fingerprints
        assert second.migration_head == "f000_0001"

        config.orchestrator.stop(("api", "worker"))
        config.orchestrator.start(("api", "worker"))
        config.orchestrator.restart(("api", "worker"))
        restarted = compose_inventory(config)
        assert restarted.running_services == first_inventory.service_names
        assert restarted.volume_names == first_inventory.volume_names
        evidence = write_bootstrap_evidence(
            config,
            (first, second),
            restart_verified=True,
        )
        assert evidence.is_file()
    finally:
        config.orchestrator.destroy_test_resources()
