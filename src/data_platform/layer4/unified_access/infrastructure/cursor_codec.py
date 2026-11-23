"""Authenticated stateless cursor codec with external key material."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Callable, Mapping
from dataclasses import asdict
from datetime import UTC, datetime

from ..domain.errors import InvariantViolation
from ..ports.cursor import CursorClaims, CursorContext


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class HmacCursorCodec:
    def __init__(
        self,
        keys: Mapping[str, bytes],
        current_key_id: str,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if current_key_id not in keys or any(len(value) < 32 for value in keys.values()):
            raise ValueError("cursor key ring is invalid")
        self._keys = dict(keys)
        self._current_key_id = current_key_id
        self._now = now

    def issue(self, claims: CursorClaims) -> str:
        if claims.key_id != self._current_key_id or claims.expires_at <= claims.issued_at:
            raise InvariantViolation("cursor claims are not issuable")
        payload = asdict(claims)
        payload["issued_at"] = claims.issued_at.astimezone(UTC).isoformat()
        payload["expires_at"] = claims.expires_at.astimezone(UTC).isoformat()
        encoded = _encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
        signature = hmac.new(self._keys[claims.key_id], encoded.encode(), hashlib.sha256).digest()
        return f"{encoded}.{_encode(signature)}"

    def verify(self, token: str, expected: CursorContext | None = None) -> CursorClaims:
        try:
            encoded, supplied = token.split(".", 1)
            payload = json.loads(_decode(encoded))
            key = self._keys[str(payload["key_id"])]
            expected_signature = hmac.new(key, encoded.encode(), hashlib.sha256).digest()
            if not hmac.compare_digest(expected_signature, _decode(supplied)):
                raise ValueError("signature")
            claims = CursorClaims(
                **{
                    **payload,
                    "issued_at": datetime.fromisoformat(payload["issued_at"]),
                    "expires_at": datetime.fromisoformat(payload["expires_at"]),
                }
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            raise InvariantViolation("cursor is invalid") from error
        if claims.expires_at.astimezone(UTC) <= self._now().astimezone(UTC):
            raise InvariantViolation("cursor is expired")
        if expected is not None and any(
            getattr(claims, field) != getattr(expected, field)
            for field in (
                "organization_id",
                "principal_id",
                "purpose",
                "policy_checksum",
                "request_hash",
                "snapshot_root",
            )
        ):
            raise InvariantViolation("cursor context does not match")
        return claims


__all__ = ["HmacCursorCodec"]
