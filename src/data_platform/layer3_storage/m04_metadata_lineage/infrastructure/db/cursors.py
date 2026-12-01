import base64
import hashlib
import hmac
import json
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CursorPayload:
    organization_id: str
    kind: str
    position: str


class SignedCursorCodec:
    def __init__(self, secret: bytes) -> None:
        if len(secret) < 32:
            raise ValueError("CURSOR_SECRET_TOO_SHORT")
        self._secret = secret

    def encode(self, payload: CursorPayload) -> str:
        body = json.dumps(
            {
                "organization_id": payload.organization_id,
                "kind": payload.kind,
                "position": payload.position,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        signature = hmac.new(self._secret, body, hashlib.sha256).digest()
        return base64.urlsafe_b64encode(body + signature).decode()

    def decode(self, token: str, organization_id: str, kind: str) -> CursorPayload:
        try:
            raw = base64.urlsafe_b64decode(token.encode())
            body, signature = raw[:-32], raw[-32:]
            if not hmac.compare_digest(
                signature, hmac.new(self._secret, body, hashlib.sha256).digest()
            ):
                raise ValueError
            payload = CursorPayload(**json.loads(body))
        except Exception as error:
            raise ValueError("INVALID_SIGNED_CURSOR") from error
        if (payload.organization_id, payload.kind) != (organization_id, kind):
            raise ValueError("CURSOR_BINDING_MISMATCH")
        return payload


__all__ = ["CursorPayload", "SignedCursorCodec"]
