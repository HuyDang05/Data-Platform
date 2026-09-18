"""F003/US1 REST identity rules for missing and duplicate operationId values."""

from __future__ import annotations

import pytest

from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    CanonicalCapabilityMetadata,
    IssueCode,
)

from .f003_openapi_support import (
    ANONYMOUS,
    DEADLINE,
    api_scope,
    connector,
    openapi_configuration,
)


@pytest.mark.unit
def test_missing_operation_id_is_catalogued_by_method_and_path() -> None:
    adapter, _fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration(),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    customers = [
        item
        for item in scan.observations
        if isinstance(item, CanonicalCapabilityMetadata)
        and isinstance(item.identity, ApiOperationIdentity)
        and item.identity.method == "GET"
        and item.identity.path.startswith("/customers/")
    ]
    assert len(customers) == 1
    assert customers[0].metadata["operation_id"] is None


@pytest.mark.unit
def test_duplicate_operation_id_creates_separate_assets_with_warning() -> None:
    adapter, _fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration("fixture://f003/openapi/variants/duplicate-operation-id.yaml"),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    assert len(scan.observations) == 2
    assert any(issue.code is IssueCode.DUPLICATE_OPERATION_ID for issue in scan.issues)


@pytest.mark.unit
def test_equivalent_template_paths_are_not_promoted() -> None:
    adapter, _fetcher = connector()
    scan = adapter.collect_metadata(
        openapi_configuration("fixture://f003/openapi/variants/equivalent-template-paths.yaml"),
        ANONYMOUS,
        api_scope(),
        deadline_at=DEADLINE,
    )
    assert scan.observations == ()
    assert any(issue.code is IssueCode.DUPLICATE_CAPABILITY_IDENTITY for issue in scan.issues)
