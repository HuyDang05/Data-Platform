"""Frozen work sessions and bounded impact sets."""

from dataclasses import dataclass, replace
from enum import StrEnum

from .canonicalization import digest
from .errors import EntityResolutionError, ErrorCode


class SessionState(StrEnum):
    CREATED = "CREATED"
    FROZEN = "FROZEN"
    RUNNING = "RUNNING"
    SEALED = "SEALED"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class ResolutionSession:
    session_id: str
    organization_id: str
    effect_key: str
    input_root: str
    policy_root: str
    state: SessionState = SessionState.CREATED
    manifest_root: str | None = None
    revision: int = 0


def freeze(
    session: ResolutionSession,
    members: tuple[str, ...],
    impact_edges: tuple[str, ...],
    *,
    max_members: int = 1000,
    max_edges: int = 10000,
) -> ResolutionSession:
    if len(members) > max_members or len(impact_edges) > max_edges:
        raise EntityResolutionError(ErrorCode.BOUNDED_WORK_EXCEEDED)
    root = digest(
        "work-manifest",
        [
            session.input_root,
            session.policy_root,
            tuple(sorted(members)),
            tuple(sorted(impact_edges)),
        ],
    )
    if session.manifest_root == root:
        return session
    return replace(
        session, state=SessionState.FROZEN, manifest_root=root, revision=session.revision + 1
    )


__all__ = ["ResolutionSession", "SessionState", "freeze"]
