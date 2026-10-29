"""Bounded recovery and orphan-cleanup coordinators."""

from collections.abc import Callable, Iterable


class RecoveryScanner:
    def __init__(self, recover: Callable[[str, object], object]) -> None:
        self._recover = recover

    def run(self, sessions: Iterable[tuple[str, object]], *, limit: int = 100) -> int:
        if not 1 <= limit <= 200:
            raise ValueError("recovery claim limit is invalid")
        count = 0
        for organization_id, session_id in sessions:
            if count >= limit:
                break
            self._recover(organization_id, session_id)
            count += 1
        return count


class OrphanCleanupScanner:
    def __init__(self, delete: Callable[[str, str], bool]) -> None:
        self._delete = delete

    def run(self, candidates: Iterable[tuple[str, str]], *, limit: int = 100) -> int:
        if not 1 <= limit <= 200:
            raise ValueError("orphan claim limit is invalid")
        removed = 0
        for organization_id, content_key in candidates:
            if removed >= limit:
                break
            removed += int(self._delete(organization_id, content_key))
        return removed


__all__ = ["OrphanCleanupScanner", "RecoveryScanner"]
