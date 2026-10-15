from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from data_platform.demo.management_console import CreatePostgreSQLSourceRequest, create_demo_app

pytestmark = pytest.mark.unit


class DemoServiceFake:
    def __init__(self) -> None:
        self.sources: list[dict[str, Any]] = []

    def connection_profile(self) -> dict[str, object]:
        return {
            "host": "db.example.supabase.co",
            "port": 5432,
            "database": "postgres",
            "tls_mode": "VERIFY_FULL",
        }

    def list_sources(self) -> list[dict[str, Any]]:
        return list(self.sources)

    def create_source(
        self, payload: CreatePostgreSQLSourceRequest, *, idempotency_key: str
    ) -> dict[str, Any]:
        del idempotency_key
        source = {
            "source_id": "018f0000-0000-7000-8000-000000000001",
            "source_key": payload.source_key,
            "display_name": payload.display_name,
            "source_type": "POSTGRESQL",
            "lifecycle": "DRAFT",
        }
        self.sources.append(source)
        return source

    def validate_source(self, source_id: object) -> dict[str, object]:
        del source_id
        return {"status": "AVAILABLE", "database": "postgres"}

    def discover_source(self, source_id: object) -> dict[str, object]:
        del source_id
        return {
            "schemas": [
                {
                    "name": "public",
                    "tables": [
                        {
                            "name": "customers",
                            "columns": [
                                {
                                    "name": "id",
                                    "ordinal_position": 1,
                                    "data_type": "uuid",
                                    "nullable": False,
                                }
                            ],
                        }
                    ],
                }
            ],
            "column_count": 1,
            "truncated": False,
        }

    def publication_status(self, source_id: object) -> dict[str, object]:
        del source_id
        return {
            "classification": "INITIAL",
            "can_publish": True,
            "failed_gates": [],
            "validation_status": "SUCCEEDED",
            "discovery_status": "SUCCEEDED",
        }

    def publish_source(self, source_id: object, *, idempotency_key: str) -> dict[str, object]:
        del source_id, idempotency_key
        return {
            "status": "PUBLISHED",
            "lifecycle": "ACTIVE",
            "published_config_version": 1,
            "receipt_id": "demo-publish-1",
        }


class HealthFake:
    def execute(self, correlation_id: object) -> dict[str, object]:
        del correlation_id
        return {"status": "healthy", "checks": {"operational_database": "available"}}


def test_demo_journey_contract_survives_browser_reload() -> None:
    service = DemoServiceFake()
    app = create_demo_app(service=service, health=HealthFake())

    with TestClient(app) as client:
        profile = client.get("/demo/api/connection-profile")
        created = client.post(
            "/demo/api/sources",
            headers={"Idempotency-Key": "demo-create-1"},
            json={
                "source_key": "supabase-demo",
                "display_name": "Supabase Demo",
                "include_schemas": ["public"],
            },
        )
        source_id = created.json()["source_id"]
        validation = client.post(f"/demo/api/sources/{source_id}/validate")
        discovery = client.post(f"/demo/api/sources/{source_id}/discover")
        publication_status = client.get(f"/demo/api/sources/{source_id}/publication")
        published = client.post(
            f"/demo/api/sources/{source_id}/publish",
            headers={"Idempotency-Key": "demo-publish-1"},
        )

    # A fresh browser client has no local state; the source still comes from the backend.
    with TestClient(app) as reloaded_client:
        listing = reloaded_client.get("/demo/api/sources")
        health = reloaded_client.get("/demo/api/health")

    assert profile.status_code == 200
    assert created.status_code == 201
    assert validation.json()["status"] == "AVAILABLE"
    assert discovery.json()["schemas"][0]["tables"][0]["columns"][0]["name"] == "id"
    assert publication_status.json()["can_publish"] is True
    assert published.json()["status"] == "PUBLISHED"
    assert listing.json()["items"][0]["source_key"] == "supabase-demo"
    assert health.json()["status"] == "healthy"
    combined_responses = profile.text + created.text + validation.text + discovery.text
    assert "password" not in combined_responses.lower()


def test_demo_source_request_rejects_inline_credentials() -> None:
    client = TestClient(create_demo_app(service=DemoServiceFake(), health=HealthFake()))

    response = client.post(
        "/demo/api/sources",
        headers={"Idempotency-Key": "demo-create-2"},
        json={
            "source_key": "supabase-demo",
            "display_name": "Supabase Demo",
            "include_schemas": ["public"],
            "password": "must-not-enter-contract",
        },
    )

    assert response.status_code == 422
    assert "must-not-enter-contract" not in response.text


def test_demo_app_serves_the_management_console_without_a_frontend_process() -> None:
    client = TestClient(
        create_demo_app(
            service=DemoServiceFake(),
            health=HealthFake(),
            static_dir=Path("frontend/management-console"),
        )
    )

    response = client.get("/")

    assert response.status_code == 200
    assert "Source control center" in response.text
    assert "RELEASE CONTROL" in response.text


def test_browser_api_keeps_json_content_type_when_request_adds_headers() -> None:
    script = Path("frontend/management-console/app.js").read_text(encoding="utf-8")

    request_options = script.index("...requestOptions")
    merged_headers = script.index(
        "headers: { 'Content-Type': 'application/json', ...headers }"
    )

    assert request_options < merged_headers
