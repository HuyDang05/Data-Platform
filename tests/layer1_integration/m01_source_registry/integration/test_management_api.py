"""HTTP behavior through the module-local FastAPI app."""

from typing import Any

import pytest

from data_platform.layer1_integration.m01_source_registry.application.ports.facts import PublishFact
from tests.layer1_integration.m01_source_registry.unit.helpers import uuid7

pytestmark = pytest.mark.integration

HEADERS = {
    "X-Organization-ID": "acme-data",
    "X-Principal-ID": "admin-platform",
    "X-Roles": "PLATFORM_ADMIN",
    "Idempotency-Key": "register-001",
}


def payload() -> dict[str, Any]:
    return {
        "source_key": "crm-primary",
        "display_name": "CRM Primary",
        "source_type": "POSTGRESQL",
        "endpoint": {
            "host": "db.internal",
            "port": 5432,
            "database": "crm",
            "tls_mode": "VERIFY_FULL",
        },
        "scope": {
            "include_schemas": ["public"],
            "include_relations": ["public.*"],
            "exclude_relations": [],
        },
        "credential_ref_id": str(uuid7(3)),
        "technical_owner_id": "team-integrations",
        "business_owner_id": "owner-crm",
    }


def test_register_replay_detail_list_and_strict_request(api_runtime: tuple[Any, Any]) -> None:
    client, state, _ = api_runtime
    created = client.post("/api/v1/sources", headers=HEADERS, json=payload())
    replay = client.post("/api/v1/sources", headers=HEADERS, json=payload())

    assert created.status_code == 201
    assert replay.status_code == 201
    assert created.json()["source_id"] == replay.json()["source_id"]
    assert created.headers["etag"] == replay.headers["etag"]
    assert len(state.sources) == len(state.audits) == len(state.outbox) == 1

    source_id = created.json()["source_id"]
    detail = client.get(f"/api/v1/sources/{source_id}", headers=HEADERS)
    listing = client.get("/api/v1/sources", headers=HEADERS)
    assert detail.status_code == 200
    assert detail.headers["etag"] == created.headers["etag"]
    assert len(listing.json()["items"]) == 1

    invalid = payload() | {"password": "must-not-be-accepted"}
    rejected = client.post(
        "/api/v1/sources", headers=HEADERS | {"Idempotency-Key": "invalid"}, json=invalid
    )
    assert rejected.status_code == 422
    assert "must-not-be-accepted" not in rejected.text


def test_full_management_route_lifecycle(api_runtime: tuple[Any, Any, Any]) -> None:
    client, state, publish_facts = api_runtime
    created = client.post("/api/v1/sources", headers=HEADERS, json=payload())
    source_id = created.json()["source_id"]

    updated = client.patch(
        f"/api/v1/sources/{source_id}",
        headers=HEADERS | {"If-Match": created.headers["etag"]},
        json={"display_name": "CRM Production"},
    )
    assert updated.status_code == 200

    config_payload = {
        key: value
        for key, value in payload().items()
        if key in {"source_type", "endpoint", "scope", "credential_ref_id"}
    } | {"change_summary": "Narrow scope"}
    version = client.post(
        f"/api/v1/sources/{source_id}/config-versions",
        headers=HEADERS | {"Idempotency-Key": "config-v2", "If-Match": updated.headers["etag"]},
        json=config_payload,
    )
    assert version.status_code == 201
    history = client.get(f"/api/v1/sources/{source_id}/config-versions", headers=HEADERS)
    detail = client.get(f"/api/v1/sources/{source_id}/config-versions/2", headers=HEADERS)
    assert history.status_code == detail.status_code == 200
    assert len(history.json()) == 2

    aggregate = next(iter(state.sources.values()))
    publish_facts.fact = PublishFact(
        aggregate.source_id.value,
        aggregate.versions[2].config_version_id,
        uuid7(700),
        uuid7(701),
        True,
        True,
        aggregate.updated_at,
    )
    published = client.post(
        f"/api/v1/sources/{source_id}/config-versions/2/actions/publish",
        headers=HEADERS | {"Idempotency-Key": "publish-v2", "If-Match": version.headers["etag"]},
    )
    assert published.status_code == 200

    disabled = client.post(
        f"/api/v1/sources/{source_id}/actions/disable",
        headers=HEADERS | {"Idempotency-Key": "disable"},
        json={"reason": "Retired through management API"},
    )
    assert disabled.status_code == 202
    assert disabled.json()["revoke_status"] == "PENDING"

    confirmation = client.post(
        f"/api/v1/sources/{source_id}/archive-confirmations", headers=HEADERS
    )
    archived = client.post(
        f"/api/v1/sources/{source_id}/actions/archive",
        headers=HEADERS | {"Idempotency-Key": "archive"},
        json={"confirmation_token": confirmation.json()["confirmation_token"]},
    )
    audit = client.get(f"/api/v1/sources/{source_id}/audit-events", headers=HEADERS)
    assert archived.status_code == 200
    assert archived.json()["lifecycle"] == "ARCHIVED"
    assert len(audit.json()) == 6


def test_stale_etag_returns_safe_problem_details(api_runtime: tuple[Any, Any, Any]) -> None:
    client, _, _ = api_runtime
    created = client.post("/api/v1/sources", headers=HEADERS, json=payload())
    response = client.patch(
        f"/api/v1/sources/{created.json()['source_id']}",
        headers=HEADERS | {"If-Match": '"stale"'},
        json={"display_name": "Rejected Update"},
    )
    assert response.status_code == 412
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["error_code"] == "L1-VERSION-CONFLICT"
    assert response.json()["current_etag"] == created.headers["etag"]
