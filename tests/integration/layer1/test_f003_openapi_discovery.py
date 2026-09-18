"""F003/US1 OpenAPI adapter discovery against gold fixtures."""

from __future__ import annotations

import pytest

from tests.unit.layer1.f003_openapi_support import (
    ANONYMOUS,
    DEADLINE,
    api_scope,
    connector,
    openapi_configuration,
)


@pytest.mark.integration
def test_gold_openapi_discovery_catalogs_five_operations_and_zero_business_calls() -> None:
    adapter, fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration(),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    assert scan.examined_count == 6
    assert scan.included_count == 5
    assert scan.excluded_count == 1
    assert len(scan.observations) == 5
    assert fetcher.business_operation_requests == 0
    assert scan.business_operation_requests == 0
