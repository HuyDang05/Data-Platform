"""F003/US1 discovery must not call described REST business operations."""

from __future__ import annotations

import pytest
from tests.unit.layer1.f003_openapi_support import (
    ANONYMOUS,
    DEADLINE,
    api_scope,
    connector,
    openapi_configuration,
)

from data_platform.layer1.contracts.errors import CapabilityContractError
from data_platform.layer1.infrastructure.openapi.fetcher import CountingMetadataDocumentFetcher


@pytest.mark.unit
def test_source_test_and_discovery_make_zero_business_calls() -> None:
    adapter, fetcher = connector()
    configuration = openapi_configuration()
    adapter.test_connection(configuration, ANONYMOUS, api_scope(), deadline_at=DEADLINE)
    scan = adapter.collect_metadata(configuration, ANONYMOUS, api_scope(), deadline_at=DEADLINE)

    assert fetcher.business_operation_requests == 0
    assert scan.business_operation_requests == 0
    assert fetcher.spec_document_requests >= 1


@pytest.mark.unit
def test_business_url_fetch_is_counted_and_blocked() -> None:
    fetcher = CountingMetadataDocumentFetcher()
    with pytest.raises(CapabilityContractError):
        fetcher.fetch(
            "https://api.customer-returns.example.invalid/v1/customers/1",
            ANONYMOUS,
            max_bytes=1024,
        )
    assert fetcher.business_operation_requests == 1
