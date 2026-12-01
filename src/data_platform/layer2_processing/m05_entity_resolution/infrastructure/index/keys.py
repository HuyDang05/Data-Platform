"""Production tenant-isolated HMAC key derivation for low-entropy block values."""

import hashlib
import hmac


class OrganizationBlockKeyProvider:
    def __init__(self, root_key: bytes, key_version: str) -> None:
        if len(root_key) < 32:
            raise ValueError("L2-M05-BLOCK-ROOT-KEY-TOO-SHORT")
        self._root_key, self.key_version = bytes(root_key), key_version

    def __call__(self, organization_id: str) -> bytes:
        return hmac.new(
            self._root_key,
            f"L2-M05-BLOCK-KEY\0{self.key_version}\0{organization_id}".encode(),
            hashlib.sha256,
        ).digest()


__all__ = ["OrganizationBlockKeyProvider"]
