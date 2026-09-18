"""F003/US1 OpenAPI reference graph handling."""

from __future__ import annotations

import pytest
from tests.unit.layer1.f003_openapi_support import (
    ANONYMOUS,
    DEADLINE,
    api_scope,
    connector,
    openapi_configuration,
)

from data_platform.layer1.domain.metadata import IssueCode


@pytest.mark.unit
def test_gold_document_resolves_local_and_approved_external_references() -> None:
    adapter, fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration(),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    assert scan.is_complete
    assert fetcher.external_reference_requests >= 1
    assert not any(
        issue.code is IssueCode.OPENAPI_REFERENCE_BLOCKED for issue in scan.issues
    )


@pytest.mark.unit
def test_blocked_external_reference_is_located() -> None:
    adapter, _fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration("fixture://f003/openapi/variants/blocked.yaml"),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    assert any(issue.code is IssueCode.OPENAPI_REFERENCE_BLOCKED for issue in scan.issues)


@pytest.mark.unit
def test_unresolved_reference_is_located() -> None:
    adapter, _fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration("fixture://f003/openapi/variants/unresolved.yaml"),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    assert any(issue.code is IssueCode.OPENAPI_REFERENCE_UNRESOLVED for issue in scan.issues)


@pytest.mark.unit
def test_circular_reference_finishes_with_located_issue() -> None:
    adapter, _fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration("fixture://f003/openapi/variants/circular.yaml"),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    assert scan.is_complete
    assert any(issue.code is IssueCode.OPENAPI_REFERENCE_CIRCULAR for issue in scan.issues)
