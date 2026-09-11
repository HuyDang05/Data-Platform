"""AC-026 real-database audit coverage for allowed, denied, failed, and worker actions."""

from __future__ import annotations

import httpx
import pytest
from scripts.dev import bootstrap_environment, collect_doctor_report

from data_platform.foundation.infrastructure.db.audit_repository import SqlAuditRepository
from integration.smoke_support import (
    database_lines,
    docker_enabled,
    smoke_config,
    smoke_headers,
    smoke_request,
    submit_smoke,
    wait_for_state,
)


@pytest.mark.integration
def test_audit_repository_surface_is_append_only() -> None:
    assert hasattr(SqlAuditRepository, "append")
    assert not hasattr(SqlAuditRepository, "update")
    assert not hasattr(SqlAuditRepository, "delete")


@pytest.mark.integration
@pytest.mark.skipif(not docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_audit_trail_covers_allowed_denied_failed_and_worker_operations() -> None:
    config = smoke_config()
    try:
        bootstrap_environment(config, report=collect_doctor_report(config))
        accepted = submit_smoke(config, "audit-allowed-0001", smoke_request())
        assert accepted.status_code == 202
        run = accepted.json()
        wait_for_state(config, run["task_id"], "audit-allowed-0001", {"succeeded"})

        denied_headers = smoke_headers(config, "audit-denied-0001")
        denied_headers["X-Tenant-ID"] = "tenant-outside"
        denied = httpx.post(
            f"http://127.0.0.1:{config.api_port}/api/v1/smoke-runs",
            headers=denied_headers,
            json=smoke_request(),
            timeout=6,
        )
        assert denied.status_code == 403
        assert "tenant-outside" not in denied.text

        failed = httpx.post(
            f"http://127.0.0.1:{config.api_port}/api/v1/smoke-runs",
            headers=smoke_headers(config, "audit-failed-0001"),
            json={"schema_version": "1.0", "producer": "security-test", "unknown": True},
            timeout=6,
        )
        assert failed.status_code == 422

        rows = database_lines(
            config,
            "SELECT actor_id || '|' || action || '|' || result || '|' || "
            "COALESCE(error_code, '') FROM platform_core.audit_events ORDER BY occurred_at",
        )
        assert any("local-developer|smoke.submit|allowed|" in row for row in rows)
        assert any("local-developer|smoke.execute|allowed|" in row for row in rows)
        assert any("local-developer|smoke.submit|denied|ACCESS_DENIED" in row for row in rows)
        assert any("local-developer|smoke.submit|failed|VALIDATION_ERROR" in row for row in rows)
        assert all("audit-allowed-0001" not in row for row in rows)
    finally:
        config.orchestrator.destroy_test_resources()
