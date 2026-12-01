"""Monotonic durable checkpoint chains."""

from dataclasses import dataclass

from .canonicalization import digest

_ORDER = {"WORK_MANIFEST": 0, "CANDIDATE": 1, "DECISION": 2, "TRANSITION": 3, "TERMINAL": 4}


@dataclass(frozen=True, slots=True)
class Checkpoint:
    kind: str
    revision: int
    next_ordinal: int | None
    last_receipt_id: str | None
    predecessor_checksum: str | None
    checksum: str


def advance(
    previous: Checkpoint | None, kind: str, next_ordinal: int | None, receipt_id: str | None
) -> Checkpoint:
    if kind not in _ORDER or (previous and _ORDER[kind] < _ORDER[previous.kind]):
        raise ValueError("checkpoint regression")
    if (
        previous
        and next_ordinal is not None
        and previous.next_ordinal is not None
        and next_ordinal < previous.next_ordinal
    ):
        raise ValueError("ordinal regression")
    revision = 0 if previous is None else previous.revision + 1
    predecessor = None if previous is None else previous.checksum
    checksum = digest("checkpoint", [kind, revision, next_ordinal, receipt_id, predecessor])
    return Checkpoint(kind, revision, next_ordinal, receipt_id, predecessor, checksum)


__all__ = ["Checkpoint", "advance"]
