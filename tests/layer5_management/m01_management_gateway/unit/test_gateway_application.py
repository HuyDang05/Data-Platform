from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m02_connector_adapters.composition import (
    build_connector_catalog_service,
)
from data_platform.layer1_integration.wiring.management_runtime import ManagementConflict
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayService,
    GatewayUnavailable,
)


class SourceReader:
    def dashboard_summary(self, organization_id: str) -> dict[str, Any]:
        assert organization_id == "org-one"
        return {
            "source_summary": {"status": "AVAILABLE", "total": 2},
            "run_summary": {"status": "AVAILABLE", "total": 3},
            "asset_summary": {"status": "AVAILABLE", "total": 5},
            "approval_summary": {"status": "AVAILABLE", "awaiting_review": 1},
            "platform_health": {"status": "AVAILABLE", "health": "DEGRADED"},
            "recent_activity": [{"action": "DISCOVERY_SUCCEEDED", "content": "forbidden"}],
        }

    def list_sources(
        self, organization_id: str, principal_id: str, roles: frozenset[str], page_size: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        assert (organization_id, principal_id, roles, page_size) == (
            "org-one",
            "operator-one",
            frozenset({"PLATFORM_ADMIN"}),
            50,
        )
        return [{"source_id": "source-one", "token": "must-not-leak"}], None

    def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
        assert "credential" not in body
        assert body["credential_ref"] == str(CREDENTIAL_ID)
        return {"source_id": "source-one", "credential_ref": body["credential_ref"]}


CREDENTIAL_ID = uuid4()


@dataclass(frozen=True)
class Receipt:
    reference_id: UUID
    credential_type: str = "USERNAME_PASSWORD"
    masked_identifier: str = "r****r"
    created_at: datetime = datetime(2026, 10, 23, tzinfo=UTC)


class CredentialVault:
    stored: tuple[str, str, str, str, str] | None = None
    revoked: tuple[UUID, str, str, str] | None = None

    def store_username_password(self, **values: str) -> Receipt:
        self.stored = (
            values["organization_id"],
            values["username"],
            values["password"],
            values["auth_source"],
            values["actor"],
        )
        return Receipt(CREDENTIAL_ID)

    def store_service_account(self, **values: str) -> Receipt:
        self.stored = (
            values["organization_id"],
            values["service_account_json"],
            "",
            "",
            values["actor"],
        )
        return Receipt(
            CREDENTIAL_ID,
            "SERVICE_ACCOUNT",
            "dri•••@example.test",
        )

    def revoke(self, reference_id: UUID, organization_id: str, *, actor: str, reason: str) -> None:
        self.revoked = (reference_id, organization_id, actor, reason)


def test_gateway_maps_public_source_reader_and_redacts() -> None:
    service = GatewayService(build_connector_catalog_service(), SourceReader())
    items, cursor = service.sources("org-one", "operator-one", frozenset({"PLATFORM_ADMIN"}), 50)
    assert cursor is None
    assert items == [{"source_id": "source-one", "token": "[REDACTED]"}]


def test_dashboard_composes_real_reader_metrics_and_redacts_activity() -> None:
    service = GatewayService(build_connector_catalog_service(), SourceReader())

    result = service.dashboard("org-one")

    assert result["connector_count"] == 15
    assert result["source_summary"] == {"status": "AVAILABLE", "total": 2}
    assert result["approval_summary"]["awaiting_review"] == 1
    assert result["recent_activity"][0]["content"] == "[REDACTED]"


def test_create_source_exchanges_one_time_secret_for_reference() -> None:
    vault = CredentialVault()
    service = GatewayService(build_connector_catalog_service(), SourceReader(), vault)

    result = service.create_source(
        {
            "connector_key": "mongodb",
            "organization_id": "org-one",
            "requested_by": "operator-one",
            "technical_owner_id": "platform-team",
            "business_owner_id": "data-owner",
            "credential": {"username": "reader", "password": "raw-secret", "auth_source": "admin"},
        }
    )

    assert vault.stored == ("org-one", "reader", "raw-secret", "admin", "operator-one")
    assert result == {
        "source_id": "source-one",
        "credential_ref": str(CREDENTIAL_ID),
        "credential_receipt": {
            "reference_id": str(CREDENTIAL_ID),
            "credential_type": "USERNAME_PASSWORD",
            "masked_identifier": "r****r",
            "created_at": "2026-10-23T00:00:00+00:00",
        },
    }


def test_create_source_rejects_missing_business_owner_before_storing_credential() -> None:
    vault = CredentialVault()
    service = GatewayService(build_connector_catalog_service(), SourceReader(), vault)

    with pytest.raises(GatewayUnavailable) as captured:
        service.create_source(
            {
                "connector_key": "mongodb",
                "organization_id": "org-one",
                "requested_by": "operator-one",
                "technical_owner_id": "platform-team",
                "credential": {
                    "username": "reader",
                    "password": "raw-secret",
                    "auth_source": "admin",
                },
            }
        )

    assert captured.value.code == "MANAGEMENT_SOURCE_OWNER_REQUIRED"
    assert captured.value.status_code == 422
    assert vault.stored is None


def test_google_drive_registration_rolls_back_vault_reference_on_failure() -> None:
    class FailingReader(SourceReader):
        def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
            assert "service_account_json" not in str(body)
            raise RuntimeError("registration failed")

    vault = CredentialVault()
    service = GatewayService(build_connector_catalog_service(), FailingReader(), vault)
    raw = '{"type":"service_account","private_key":"secret"}'

    with pytest.raises(GatewayUnavailable):
        service.create_source(
            {
                "connector_key": "google-drive",
                "organization_id": "org-one",
                "requested_by": "operator-one",
                "technical_owner_id": "platform-team",
                "business_owner_id": "data-owner",
                "credential": {"service_account_json": raw},
            }
        )

    assert vault.stored == ("org-one", raw, "", "", "operator-one")
    assert vault.revoked == (
        CREDENTIAL_ID,
        "org-one",
        "operator-one",
        "source registration did not complete",
    )


@pytest.mark.parametrize("capability", ["assets", "runs", "candidates", "audit"])
def test_missing_reader_capability_fails_as_safe_service_unavailable(capability: str) -> None:
    service = GatewayService(build_connector_catalog_service(), SourceReader())

    with pytest.raises(GatewayUnavailable) as captured:
        service.page(capability)

    assert captured.value.status_code == 503
    assert captured.value.code == "MANAGEMENT_DEPENDENCY_UNAVAILABLE"
    assert capability in captured.value.detail


def test_candidate_command_preserves_missing_optional_correlation_id() -> None:
    class DecisionReader(SourceReader):
        received: dict[str, Any] | None = None

        def decide_candidate(self, candidate_id: str, **values: Any) -> dict[str, Any]:
            self.received = {"candidate_id": candidate_id, **values}
            return {"candidate_id": candidate_id, "state": "APPROVED"}

    reader = DecisionReader()
    service = GatewayService(build_connector_catalog_service(), reader)

    result = service.decide_candidate(
        "candidate-one",
        "APPROVE",
        {
            "organization_id": "org-one",
            "expected_version": 0,
            "reason": "all assets checked",
            "correlation_id": None,
        },
        "steward-one",
    )

    assert result["state"] == "APPROVED"
    assert reader.received is not None
    assert reader.received["correlation_id"] is None


def test_publication_precondition_is_returned_as_safe_conflict() -> None:
    class PublicationReader(SourceReader):
        def publish(self, candidate_id: str, **values: Any) -> dict[str, Any]:
            del candidate_id, values
            raise SourceRegistryError(
                "L1-PUBLISH-PRECONDITION-FAILED",
                "publication requires a business owner",
                failed_gates=("BUSINESS_OWNER_REQUIRED",),
            )

    service = GatewayService(build_connector_catalog_service(), PublicationReader())

    with pytest.raises(GatewayUnavailable) as captured:
        service.publish_candidate(
            "candidate-one",
            {"organization_id": "org-one", "reason": "release", "expected_version": 0},
            "steward-one",
            "publish-one",
        )

    assert captured.value.status_code == 409
    assert captured.value.code == "L1-PUBLISH-PRECONDITION-FAILED"
    assert captured.value.detail == "publication requires a business owner"


@pytest.mark.parametrize(
    ("raised", "status", "code"),
    [
        (LookupError("manifest was not found"), 404, "MANAGEMENT_NOT_FOUND"),
        (
            ManagementConflict("M03-REFERENCE-UNAVAILABLE", "read reference is no longer valid"),
            409,
            "M03-REFERENCE-UNAVAILABLE",
        ),
    ],
)
def test_handoff_failures_are_safe_errors_not_internal_errors(
    raised: Exception, status: int, code: str
) -> None:
    class HandoffReader(SourceReader):
        def handoff(self, manifest_id: str, organization_id: str = "") -> dict[str, Any]:
            del manifest_id, organization_id
            raise raised

    service = GatewayService(build_connector_catalog_service(), HandoffReader())

    with pytest.raises(GatewayUnavailable) as captured:
        service.handoff("manifest-one", "org-one")

    assert captured.value.status_code == status
    assert captured.value.code == code
