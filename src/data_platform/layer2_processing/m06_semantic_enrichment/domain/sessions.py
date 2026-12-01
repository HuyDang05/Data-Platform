"""Generation-bound semantic sessions, work units and seal guards."""

from dataclasses import dataclass, replace
from enum import StrEnum

from .errors import SemanticDomainError, SemanticErrorCode
from .identifiers import SessionIdentity, WorkIdentity


class SessionState(StrEnum):
    NEW = "NEW"
    RUNNING = "RUNNING"
    WAITING_REVIEW = "WAITING_REVIEW"
    SEALED = "SEALED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class WorkState(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    VALIDATED = "VALIDATED"
    COMMITTED = "COMMITTED"
    WAITING_REVIEW = "WAITING_REVIEW"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    FAILED_TERMINAL = "FAILED_TERMINAL"
    CANCELLED = "CANCELLED"


TERMINAL_WORK_STATES = {
    WorkState.COMMITTED,
    WorkState.WAITING_REVIEW,
    WorkState.FAILED_TERMINAL,
    WorkState.CANCELLED,
}


@dataclass(frozen=True, slots=True)
class WorkUnit:
    identity: WorkIdentity
    state: WorkState = WorkState.PENDING
    fence_token: int = 1
    revision: int = 0
    output_root: str | None = None


@dataclass(frozen=True, slots=True)
class SemanticSession:
    identity: SessionIdentity
    input_root: str
    context_root: str
    policy_root: str
    schema_root: str
    profile_digest: str | None
    fence_token: int
    state: SessionState = SessionState.NEW
    revision: int = 0
    batch_root: str | None = None

    def __post_init__(self) -> None:
        roots = (self.input_root, self.context_root, self.policy_root, self.schema_root)
        if any(len(value) != 64 for value in roots):
            raise ValueError("session roots must be SHA-256")
        if self.profile_digest is not None and len(self.profile_digest) != 64:
            raise ValueError("profile digest must be SHA-256")
        if self.fence_token < 1:
            raise ValueError("fence token must be positive")


def start(session: SemanticSession, *, fence_token: int) -> SemanticSession:
    if fence_token != session.fence_token:
        raise SemanticDomainError(SemanticErrorCode.STALE_FENCE)
    if session.state == SessionState.RUNNING:
        return session
    if session.state != SessionState.NEW:
        raise SemanticDomainError(SemanticErrorCode.INVALID_TRANSITION)
    return replace(session, state=SessionState.RUNNING, revision=session.revision + 1)


def advance_work(
    work: WorkUnit, target: WorkState, *, fence_token: int, output_root: str | None = None
) -> WorkUnit:
    if fence_token != work.fence_token:
        raise SemanticDomainError(SemanticErrorCode.STALE_FENCE)
    allowed = {
        WorkState.PENDING: {WorkState.RUNNING, WorkState.CANCELLED},
        WorkState.RUNNING: {
            WorkState.VALIDATED,
            WorkState.FAILED_RETRYABLE,
            WorkState.FAILED_TERMINAL,
            WorkState.CANCELLED,
        },
        WorkState.FAILED_RETRYABLE: {WorkState.RUNNING, WorkState.CANCELLED},
        WorkState.VALIDATED: {
            WorkState.COMMITTED,
            WorkState.WAITING_REVIEW,
            WorkState.FAILED_TERMINAL,
        },
    }
    if target not in allowed.get(work.state, set()):
        raise SemanticDomainError(SemanticErrorCode.INVALID_TRANSITION)
    if target == WorkState.COMMITTED and (output_root is None or len(output_root) != 64):
        raise ValueError("committed work requires an exact output root")
    return replace(
        work,
        state=target,
        output_root=output_root,
        revision=work.revision + 1,
    )


def seal(
    session: SemanticSession,
    work_units: tuple[WorkUnit, ...],
    *,
    batch_root: str,
    fence_token: int,
) -> SemanticSession:
    if session.state == SessionState.SEALED and session.batch_root == batch_root:
        return session
    if fence_token != session.fence_token:
        raise SemanticDomainError(SemanticErrorCode.STALE_FENCE)
    if session.state not in {SessionState.RUNNING, SessionState.WAITING_REVIEW}:
        raise SemanticDomainError(SemanticErrorCode.INVALID_TRANSITION)
    if not work_units or any(item.state not in TERMINAL_WORK_STATES for item in work_units):
        raise ValueError("all work units must be terminal before sealing")
    if len(batch_root) != 64:
        raise ValueError("batch root must be SHA-256")
    return replace(
        session,
        state=SessionState.SEALED,
        batch_root=batch_root,
        revision=session.revision + 1,
    )


__all__ = [
    "TERMINAL_WORK_STATES",
    "SemanticSession",
    "SessionState",
    "WorkState",
    "WorkUnit",
    "advance_work",
    "seal",
    "start",
]
