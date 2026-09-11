"""AC-020 concurrent run isolation and exact cleanup tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from scripts.dev import (
    ProfileConfig,
    bootstrap_environment,
    collect_doctor_report,
    compose_inventory,
)

from integration.smoke_support import (
    database_lines,
    docker_enabled,
    smoke_config,
)


@pytest.mark.integration
@pytest.mark.skipif(not docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_two_concurrent_runs_have_disjoint_state_and_preserve_development() -> None:
    first = smoke_config()
    second = smoke_config()
    development_sentinel = Path(".compose/development-isolation-sentinel")
    development_sentinel.parent.mkdir(parents=True, exist_ok=True)
    development_sentinel.write_text("preserve", encoding="utf-8")
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(bootstrap_environment, config, report=collect_doctor_report(config))
                for config in (first, second)
            ]
            assert all(future.result().status == "ready" for future in futures)

        first_inventory = compose_inventory(first)
        second_inventory = compose_inventory(second)
        assert first_inventory.resource_ids.isdisjoint(second_inventory.resource_ids)
        assert first.secret_root != second.secret_root
        assert first.operational_database != second.operational_database
        assert first.crm_database != second.crm_database

        database_lines(
            first,
            "INSERT INTO platform_core.audit_events "
            "(id,schema_version,actor_id,action,target_type,target_id,environment_id,tenant_id,"
            "correlation_id,result,error_code,occurred_at,build_version) VALUES "
            "(gen_random_uuid(),'1.0','local-developer','isolation.write','environment',NULL,"
            "'isolation-environment','isolation-tenant',gen_random_uuid(),'allowed',NULL,now(),'0.1.0')",
        )
        assert database_lines(second, "SELECT count(*) FROM platform_core.audit_events") == ["0"]

        first.orchestrator.destroy_test_resources()
        assert compose_inventory(second).running_services == second_inventory.running_services
        assert development_sentinel.read_text(encoding="utf-8") == "preserve"
    finally:
        first.orchestrator.destroy_test_resources()
        second.orchestrator.destroy_test_resources()
        development_sentinel.unlink(missing_ok=True)


@pytest.mark.integration
def test_cleanup_rejects_development_and_tampered_manifests_before_mutation(tmp_path: Path) -> None:
    development = ProfileConfig.for_profile("development", project_root=tmp_path)
    with pytest.raises(ValueError, match="restricted"):
        development.orchestrator.destroy_test_resources()

    test_config = ProfileConfig.for_profile(
        "test", run_id="tampered-manifest-run", project_root=tmp_path
    )
    test_config.manifest_path.parent.mkdir(parents=True)
    test_config.manifest_path.write_text('{"build": {}}', encoding="utf-8")
    with pytest.raises(ValueError, match="manifest"):
        test_config.orchestrator.destroy_test_resources()
    assert test_config.manifest_path.is_file()
