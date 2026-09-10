"""Application image and process-role acceptance tests."""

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
    inspect_application_image,
)


def _docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def _free_port() -> int:
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


@pytest.mark.integration
@pytest.mark.skipif(not _docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_non_root_single_image_has_same_build_identity_and_no_heavy_platform() -> None:
    config = ProfileConfig.for_profile(
        "test",
        run_id=str(uuid4()),
        api_port=_free_port(),
        project_root=Path.cwd(),
    )
    try:
        result = bootstrap_environment(config, report=collect_doctor_report(config))
        image = inspect_application_image(config)

        assert result.status == "ready"
        assert image.runtime_user == "app"
        assert image.runtime_uid == 10001
        assert image.api_image_id == image.worker_image_id
        assert image.api_build_identity == image.worker_build_identity
        assert image.application_version == "0.1.0"
        assert image.migration_head == "f000_0001"
        assert not image.services.intersection(
            {"airbyte", "openmetadata", "minio", "neo4j", "pgvector", "keycloak", "vault"}
        )
    finally:
        config.orchestrator.destroy_test_resources()
