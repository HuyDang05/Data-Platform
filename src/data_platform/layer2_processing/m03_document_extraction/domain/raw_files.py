"""Raw-file materialization receipts and contiguous range integrity."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace


@dataclass(frozen=True, slots=True)
class RawFileReceipt:
    immutable_binding_digest: str
    expected_size: int
    next_offset: int = 0
    range_checksums: tuple[str, ...] = ()
    sealed_sha256: str | None = None

    def __post_init__(self) -> None:
        if self.expected_size < 1 or not 0 <= self.next_offset <= self.expected_size:
            raise ValueError("invalid raw-file size or offset")
        if self.sealed_sha256 is not None and self.next_offset != self.expected_size:
            raise ValueError("raw file is sealed only at exact expected size")

    @property
    def sealed(self) -> bool:
        return self.sealed_sha256 is not None

    def append(self, start: int, content: bytes, checksum_sha256: str) -> RawFileReceipt:
        if self.sealed or start != self.next_offset or not content:
            raise ValueError("raw ranges must be non-empty, contiguous and unsealed")
        if self.next_offset + len(content) > self.expected_size:
            raise ValueError("raw range exceeds attested file size")
        if hashlib.sha256(content).hexdigest() != checksum_sha256:
            raise ValueError("raw range checksum mismatch")
        return replace(
            self,
            next_offset=self.next_offset + len(content),
            range_checksums=(*self.range_checksums, checksum_sha256),
        )

    def seal(self, body: bytes) -> RawFileReceipt:
        if self.next_offset != self.expected_size or len(body) != self.expected_size:
            raise ValueError("cannot seal incomplete raw file")
        return replace(self, sealed_sha256=hashlib.sha256(body).hexdigest())


__all__ = ["RawFileReceipt"]
