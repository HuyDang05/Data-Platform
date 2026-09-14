"""US6 public canonical asset HTTP contract tests."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from data_platform.foundation.api.app import create_app
from data_platform.layer1.api.router import mount_source_registry_routes
from data_platform.layer1.contracts.assets import (
    AssetDetail,
    AssetSummary,
    DeclaredTypeIdentity,
    ExternalIdentity,
    MetadataVersion,
    SchemaField,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.support import layer1_headers

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
ASSET_ID = UUID("44444444-4444-4444-8444-444444444444")
VERSION_ID = UUID("55555555-5555-4555-8555-555555555555")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")


class _Secret:
    def get_secret_value(self) -> str:
        return "local-test-token"


class _Settings:
    environment_id = "f001-test"
    tenant_id = "synthetic-tenant"

    def development_token(self) -> _Secret:
        return _Secret()


def _metadata() -> MetadataVersion:
    return MetadataVersion(
        version_id=VERSION_ID,
        version_number=1,
        fingerprint="b" * 64,
        creating_run_id=RUN_ID,
        observed_at=NOW,
        object_comment="CRM customers",
        fields=(
            SchemaField(
                name="id",
                ordinal_position=1,
                source_datatype="bigint",
                declared_type_identity=DeclaredTypeIdentity(
                    schema_name="pg_catalog", type_name="int8", category="N"
                ),
                canonical_datatype="INTEGER",
                nullable=False,
                primary_key_ordinal=1,
            ),
        ),
        relationships=(),
        diff=(),
    )


def _summary() -> AssetSummary:
    return AssetSummary(
        asset_id=ASSET_ID,
        source_id=SOURCE_ID,
        external_identity=ExternalIdentity(
            database_name="crm_dev", schema_name="public", object_name="customer"
        ),
        asset_type="TABLE",
        observation_status="ACTIVE",
        current_version=1,
        fingerprint="b" * 64,
        last_observed_run_id=RUN_ID,
    )


def _client() -> tuple[TestClient, MagicMock, MagicMock, MagicMock]:
    list_assets = MagicMock()
    list_assets.execute.return_value = (_summary(),)
    get_asset = MagicMock()
    get_asset.execute.return_value = AssetDetail(
        asset=_summary(),
        first_seen_at=NOW,
        last_observed_at=NOW,
        metadata=_metadata(),
    )
    list_versions = MagicMock()
    list_versions.execute.return_value = (_metadata(),)
    app = create_app(settings=cast(Any, _Settings()), clock=FixedClock(NOW))
    mount_source_registry_routes(
        app,
        register_source=MagicMock(),
        list_sources=MagicMock(),
        get_source=MagicMock(),
        list_assets=list_assets,
        get_asset=get_asset,
        list_asset_versions=list_versions,
    )
    return TestClient(app), list_assets, get_asset, list_versions


def _reviewed_paths() -> dict[str, Any]:
    document = yaml.safe_load(
        Path("specs/002-register-postgresql-source/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )
    return cast(dict[str, Any], document["paths"])


@pytest.mark.contract
def test_asset_paths_operations_parameters_and_statuses_match_reviewed_openapi() -> None:
    client, _, _, _ = _client()
    actual = cast(FastAPI, client.app).openapi()["paths"]
    reviewed = _reviewed_paths()

    expected_parameters = {
        "/api/v1/assets": {
            "X-Environment-ID",
            "X-Tenant-ID",
            "X-Correlation-ID",
            "source_id",
            "asset_type",
            "observation_status",
        },
        "/api/v1/assets/{asset_id}": {
            "asset_id",
            "X-Environment-ID",
            "X-Tenant-ID",
            "X-Correlation-ID",
        },
        "/api/v1/assets/{asset_id}/versions": {
            "asset_id",
            "X-Environment-ID",
            "X-Tenant-ID",
            "X-Correlation-ID",
        },
    }
    for path, parameters in expected_parameters.items():
        assert actual[path]["get"]["operationId"] == reviewed[path]["get"]["operationId"]
        assert set(actual[path]["get"]["responses"]) == set(reviewed[path]["get"]["responses"])
        assert {item["name"] for item in actual[path]["get"]["parameters"]} == parameters


@pytest.mark.contract
def test_asset_list_detail_and_history_are_closed_canonical_responses() -> None:
    client, list_assets, get_asset, list_versions = _client()
    headers = layer1_headers()

    listed = client.get(
        "/api/v1/assets",
        headers=headers,
        params={
            "source_id": str(SOURCE_ID),
            "asset_type": "TABLE",
            "observation_status": "ACTIVE",
        },
    )
    detail = client.get(f"/api/v1/assets/{ASSET_ID}", headers=headers)
    history = client.get(f"/api/v1/assets/{ASSET_ID}/versions", headers=headers)

    assert listed.status_code == detail.status_code == history.status_code == 200
    assert listed.json()[0] == _summary().model_dump(mode="json")
    assert detail.json()["metadata"] == _metadata().model_dump(mode="json")
    assert history.json()[0]["creating_run_id"] == str(RUN_ID)
    assert set(detail.json()) == {"asset", "first_seen_at", "last_observed_at", "metadata"}
    list_assets.execute.assert_called_once()
    assert list_assets.execute.call_args.kwargs == {
        "source_id": SOURCE_ID,
        "asset_type": "TABLE",
        "observation_status": "ACTIVE",
    }
    get_asset.execute.assert_called_once()
    list_versions.execute.assert_called_once()

    with pytest.raises(ValidationError):
        AssetSummary.model_validate({**_summary().model_dump(), "unexpected": "forbidden"})


@pytest.mark.contract
def test_asset_filters_reject_values_outside_closed_enums() -> None:
    client, list_assets, _, _ = _client()

    response = client.get(
        "/api/v1/assets",
        headers=layer1_headers(),
        params={"asset_type": "MATERIALIZED_VIEW"},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    list_assets.execute.assert_not_called()
