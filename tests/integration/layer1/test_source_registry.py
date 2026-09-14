"""US1 real PostgreSQL source-registry acceptance tests."""

from __future__ import annotations

import os
from uuid import uuid4

import httpx
import pytest
from scripts.dev import ProfileConfig, collect_doctor_report, prepare_environment

from integration.layer1.support import source_registration
from integration.smoke_support import database_lines, smoke_config, smoke_headers


def _docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def _source_headers(config: ProfileConfig) -> dict[str, str]:
    headers = smoke_headers(config, "unused-source-key")
    headers.pop("Idempotency-Key")
    return headers


@pytest.mark.integration
@pytest.mark.skipif(not _docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_postgresql_registration_is_atomic_unique_and_tenant_scoped() -> None:
    config = smoke_config()
    prepared = prepare_environment(config, report=collect_doctor_report(config))
    try:
        prepared.orchestrator.migrate()
        config.orchestrator._run(
            "run",
            "--rm",
            "--no-deps",
            "--entrypoint",
            "alembic",
            "api",
            "-c",
            "alembic-layer1.ini",
            "upgrade",
            "head",
            timeout_seconds=90,
        )
        prepared.orchestrator.start_applications()
        url = f"http://127.0.0.1:{config.api_port}/api/v1/sources"
        registered_name = f"CRM-{uuid4().hex[:8]}"

        created = httpx.post(
            url,
            headers=_source_headers(config),
            json=source_registration(name=registered_name),
            timeout=12,
        )
        assert created.status_code == 201, created.text
        source_id = created.json()["source"]["source_id"]
        assert created.json()["source"]["lifecycle"] == "DRAFT"

        duplicate_name = httpx.post(
            url,
            headers=_source_headers(config),
            json=source_registration(name=f"  {registered_name.lower()}  ", host="another-crm-db"),
            timeout=12,
        )
        assert duplicate_name.status_code == 409

        duplicate_endpoint = httpx.post(
            url,
            headers=_source_headers(config),
            json=source_registration(name=f"other-{uuid4().hex[:8]}"),
            timeout=12,
        )
        assert duplicate_endpoint.status_code == 409

        invalid = source_registration(name="invalid")
        invalid["scope"] = {
            "schema_version": "1.0",
            "producer": "contract-test",
            "rules": [],
        }
        rejected = httpx.post(url, headers=_source_headers(config), json=invalid, timeout=12)
        assert rejected.status_code == 422

        assert database_lines(
            config,
            "SELECT count(*) FROM layer1_catalog.registered_sources",
        ) == ["1"]
        assert database_lines(
            config,
            "SELECT count(*) FROM layer1_catalog.source_configurations",
        ) == ["1"]
        assert database_lines(
            config,
            "SELECT count(*) FROM layer1_catalog.discovery_scopes",
        ) == ["1"]

        detail = httpx.get(f"{url}/{source_id}", headers=_source_headers(config), timeout=12)
        listed = httpx.get(url, headers=_source_headers(config), timeout=12)
        assert detail.status_code == 200
        assert [item["source_id"] for item in listed.json()] == [source_id]
    finally:
        config.orchestrator.destroy_test_resources()
