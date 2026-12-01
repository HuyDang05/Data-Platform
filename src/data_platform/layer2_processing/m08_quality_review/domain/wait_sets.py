"""Typed blocker sets avoid evaluator self-deadlock."""

from dataclasses import dataclass, replace
from enum import StrEnum


class WaitStatus(StrEnum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True, slots=True)
class WaitSet:
    wait_set_id: str
    version: int
    human_blockers: frozenset[str]
    owner_effect_blockers: frozenset[str]
    quality_blockers: frozenset[str]
    status: WaitStatus = WaitStatus.OPEN

    @property
    def reevaluation_ready(self) -> bool:
        return (
            not self.human_blockers
            and not self.owner_effect_blockers
            and bool(self.quality_blockers)
        )

    def close(self, blocker_kind: str, blocker_id: str) -> "WaitSet":
        human, owner, quality = (
            self.human_blockers,
            self.owner_effect_blockers,
            self.quality_blockers,
        )
        if blocker_kind == "HUMAN":
            human = human - {blocker_id}
        elif blocker_kind == "OWNER":
            owner = owner - {blocker_id}
        elif blocker_kind == "QUALITY":
            quality = quality - {blocker_id}
        else:
            raise ValueError("unknown blocker kind")
        state = WaitStatus.RESOLVED if not human and not owner and not quality else WaitStatus.OPEN
        return replace(
            self,
            human_blockers=human,
            owner_effect_blockers=owner,
            quality_blockers=quality,
            status=state,
            version=self.version + 1,
        )


__all__ = ["WaitSet", "WaitStatus"]
