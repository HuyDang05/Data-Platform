"""Protected semantic payload storage."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ProtectedContent:
    organization_id: str
    content_ref: str
    checksum: str
    encryption_key_ref: str


class ProtectedContentPort(Protocol):
    def stage(
        self,
        organization_id: str,
        content: bytes,
        *,
        content_checksum: str,
        encryption_key_ref: str,
    ) -> ProtectedContent: ...

    def read(self, value: ProtectedContent) -> bytes: ...
    def delete_reference(self, value: ProtectedContent) -> None: ...


__all__ = ["ProtectedContent", "ProtectedContentPort"]
