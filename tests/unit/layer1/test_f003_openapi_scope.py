"""F003/US1 API operation include/exclude scope."""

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
def test_admin_exclude_wins_and_does_not_create_active_asset() -> None:
    adapter, _fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration(),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    identities = {
        observation.identity
        for observation in scan.observations
        if isinstance(observation.identity, ApiOperationIdentity)
    }
    assert scan.examined_count == 6
    assert scan.included_count == 5
    assert scan.excluded_count == 1
    assert ApiOperationIdentity("POST", "/admin/{}") not in identities
    assert ApiOperationIdentity("POST", "/admin/reindex") not in identities
