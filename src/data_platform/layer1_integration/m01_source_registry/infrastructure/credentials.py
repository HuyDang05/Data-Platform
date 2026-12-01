"""Encrypted file-backed credential vault for the thesis runtime."""

from __future__ import annotations

import hashlib
import json
import os
import time
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from cryptography.fernet import Fernet, InvalidToken

from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    CredentialFact,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import CredentialType


class CredentialVaultError(RuntimeError):
    """Safe credential-vault failure that contains no credential material."""


@dataclass(frozen=True, slots=True)
class UsernamePasswordMaterial:
    username: str
    password: str
    auth_source: str


@dataclass(frozen=True, slots=True)
class ServiceAccountMaterial:
    client_email: str
    info: dict[str, str]


@dataclass(frozen=True, slots=True)
class CredentialReceipt:
    reference_id: UUID
    credential_type: str
    masked_identifier: str
    created_at: datetime


class EncryptedFileCredentialVault:
    """Store credential material encrypted below the configured server secret root."""

    def __init__(self, secret_root: Path) -> None:
        self._root = secret_root.resolve()
        self._key_path = self._root / "source-credential-vault.key"
        self._records = self._root / "source-credentials"
        self._lock = RLock()
        self._fernet = Fernet(self._load_or_create_key())

    def store_username_password(
        self,
        *,
        organization_id: str,
        username: str,
        password: str,
        auth_source: str,
        actor: str,
    ) -> CredentialReceipt:
        values = tuple(value.strip() for value in (organization_id, username, auth_source, actor))
        organization, normalized_username, normalized_auth_source, normalized_actor = values
        if not all(values) or not password:
            raise ValueError("credential fields are required")
        reference_id, created_at = uuid4(), datetime.now(UTC)
        payload = {
            "schema_version": "1.0",
            "reference_id": str(reference_id),
            "organization_id": organization,
            "credential_type": CredentialType.USERNAME_PASSWORD.value,
            "username": normalized_username,
            "password": password,
            "auth_source": normalized_auth_source,
            "active": True,
            "created_by": normalized_actor,
            "created_at": created_at.isoformat(),
            "revoked_by": None,
            "revoked_at": None,
            "revoke_reason": None,
        }
        self._write(reference_id, payload)
        return CredentialReceipt(
            reference_id,
            CredentialType.USERNAME_PASSWORD.value,
            self._mask(normalized_username),
            created_at,
        )

    def store_service_account(
        self,
        *,
        organization_id: str,
        service_account_json: str,
        actor: str,
    ) -> CredentialReceipt:
        organization, normalized_actor = organization_id.strip(), actor.strip()
        if not organization or not normalized_actor:
            raise ValueError("service account context is required")
        if not service_account_json or len(service_account_json.encode("utf-8")) > 65_536:
            raise ValueError("service account JSON is invalid")
        try:
            parsed = json.loads(service_account_json)
        except json.JSONDecodeError as error:
            raise ValueError("service account JSON is invalid") from error
        if not isinstance(parsed, dict):
            raise ValueError("service account JSON is invalid")
        required = {"type", "client_email", "private_key", "token_uri"}
        allowed = {
            "type",
            "project_id",
            "private_key_id",
            "private_key",
            "client_email",
            "client_id",
            "auth_uri",
            "token_uri",
            "auth_provider_x509_cert_url",
            "client_x509_cert_url",
            "universe_domain",
        }
        if parsed.keys() - allowed:
            raise ValueError("service account JSON is invalid")
        if required - parsed.keys() or parsed.get("type") != "service_account":
            raise ValueError("service account JSON is invalid")
        info = {key: str(value).strip() for key, value in parsed.items() if isinstance(value, str)}
        if any(not info.get(key) for key in required):
            raise ValueError("service account JSON is invalid")
        if "BEGIN PRIVATE KEY" not in info["private_key"]:
            raise ValueError("service account JSON is invalid")
        token = urlsplit(info["token_uri"])
        if token.scheme != "https" or not token.netloc or "@" not in info["client_email"]:
            raise ValueError("service account JSON is invalid")

        reference_id, created_at = uuid4(), datetime.now(UTC)
        payload: dict[str, Any] = {
            "schema_version": "1.0",
            "reference_id": str(reference_id),
            "organization_id": organization,
            "credential_type": CredentialType.SERVICE_ACCOUNT.value,
            "service_account": info,
            "active": True,
            "created_by": normalized_actor,
            "created_at": created_at.isoformat(),
            "revoked_by": None,
            "revoked_at": None,
            "revoke_reason": None,
        }
        self._write(reference_id, payload)
        return CredentialReceipt(
            reference_id,
            CredentialType.SERVICE_ACCOUNT.value,
            self._mask_email(info["client_email"]),
            created_at,
        )

    def get_credential(self, reference_id: UUID) -> CredentialFact | None:
        try:
            payload, encrypted = self._read(reference_id)
        except CredentialVaultError:
            return None
        return CredentialFact(
            reference_id=reference_id,
            organization_id=str(payload["organization_id"]),
            credential_type=CredentialType(str(payload["credential_type"])),
            revision=hashlib.sha256(encrypted).hexdigest(),
            active=bool(payload["active"]),
        )

    def resolve_username_password(
        self, reference_id: UUID, organization_id: str
    ) -> UsernamePasswordMaterial:
        payload, _ = self._read(reference_id)
        if (
            payload.get("organization_id") != organization_id
            or payload.get("credential_type") != CredentialType.USERNAME_PASSWORD.value
            or payload.get("active") is not True
        ):
            raise CredentialVaultError("credential reference is not available")
        return UsernamePasswordMaterial(
            username=str(payload["username"]),
            password=str(payload["password"]),
            auth_source=str(payload["auth_source"]),
        )

    def resolve_service_account(
        self, reference_id: UUID, organization_id: str
    ) -> ServiceAccountMaterial:
        payload, _ = self._read(reference_id)
        if (
            payload.get("organization_id") != organization_id
            or payload.get("credential_type") != CredentialType.SERVICE_ACCOUNT.value
            or payload.get("active") is not True
            or not isinstance(payload.get("service_account"), dict)
        ):
            raise CredentialVaultError("credential reference is not available")
        info = {
            str(key): str(value)
            for key, value in payload["service_account"].items()
            if isinstance(key, str) and isinstance(value, str)
        }
        return ServiceAccountMaterial(client_email=info["client_email"], info=info)

    def revoke(self, reference_id: UUID, organization_id: str, *, actor: str, reason: str) -> None:
        if not actor.strip() or not reason.strip():
            raise ValueError("actor and reason are required")
        payload, _ = self._read(reference_id)
        if payload.get("organization_id") != organization_id:
            raise CredentialVaultError("credential reference is not available")
        payload.update(
            active=False,
            revoked_by=actor.strip(),
            revoked_at=datetime.now(UTC).isoformat(),
            revoke_reason=reason.strip(),
        )
        self._write(reference_id, payload)

    def _load_or_create_key(self) -> bytes:
        self._root.mkdir(parents=True, exist_ok=True)
        generated = Fernet.generate_key()
        try:
            with self._key_path.open("xb") as stream:
                stream.write(generated)
                stream.flush()
                os.fsync(stream.fileno())
            self._restrict(self._key_path)
            return generated
        except FileExistsError:
            # API and worker may start together. The exclusive creator can have created the path
            # a few milliseconds before its key is fully flushed, so readers retry briefly.
            for _ in range(10):
                key = self._key_path.read_bytes().strip()
                try:
                    Fernet(key)
                except (ValueError, TypeError):
                    time.sleep(0.01)
                    continue
                return key
            raise CredentialVaultError("credential vault key is invalid") from None

    def _write(self, reference_id: UUID, payload: dict[str, Any]) -> None:
        encrypted = self._fernet.encrypt(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        )
        self._records.mkdir(parents=True, exist_ok=True)
        target = self._records / f"{reference_id}.bin"
        temporary = self._records / f".{reference_id}.{uuid4()}.tmp"
        with self._lock:
            temporary.write_bytes(encrypted)
            self._restrict(temporary)
            temporary.replace(target)
            self._restrict(target)

    def _read(self, reference_id: UUID) -> tuple[dict[str, Any], bytes]:
        path = self._records / f"{reference_id}.bin"
        try:
            encrypted = path.read_bytes()
            value = json.loads(self._fernet.decrypt(encrypted).decode("utf-8"))
        except (OSError, InvalidToken, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise CredentialVaultError("credential reference is not available") from error
        if not isinstance(value, dict) or value.get("reference_id") != str(reference_id):
            raise CredentialVaultError("credential reference is not available")
        return value, encrypted

    @staticmethod
    def _restrict(path: Path) -> None:
        with suppress(OSError):
            os.chmod(path, 0o600)

    @staticmethod
    def _mask(value: str) -> str:
        if len(value) <= 2:
            return "*" * len(value)
        return f"{value[0]}{'*' * (len(value) - 2)}{value[-1]}"

    @classmethod
    def _mask_email(cls, value: str) -> str:
        local, separator, domain = value.partition("@")
        if not separator:
            return cls._mask(value)
        return f"{cls._mask(local)}@{domain}"


__all__ = [
    "CredentialReceipt",
    "CredentialVaultError",
    "EncryptedFileCredentialVault",
    "ServiceAccountMaterial",
    "UsernamePasswordMaterial",
]
