"""An unknown or malformed run id is a 404 problem, never a bare 500 (found by the read sweep)."""

import pytest

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayService,
    GatewayUnavailable,
)

pytestmark = [pytest.mark.tc("TC-L5-001"), pytest.mark.req("FR-15")]


class Reader:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def run(self, run_id: str, organization_id: str = "") -> dict:
        raise self.error


@pytest.mark.parametrize("error", [LookupError("run was not found"), ValueError("badly formed")])
def test_unknown_run_is_not_found(error: Exception) -> None:
    service = GatewayService.__new__(GatewayService)
    service._reader_method = lambda *_: Reader(error).run  # type: ignore[method-assign]
    with pytest.raises(GatewayUnavailable) as caught:
        service.run("x", "org")
    assert caught.value.status_code == 404
