"""Phase 6 public asset-issue contract coverage."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.api.v2.router import router
from data_platform.layer1.contracts.v2.assets import AssetIssueV2
from data_platform.shared.contracts.access import AccessContext

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
ASSET_ID = UUID("33333333-3333-4333-8333-333333333333")


@pytest.mark.contract
def test_asset_issue_endpoint_exposes_tenant_scoped_filters_and_safe_payload() -> None:
    app = FastAPI()
    app.include_router(router)
    context = AccessContext("test-env", "tenant-a", "tester", RUN_ID)
    app.dependency_overrides[require_layer1_access] = lambda: context
    issue = AssetIssueV2(
        issue_id=UUID("44444444-4444-4444-8444-444444444444"),
        source_id=SOURCE_ID,
        run_id=RUN_ID,
        asset_id=ASSET_ID,
        metadata_version_id=None,
        canonical_path="broken/fake.pdf",
        code="INVALID_PDF",
        severity="ERROR",
        message="Object does not contain a valid PDF structure",
        retryable=False,
        occurred_at=NOW,
    )
    listing = MagicMock()
    listing.execute.return_value = (issue,)
    app.state.list_asset_issues_v2 = listing
    client = TestClient(app)

    response = client.get(
        "/api/v2/asset-issues",
        params={"source_id": str(SOURCE_ID), "run_id": str(RUN_ID), "asset_id": str(ASSET_ID)},
    )

    assert response.status_code == 200
    assert response.json()[0]["message"] == issue.message
    assert "secret" not in response.text.casefold()
    listing.execute.assert_called_once_with(
        context, source_id=SOURCE_ID, run_id=RUN_ID, asset_id=ASSET_ID
    )


@pytest.mark.contract
def test_asset_issue_contract_rejects_unknown_codes_and_extra_fields() -> None:
    base = {
        "issue_id": UUID("44444444-4444-4444-8444-444444444444"),
        "source_id": SOURCE_ID,
        "run_id": RUN_ID,
        "asset_id": None,
        "metadata_version_id": None,
        "canonical_path": "broken/fake.pdf",
        "code": "INVALID_PDF",
        "severity": "ERROR",
        "message": "Invalid PDF",
        "retryable": False,
        "occurred_at": NOW,
    }
    with pytest.raises(ValueError):
        AssetIssueV2.model_validate({**base, "code": "RAW_PROVIDER_EXCEPTION"})
    with pytest.raises(ValueError):
        AssetIssueV2.model_validate({**base, "provider_error": "sensitive"})
