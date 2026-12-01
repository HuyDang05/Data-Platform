from __future__ import annotations

import json
from pathlib import Path

import pytest

from data_platform.layer1_integration.m01_source_registry.infrastructure.credentials import (
    CredentialVaultError,
    EncryptedFileCredentialVault,
)


def test_store_returns_reference_and_never_writes_plaintext(tmp_path: Path) -> None:
    vault = EncryptedFileCredentialVault(tmp_path)

    receipt = vault.store_username_password(
        organization_id="thesis-org",
        username="atlas-reader",
        password="correct horse battery staple",  # noqa: S106 - synthetic test value
        auth_source="admin",
        actor="operator",
    )

    assert receipt.masked_identifier == "a**********r"
    assert receipt.credential_type == "USERNAME_PASSWORD"
    written = b"".join(path.read_bytes() for path in tmp_path.rglob("*") if path.is_file())
    assert b"atlas-reader" not in written
    assert b"correct horse battery staple" not in written
    fact = vault.get_credential(receipt.reference_id)
    assert fact is not None and fact.active and fact.organization_id == "thesis-org"


def test_resolve_survives_restart_and_is_tenant_scoped(tmp_path: Path) -> None:
    receipt = EncryptedFileCredentialVault(tmp_path).store_username_password(
        organization_id="thesis-org",
        username="reader",
        password="secret-value",  # noqa: S106 - synthetic test value
        auth_source="admin",
        actor="operator",
    )
    restarted = EncryptedFileCredentialVault(tmp_path)

    material = restarted.resolve_username_password(receipt.reference_id, "thesis-org")

    assert material.username == "reader"
    assert material.password == "secret-value"  # noqa: S105 - synthetic test value
    assert material.auth_source == "admin"
    with pytest.raises(CredentialVaultError, match="not available"):
        restarted.resolve_username_password(receipt.reference_id, "other-org")


def test_revoke_makes_reference_unavailable(tmp_path: Path) -> None:
    vault = EncryptedFileCredentialVault(tmp_path)
    receipt = vault.store_username_password(
        organization_id="thesis-org",
        username="reader",
        password="secret-value",  # noqa: S106 - synthetic test value
        auth_source="admin",
        actor="operator",
    )

    vault.revoke(receipt.reference_id, "thesis-org", actor="operator", reason="rotation")

    fact = vault.get_credential(receipt.reference_id)
    assert fact is not None and not fact.active
    with pytest.raises(CredentialVaultError, match="not available"):
        vault.resolve_username_password(receipt.reference_id, "thesis-org")


@pytest.mark.parametrize(
    "username,password,auth_source",
    [("", "x", "admin"), ("u", "", "admin"), ("u", "x", "")],
)
def test_empty_material_is_rejected(
    tmp_path: Path, username: str, password: str, auth_source: str
) -> None:
    vault = EncryptedFileCredentialVault(tmp_path)
    with pytest.raises(ValueError):
        vault.store_username_password(
            organization_id="thesis-org",
            username=username,
            password=password,
            auth_source=auth_source,
            actor="operator",
        )


def test_service_account_is_validated_encrypted_and_restart_safe(tmp_path: Path) -> None:
    vault = EncryptedFileCredentialVault(tmp_path)
    raw = json.dumps(
        {
            "type": "service_account",
            "project_id": "thesis-project",
            "private_key_id": "key-id",
            "private_key": "-----BEGIN PRIVATE KEY-----\nTEST\n-----END PRIVATE KEY-----\n",
            "client_email": "drive-reader@thesis-project.iam.gserviceaccount.com",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    )

    receipt = vault.store_service_account(
        organization_id="thesis-org",
        service_account_json=raw,
        actor="operator",
    )

    assert receipt.credential_type == "SERVICE_ACCOUNT"
    assert receipt.masked_identifier.endswith("@thesis-project.iam.gserviceaccount.com")
    written = b"".join(path.read_bytes() for path in tmp_path.rglob("*") if path.is_file())
    assert b"drive-reader" not in written and b"BEGIN PRIVATE KEY" not in written
    material = EncryptedFileCredentialVault(tmp_path).resolve_service_account(
        receipt.reference_id, "thesis-org"
    )
    assert material.client_email == "drive-reader@thesis-project.iam.gserviceaccount.com"
    assert material.info["private_key_id"] == "key-id"


@pytest.mark.parametrize(
    "value",
    [
        "not-json",
        "{}",
        '{"type":"authorized_user"}',
        '{"type":"service_account","client_email":"reader@example.com"}',
    ],
)
def test_invalid_service_account_is_rejected_without_echo(tmp_path: Path, value: str) -> None:
    vault = EncryptedFileCredentialVault(tmp_path)
    with pytest.raises(ValueError, match="service account") as failure:
        vault.store_service_account(
            organization_id="thesis-org",
            service_account_json=value,
            actor="operator",
        )
    assert value not in str(failure.value)


def test_service_account_rejects_unknown_fields_and_is_tenant_scoped(tmp_path: Path) -> None:
    raw = json.dumps(
        {
            "type": "service_account",
            "private_key": "-----BEGIN PRIVATE KEY-----\nSYNTHETIC\n-----END PRIVATE KEY-----\n",
            "client_email": "reader@example.test",
            "token_uri": "https://oauth2.googleapis.com/token",
            "unexpected_secret": "must-not-be-accepted",
        }
    )
    vault = EncryptedFileCredentialVault(tmp_path)
    with pytest.raises(ValueError, match="service account") as failure:
        vault.store_service_account(
            organization_id="thesis-org", service_account_json=raw, actor="operator"
        )
    assert "unexpected_secret" not in str(failure.value)

    valid = json.dumps(
        {
            "type": "service_account",
            "private_key": "-----BEGIN PRIVATE KEY-----\nSYNTHETIC\n-----END PRIVATE KEY-----\n",
            "client_email": "reader@example.test",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    )
    receipt = vault.store_service_account(
        organization_id="thesis-org", service_account_json=valid, actor="operator"
    )
    with pytest.raises(CredentialVaultError, match="not available"):
        vault.resolve_service_account(receipt.reference_id, "other-org")
    vault.revoke(receipt.reference_id, "thesis-org", actor="operator", reason="rollback")
    with pytest.raises(CredentialVaultError, match="not available"):
        vault.resolve_service_account(receipt.reference_id, "thesis-org")


def test_service_account_input_size_is_bounded_before_json_parse(tmp_path: Path) -> None:
    oversized = "{" + ("x" * 65_536) + "}"

    with pytest.raises(ValueError, match="service account") as failure:
        EncryptedFileCredentialVault(tmp_path).store_service_account(
            organization_id="thesis-org",
            service_account_json=oversized,
            actor="operator",
        )

    assert oversized not in str(failure.value)
