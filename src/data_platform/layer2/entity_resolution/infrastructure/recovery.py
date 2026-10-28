from dataclasses import dataclass
from typing import Protocol


class SessionIdentity(Protocol):
    session_id: str


@dataclass(frozen=True, slots=True)
class RecoveryClaim:
    session_id: str
    checkpoint_kind: str
    next_ordinal: int


def claim_stale_sessions(
    sessions: tuple[SessionIdentity, ...], limit: int
) -> tuple[SessionIdentity, ...]:
    return tuple(sorted(sessions, key=lambda item: str(item.session_id)))[:limit]
