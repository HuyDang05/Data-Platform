from collections import defaultdict
from collections.abc import Iterable


class LocalBlockingIndex:
    def __init__(self) -> None:
        self.blocks: dict[tuple[str, str], set[str]] = defaultdict(set)
        self.reverse: dict[tuple[str, str], set[str]] = defaultdict(set)

    def add(
        self,
        organization_id: str,
        digest_key: str,
        member_id: str,
        **_: object,
    ) -> None:
        self.blocks[(organization_id, digest_key)].add(member_id)
        self.reverse[(organization_id, member_id)].add(digest_key)

    def add_many(
        self, organization_id: str, entries: Iterable[tuple[str, str, str, str, str]]
    ) -> None:
        """Add ``(digest_key, member_id, block_code, block_version, evidence_root)`` rows."""
        for digest_key, member_id, *_rest in entries:
            self.add(organization_id, digest_key, member_id)

    def lookup(self, organization_id: str, digest_key: str, limit: int) -> tuple[str, ...]:
        return tuple(sorted(self.blocks[(organization_id, digest_key)]))[:limit]

    def lookup_many(
        self, organization_id: str, digest_keys: Iterable[str], limit: int
    ) -> dict[str, tuple[str, ...]]:
        return {key: self.lookup(organization_id, key, limit) for key in set(digest_keys)}

    def impacted(self, organization_id: str, member_id: str, limit: int) -> tuple[str, ...]:
        members: set[str] = set()
        for key in self.reverse[(organization_id, member_id)]:
            members.update(self.blocks[(organization_id, key)])
        return tuple(sorted(members - {member_id}))[:limit]

    def supersede(self, organization_id: str, member_id: str) -> None:
        for key in tuple(self.reverse.pop((organization_id, member_id), set())):
            self.blocks[(organization_id, key)].discard(member_id)

    def supersede_many(self, organization_id: str, member_ids: Iterable[str]) -> None:
        for member_id in member_ids:
            self.supersede(organization_id, member_id)
