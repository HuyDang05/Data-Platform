"""F003/US2 MCP listing lifecycle, pagination and completeness."""

from __future__ import annotations

import pytest
from tests.unit.layer1.f003_mcp_support import (
    ANONYMOUS,
    DEADLINE,
    GOLD_HTTP_ENDPOINT,
    connector,
    mcp_http_configuration,
    mcp_scope,
    mcp_stdio_configuration,
)

from data_platform.layer1.contracts.errors import CapabilityContractError, Layer1V3ErrorCode
from data_platform.layer1.infrastructure.mcp.connector import FORBIDDEN_METHODS


@pytest.mark.unit
def test_gold_listing_initializes_and_catalogues_advertised_capabilities() -> None:
    adapter = connector()
    scan = adapter.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    session = adapter._sessions["fixture://f003/mcp/customer-server-v1"]
    assert session.counters["initialize"] >= 1
    assert session.counters["notifications/initialized"] >= 1
    assert session.counters["resources/list"] >= 1
    assert session.counters["resources/templates/list"] >= 1
    assert session.counters["tools/list"] >= 1
    assert scan.is_complete
    assert len(scan.observations) == 7
    assert all(session.counters[method] == 0 for method in FORBIDDEN_METHODS)


@pytest.mark.unit
def test_http_and_stdio_share_listing_semantics() -> None:
    http = connector(key=GOLD_HTTP_ENDPOINT)
    stdio = connector()
    http_scan = http.collect_metadata(
        mcp_http_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    stdio_scan = stdio.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    assert {item.identity.canonical for item in http_scan.observations} == {
        item.identity.canonical for item in stdio_scan.observations
    }


@pytest.mark.unit
def test_paginated_listing_follows_opaque_cursors() -> None:
    adapter = connector("paginated")
    scan = adapter.collect_metadata(
        mcp_stdio_configuration(),
        ANONYMOUS,
        mcp_scope(),
        deadline_at=DEADLINE,
    )
    assert scan.is_complete
    assert scan.examined_count >= 7


@pytest.mark.unit
@pytest.mark.parametrize(
    "variant",
    ("disconnect", "repeated_cursor", "list_changed"),
)
def test_incomplete_listing_variants_fail_closed(variant: str) -> None:
    adapter = connector(variant)
    with pytest.raises(CapabilityContractError) as caught:
        adapter.collect_metadata(
            mcp_stdio_configuration(max_pages=8),
            ANONYMOUS,
            mcp_scope(),
            deadline_at=DEADLINE,
        )
    assert caught.value.code == Layer1V3ErrorCode.DISCOVERY_INCOMPLETE.value


@pytest.mark.unit
def test_page_limit_marks_discovery_incomplete() -> None:
    adapter = connector("paginated")
    with pytest.raises(CapabilityContractError) as caught:
        adapter.collect_metadata(
            mcp_stdio_configuration(max_pages=1),
            ANONYMOUS,
            mcp_scope(),
            deadline_at=DEADLINE,
        )
    assert caught.value.code == Layer1V3ErrorCode.DISCOVERY_INCOMPLETE.value
