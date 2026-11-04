from collections import defaultdict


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

    def lookup(self, organization_id: str, digest_key: str, limit: int) -> tuple[str, ...]:
        return tuple(sorted(self.blocks[(organization_id, digest_key)]))[:limit]

    def impacted(self, organization_id: str, member_id: str, limit: int) -> tuple[str, ...]:
        members: set[str] = set()
        for key in self.reverse[(organization_id, member_id)]:
            members.update(self.blocks[(organization_id, key)])
        return tuple(sorted(members - {member_id}))[:limit]

    def supersede(self, organization_id: str, member_id: str) -> None:
        for key in tuple(self.reverse.pop((organization_id, member_id), set())):
            self.blocks[(organization_id, key)].discard(member_id)
