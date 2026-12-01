import pytest
from tests.support.roles import ROLES, policies

from data_platform.layer5_management.m01_management_gateway.api.dependencies import _actor
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)

pytestmark = [pytest.mark.security, pytest.mark.tc("TC-L5-001"), pytest.mark.req("NFR-02")]


@pytest.mark.parametrize(("method", "endpoint", "allowed"), policies())
@pytest.mark.parametrize("role", ROLES)
def test_every_explicit_endpoint_role_declaration_uses_fail_closed_actor_check(
    method: str,
    endpoint: str,
    allowed: frozenset[str],
    role: str,
) -> None:
    if role in allowed | {"ADMINISTRATOR", "PLATFORM_ADMIN"}:
        assert _actor("caller-17", role, allowed) == "caller-17", (method, endpoint, role)
    else:
        with pytest.raises(GatewayUnavailable) as error:
            _actor("caller-17", role, allowed)
        assert error.value.status_code == 403
        assert error.value.code == "MANAGEMENT_FORBIDDEN"
