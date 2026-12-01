"""Opaque tamper-evident cursors bound to tenant, query and visibility.

A cursor carries the key of the last returned object (``object_identity``, ``object_version``):
the next page reads strictly after it (keyset pagination), so a deep page costs the same as the
first one instead of re-scanning every earlier row as an OFFSET would.
"""

import base64
import hmac
import json
from dataclasses import dataclass
from hashlib import sha256


@dataclass(frozen=True, slots=True)
class CursorPosition:
    organization_id: str
    query_fingerprint: str
    visibility_fingerprint: str
    after_identity: str
    after_version: int


class CursorCodec:
    def __init__(self, signing_key: bytes) -> None:
        if len(signing_key) < 32:
            raise ValueError("cursor signing key must contain at least 32 bytes")
        self._key = signing_key

    def encode(self, position: CursorPosition) -> str:
        body = json.dumps(
            {
                "organization_id": position.organization_id,
                "query": position.query_fingerprint,
                "visibility": position.visibility_fingerprint,
                "after": [position.after_identity, position.after_version],
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        signature = hmac.new(self._key, body, sha256).digest()
        return base64.urlsafe_b64encode(body + signature).decode().rstrip("=")

    def decode(
        self,
        cursor: str,
        *,
        organization_id: str,
        query_fingerprint: str,
        visibility_fingerprint: str,
    ) -> CursorPosition:
        try:
            padded = cursor + "=" * (-len(cursor) % 4)
            packed = base64.urlsafe_b64decode(padded.encode())
            body, supplied = packed[:-32], packed[-32:]
            expected = hmac.new(self._key, body, sha256).digest()
            if not hmac.compare_digest(supplied, expected):
                raise ValueError
            value = json.loads(body)
            identity, version = value["after"]
            if not isinstance(identity, str) or not identity or isinstance(version, bool):
                raise ValueError
            position = CursorPosition(
                str(value["organization_id"]),
                str(value["query"]),
                str(value["visibility"]),
                identity,
                int(version),
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            raise ValueError("L3-M01-CURSOR-INVALID") from error
        if position.after_version < 1 or (
            position.organization_id,
            position.query_fingerprint,
            position.visibility_fingerprint,
        ) != (organization_id, query_fingerprint, visibility_fingerprint):
            raise ValueError("L3-M01-CURSOR-INVALID")
        return position


__all__ = ["CursorCodec", "CursorPosition"]
