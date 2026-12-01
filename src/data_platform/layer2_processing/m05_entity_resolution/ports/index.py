from collections.abc import Iterable
from typing import Protocol


class BlockingIndex(Protocol):
    def add(
        self,
        organization_id: str,
        digest_key: str,
        member_id: str,
        *,
        block_code: str = "DEFAULT",
        block_version: str = "1.0",
        evidence_root: str | None = None,
    ) -> None: ...
    def lookup(self, organization_id: str, digest_key: str, limit: int) -> tuple[str, ...]: ...
    def impacted(self, organization_id: str, member_id: str, limit: int) -> tuple[str, ...]: ...
    def supersede(self, organization_id: str, member_id: str) -> None: ...
    # Page-level batch operations (one round trip per page, not per member).
    def add_many(
        self, organization_id: str, entries: Iterable[tuple[str, str, str, str, str]]
    ) -> None: ...
    def lookup_many(
        self, organization_id: str, digest_keys: Iterable[str], limit: int
    ) -> dict[str, tuple[str, ...]]: ...
    def supersede_many(self, organization_id: str, member_ids: Iterable[str]) -> None: ...
