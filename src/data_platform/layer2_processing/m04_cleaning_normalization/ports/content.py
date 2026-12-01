"""Content-addressed staging and sealed-object port."""

from contextlib import AbstractContextManager
from typing import BinaryIO, Protocol


class NormalizationContentStore(Protocol):
    def stage(self, organization_id: str, payload: bytes) -> tuple[str, str, int]: ...
    def seal(self, organization_id: str, staging_key: str, checksum: str) -> str: ...
    def open(self, organization_id: str, content_key: str) -> AbstractContextManager[BinaryIO]: ...
    def discard(self, organization_id: str, staging_key: str) -> None: ...


__all__ = ["NormalizationContentStore"]
