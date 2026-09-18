"""F003/US1 REST contract metadata completeness."""

from __future__ import annotations

import pytest
from tests.unit.layer1.f003_openapi_support import (
    ANONYMOUS,
    DEADLINE,
    api_scope,
    connector,
    openapi_configuration,
)

from data_platform.layer1.domain.metadata import ApiOperationIdentity


@pytest.mark.unit
def test_gold_operations_keep_parameters_bodies_responses_and_security() -> None:
    adapter, _fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration(),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    by_identity = {
        (item.identity.method, item.identity.path): item
        for item in scan.observations
        if isinstance(item.identity, ApiOperationIdentity)
    }
    customer = by_identity[("GET", "/customers/{}")]
    created = by_identity[("POST", "/returns")]
    patched = by_identity[("PATCH", "/returns/{}")]

    locations = {item["in"] for item in customer.metadata["parameters"]}  # type: ignore[index]
    assert {"path", "query", "header"} <= locations
    assert created.metadata["request_bodies"]
    assert {item["status"] for item in created.metadata["responses"]} >= {"201", "400"}  # type: ignore[index]
    assert patched.metadata["deprecated"] is True
    assert customer.provenance["json_pointer"].startswith("/paths/")
    assert "DemoApiKey" in customer.metadata["service"]["security_scheme_names"]  # type: ignore[index]
