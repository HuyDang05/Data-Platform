"""Internal accounts, role permissions and session tokens of the Control Plane.

There is no self-registration: the platform is internal, accounts are provisioned (one per role
by ``src/scripts/seed_management_accounts.py``) and the platform administrator manages them. State is
one JSON document (``management_access_file``) holding only password *hashes* (scrypt); every
change is written atomically and raises ``revision`` (optimistic concurrency for the admin UI).

Session tokens are stateless and HMAC-signed (``dps1.<payload>.<signature>``). They carry only the
username and the account's ``session_version``; the role and the granted features are read from the
store on every request, so an administrator's change applies to signed-in users immediately and a
disabled account or a reset password invalidates its sessions.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .features import (
    ACCOUNT_ROLES,
    ADMIN_ROLES,
    EDITABLE_ROLES,
    FEATURE_KEYS,
    FEATURES,
    default_role_features,
)

SCHEMA_VERSION = 1
TOKEN_PREFIX = "dps1"  # noqa: S105 - token format tag, not a secret
MIN_PASSWORD_LENGTH = 8
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}
_MAX_FAILURES = 5
_LOCK_SECONDS = 60.0


class AccessControlError(Exception):
    def __init__(self, code: str, detail: str, status_code: int) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status_code = status_code


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, dklen=32, **_SCRYPT)
    return "scrypt${n}${r}${p}${salt}${digest}".format(
        **_SCRYPT,
        salt=base64.b64encode(salt).decode(),
        digest=base64.b64encode(digest).decode(),
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = encoded.split("$")
        if scheme != "scrypt":
            return False
        actual = hashlib.scrypt(
            password.encode(),
            salt=base64.b64decode(salt),
            dklen=32,
            n=int(n),
            r=int(r),
            p=int(p),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, base64.b64decode(digest))


_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True, slots=True)
class Account:
    username: str
    display_name: str
    role: str
    organization_id: str
    enabled: bool
    session_version: int
    updated_at: str

    @property
    def is_admin(self) -> bool:
        return self.role in ADMIN_ROLES


@dataclass(frozen=True, slots=True)
class SessionToken:
    token: str
    expires_at: datetime


def new_document(accounts: list[dict[str, Any]], *, actor: str = "system:seed") -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "revision": 1,
        "updated_at": _now_iso(),
        "updated_by": actor,
        "role_features": default_role_features(),
        "accounts": accounts,
    }


def account_record(
    username: str, display_name: str, role: str, organization_id: str, password: str
) -> dict[str, Any]:
    if role not in ACCOUNT_ROLES:
        raise ValueError(f"unknown role {role}")
    return {
        "username": username,
        "display_name": display_name,
        "role": role,
        "organization_id": organization_id,
        "enabled": True,
        "password_hash": hash_password(password),
        "session_version": 1,
        "updated_at": _now_iso(),
    }


def write_document(path: Path, document: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


def load_or_create_secret(path: Path) -> bytes:
    if path.exists():
        secret = path.read_bytes().strip()
        if len(secret) >= 32:
            return secret
    path.parent.mkdir(parents=True, exist_ok=True)
    secret = secrets.token_hex(32).encode()
    path.write_bytes(secret)
    return secret


class AccessControlStore:
    """Thread-safe store over one JSON file; reloads when the file changes on disk."""

    def __init__(
        self,
        path: Path,
        secret: bytes,
        *,
        session_ttl_seconds: int = 8 * 3600,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if not path.exists():
            raise AccessControlError(
                "ACCOUNTS_NOT_PROVISIONED",
                "no management accounts exist; run src/scripts/seed_management_accounts.py",
                503,
            )
        self._path = path
        self._secret = secret
        self._ttl = session_ttl_seconds
        self._clock = clock
        self._lock = threading.RLock()
        self._mtime = -1.0
        self._document: dict[str, Any] = {}
        self._failures: dict[str, tuple[int, float]] = {}
        self._reload()

    # -- persistence -------------------------------------------------------------------------
    def _reload(self) -> None:
        with self._lock:
            mtime = self._path.stat().st_mtime
            if mtime == self._mtime:
                return
            document = json.loads(self._path.read_text(encoding="utf-8"))
            if document.get("schema_version") != SCHEMA_VERSION:
                raise AccessControlError(
                    "ACCESS_STORE_INCOMPATIBLE", "access-control file has another schema", 503
                )
            role_features = document.setdefault("role_features", {})
            for role, features in default_role_features().items():
                role_features.setdefault(role, features)
            self._document = document
            self._mtime = mtime

    def _commit(self, actor: str) -> None:
        self._document["revision"] = int(self._document["revision"]) + 1
        self._document["updated_at"] = _now_iso()
        self._document["updated_by"] = actor
        write_document(self._path, self._document)
        self._mtime = self._path.stat().st_mtime

    def _record(self, username: str) -> dict[str, Any] | None:
        return next(
            (item for item in self._document["accounts"] if item["username"] == username), None
        )

    @staticmethod
    def _account(record: dict[str, Any]) -> Account:
        return Account(
            username=record["username"],
            display_name=record.get("display_name") or record["username"],
            role=record["role"],
            organization_id=record["organization_id"],
            enabled=bool(record.get("enabled", True)),
            session_version=int(record.get("session_version", 1)),
            updated_at=record.get("updated_at", ""),
        )

    # -- reads ---------------------------------------------------------------------------------
    @property
    def revision(self) -> int:
        self._reload()
        return int(self._document["revision"])

    def features_for(self, role: str) -> frozenset[str]:
        if role in ADMIN_ROLES:
            return FEATURE_KEYS
        self._reload()
        granted = self._document["role_features"].get(role, [])
        return frozenset(item for item in granted if item in FEATURE_KEYS)

    def snapshot(self) -> dict[str, Any]:
        self._reload()
        with self._lock:
            document = self._document
            return {
                "revision": int(document["revision"]),
                "updated_at": document.get("updated_at"),
                "updated_by": document.get("updated_by"),
                "roles": [
                    {"role": role, "editable": False, "features": sorted(FEATURE_KEYS)}
                    for role in ("PLATFORM_ADMIN",)
                ]
                + [
                    {
                        "role": role,
                        "editable": True,
                        "features": sorted(self.features_for(role)),
                    }
                    for role in EDITABLE_ROLES
                ],
                "catalog": [
                    {
                        "key": feature.key,
                        "kind": feature.kind,
                        "group": feature.group,
                        "label": feature.label,
                        "description": feature.description,
                        "default_roles": list(feature.default_roles),
                    }
                    for feature in FEATURES
                ],
                "accounts": [
                    {
                        "username": account.username,
                        "display_name": account.display_name,
                        "role": account.role,
                        "organization_id": account.organization_id,
                        "enabled": account.enabled,
                        "updated_at": account.updated_at,
                    }
                    for account in map(self._account, document["accounts"])
                ],
            }

    # -- sessions ------------------------------------------------------------------------------
    def authenticate(self, username: str, password: str) -> tuple[Account, SessionToken]:
        username = username.strip()
        now = self._clock()
        with self._lock:
            failures, locked_until = self._failures.get(username, (0, 0.0))
            if locked_until > now:
                raise AccessControlError(
                    "ACCOUNT_TEMPORARILY_LOCKED",
                    f"too many failed sign-ins; try again in {int(locked_until - now) + 1} s",
                    429,
                )
        self._reload()
        record = self._record(username)
        valid = verify_password(password, record["password_hash"] if record else _DUMMY_HASH)
        if record is None or not valid or not record.get("enabled", True):
            with self._lock:
                failures += 1
                self._failures[username] = (
                    (0, now + _LOCK_SECONDS) if failures >= _MAX_FAILURES else (failures, 0.0)
                )
            raise AccessControlError(
                "INVALID_CREDENTIALS", "username or password is incorrect", 401
            )
        with self._lock:
            self._failures.pop(username, None)
        account = self._account(record)
        return account, self._issue(account, now)

    def _issue(self, account: Account, now: float) -> SessionToken:
        expires = int(now) + self._ttl
        payload = _b64(
            json.dumps(
                {
                    "sub": account.username,
                    "sv": account.session_version,
                    "iat": int(now),
                    "exp": expires,
                },
                separators=(",", ":"),
            ).encode()
        )
        signature = _b64(hmac.new(self._secret, payload.encode(), hashlib.sha256).digest())
        return SessionToken(
            f"{TOKEN_PREFIX}.{payload}.{signature}", datetime.fromtimestamp(expires, UTC)
        )

    def resolve(self, token: str) -> tuple[Account, datetime]:
        """The account of a valid session token, or ``AccessControlError`` (401)."""
        invalid = AccessControlError("AUTHENTICATION_REQUIRED", "sign in again", 401)
        prefix, _, rest = token.partition(".")
        payload, _, signature = rest.partition(".")
        if prefix != TOKEN_PREFIX or not payload or not signature:
            raise invalid
        expected = _b64(hmac.new(self._secret, payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, signature):
            raise invalid
        try:
            claims = json.loads(_unb64(payload))
            username, version, expires = str(claims["sub"]), int(claims["sv"]), int(claims["exp"])
        except (ValueError, KeyError, TypeError):
            raise invalid from None
        if expires <= self._clock():
            raise invalid
        self._reload()
        record = self._record(username)
        if record is None:
            raise invalid
        account = self._account(record)
        if not account.enabled or account.session_version != version:
            raise invalid
        return account, datetime.fromtimestamp(expires, UTC)

    # -- administration ------------------------------------------------------------------------
    def _check_revision(self, expected: int | None) -> None:
        if expected is not None and expected != int(self._document["revision"]):
            raise AccessControlError(
                "ACCESS_REVISION_CONFLICT",
                "permissions changed since you loaded them; reload and try again",
                409,
            )

    def set_role_features(
        self, role_features: dict[str, list[str]], *, expected_revision: int | None, actor: str
    ) -> dict[str, Any]:
        unknown_roles = set(role_features) - set(EDITABLE_ROLES)
        if unknown_roles:
            raise AccessControlError(
                "ROLE_NOT_EDITABLE", f"roles cannot be edited: {sorted(unknown_roles)}", 422
            )
        for features in role_features.values():
            unknown = set(features) - FEATURE_KEYS
            if unknown:
                raise AccessControlError(
                    "UNKNOWN_FEATURE", f"unknown features: {sorted(unknown)}", 422
                )
        self._reload()
        with self._lock:
            self._check_revision(expected_revision)
            for role, features in role_features.items():
                self._document["role_features"][role] = sorted(set(features))
            self._commit(actor)
        return self.snapshot()

    def update_account(
        self,
        username: str,
        *,
        role: str | None,
        enabled: bool | None,
        display_name: str | None,
        expected_revision: int | None,
        actor: str,
    ) -> dict[str, Any]:
        if role is not None and role not in ACCOUNT_ROLES:
            raise AccessControlError("UNKNOWN_ROLE", f"unknown role {role}", 422)
        self._reload()
        with self._lock:
            self._check_revision(expected_revision)
            record = self._record(username)
            if record is None:
                raise AccessControlError("ACCOUNT_NOT_FOUND", "account does not exist", 404)
            if username == actor and (
                (role is not None and role not in ADMIN_ROLES) or enabled is False
            ):
                raise AccessControlError(
                    "SELF_LOCKOUT", "you cannot remove your own administrator access", 422
                )
            next_role = role if role is not None else record["role"]
            next_enabled = enabled if enabled is not None else record.get("enabled", True)
            if record["role"] in ADMIN_ROLES and (next_role not in ADMIN_ROLES or not next_enabled):
                admins = [
                    item
                    for item in self._document["accounts"]
                    if item["role"] in ADMIN_ROLES
                    and item.get("enabled", True)
                    and item["username"] != username
                ]
                if not admins:
                    raise AccessControlError(
                        "LAST_ADMIN", "at least one enabled administrator must remain", 422
                    )
            if role is not None:
                record["role"] = role
            if enabled is not None:
                record["enabled"] = enabled
                if not enabled:
                    record["session_version"] = int(record.get("session_version", 1)) + 1
            if display_name is not None and display_name.strip():
                record["display_name"] = display_name.strip()[:80]
            record["updated_at"] = _now_iso()
            self._commit(actor)
        return self.snapshot()

    def set_password(self, username: str, password: str, *, actor: str) -> dict[str, Any]:
        if len(password) < MIN_PASSWORD_LENGTH:
            raise AccessControlError(
                "PASSWORD_TOO_SHORT",
                f"password must have at least {MIN_PASSWORD_LENGTH} characters",
                422,
            )
        self._reload()
        with self._lock:
            record = self._record(username)
            if record is None:
                raise AccessControlError("ACCOUNT_NOT_FOUND", "account does not exist", 404)
            record["password_hash"] = hash_password(password)
            record["session_version"] = int(record.get("session_version", 1)) + 1
            record["updated_at"] = _now_iso()
            self._commit(actor)
        return self.snapshot()


__all__ = [
    "MIN_PASSWORD_LENGTH",
    "AccessControlError",
    "AccessControlStore",
    "Account",
    "SessionToken",
    "account_record",
    "hash_password",
    "load_or_create_secret",
    "new_document",
    "verify_password",
    "write_document",
]
