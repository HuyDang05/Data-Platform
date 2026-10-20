from typing import Any

import pytest

from data_platform.layer1.connector_adapters.composition import build_connector_catalog_service
from data_platform.layer5.management_gateway.application import GatewayService, GatewayUnavailable


class SourceReader:
    def list_sources(
        self, organization_id: str, principal_id: str, roles: frozenset[str], page_size: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        assert (organization_id, principal_id, roles, page_size) == (
            "org-one",
            "operator-one",
            frozenset({"PLATFORM_ADMIN"}),
            50,
        )
        return [{"source_id": "source-one", "token": "must-not-leak"}], None


def test_gateway_maps_public_source_reader_and_redacts() -> None:
    service = GatewayService(build_connector_catalog_service(), SourceReader())
    items, cursor = service.sources("org-one", "operator-one", frozenset({"PLATFORM_ADMIN"}), 50)
    assert cursor is None
    assert items == [{"source_id": "source-one", "token": "[REDACTED]"}]


@pytest.mark.parametrize("capability", ["assets", "runs", "candidates", "audit"])
def test_missing_reader_capability_fails_as_safe_service_unavailable(capability: str) -> None:
    service = GatewayService(build_connector_catalog_service(), SourceReader())

    with pytest.raises(GatewayUnavailable) as captured:
        service.page(capability)

    assert captured.value.status_code == 503
    assert captured.value.code == "MANAGEMENT_DEPENDENCY_UNAVAILABLE"
    assert capability in captured.value.detail
