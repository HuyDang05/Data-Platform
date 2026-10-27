"""Bounded recovery and orphan-cleanup scanners through M03-owned ports."""

from typing import Protocol
from uuid import UUID


class RecoveryCandidates(Protocol):
    def stale_sessions(self, limit: int) -> tuple[tuple[str, UUID], ...]: ...
    def unreferenced_staging(self, limit: int) -> tuple[tuple[str, str], ...]: ...
    def enqueue_recovery(self, organization_id: str, session_id: UUID) -> None: ...
    def delete_staging(self, organization_id: str, content_key: str) -> bool: ...


class RecoveryScanner:
    def __init__(self, candidates: RecoveryCandidates) -> None:
        self._candidates = candidates

    def recover(self, *, limit: int = 100) -> int:
        if not 1 <= limit <= 100:
            raise ValueError("recovery scan is bounded at 100")
        sessions = self._candidates.stale_sessions(limit)
        for organization_id, session_id in sessions:
            self._candidates.enqueue_recovery(organization_id, session_id)
        return len(sessions)

    def cleanup(self, *, limit: int = 100) -> int:
        if not 1 <= limit <= 100:
            raise ValueError("cleanup scan is bounded at 100")
        deleted = 0
        for organization_id, content_key in self._candidates.unreferenced_staging(limit):
            deleted += self._candidates.delete_staging(organization_id, content_key)
        return deleted


__all__ = ["RecoveryCandidates", "RecoveryScanner"]
