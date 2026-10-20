from __future__ import annotations

from pathlib import Path

import pytest

from data_platform.layer1.source_registry.infrastructure.credentials import (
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
