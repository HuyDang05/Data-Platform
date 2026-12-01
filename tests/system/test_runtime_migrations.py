import httpx
import pytest
from tests.support.runtime import TestRuntime

pytestmark = [pytest.mark.system]


@pytest.mark.tc("TC-ARC-006")
@pytest.mark.req("NFR-04")
def test_all_core_migrations_apply_and_second_upgrade_is_noop(system_runtime: TestRuntime) -> None:
    assert all(r["status"] == "succeeded" for r in system_runtime.migration_first)
    assert all(not r["applied"] for r in system_runtime.migration_second)
    assert all(r["current_heads"] == r["expected_heads"] for r in system_runtime.migration_second)


@pytest.mark.tc("TC-L5-006")
@pytest.mark.req("NFR-07")
def test_actual_api_health_exposes_component_state_without_hanging(
    system_runtime: TestRuntime,
) -> None:
    response = httpx.get(system_runtime.base_url + "/health", timeout=10)
    assert response.status_code == 200, response.text
    assert response.json()["status"] in {"HEALTHY", "healthy", "ok", "OK", "READY", "ready"}
