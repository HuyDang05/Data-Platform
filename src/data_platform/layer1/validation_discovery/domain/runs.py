"""Validation and discovery run state machines."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from .errors import InvalidTransition
from .values import RunSnapshot, RunState

TERMINAL_STATES = frozenset(
    {RunState.SUCCEEDED, RunState.FAILED, RunState.CANCELLED, RunState.EXPIRED}
)


@dataclass(frozen=True, slots=True)
class LeaseClaim:
    owner: str
    attempt: int
    claimed_at: datetime
    expires_at: datetime

    def active_at(self, now: datetime) -> bool:
        return now < self.expires_at


@dataclass(frozen=True, slots=True)
class RunAggregate:
    run_id: UUID
    snapshot: RunSnapshot
    state: RunState = RunState.QUEUED
    attempt: int = 0
    lease: LeaseClaim | None = None
    terminal_code: str | None = None
    completed_at: datetime | None = None

    @property
    def terminal(self) -> bool:
        return self.state in TERMINAL_STATES

    @property
    def active(self) -> bool:
        return not self.terminal and self.state is not RunState.PARTIAL

    def claim(self, *, owner: str, now: datetime, expires_at: datetime) -> RunAggregate:
        if self.terminal or self.state is RunState.PARTIAL:
            raise InvalidTransition("only queued/running work can be claimed")
        if self.lease is not None and self.lease.active_at(now) and self.lease.owner != owner:
            raise InvalidTransition("worker lease is already active")
        expired = self.lease is None or not self.lease.active_at(now)
        attempt = self.attempt + 1 if expired else self.attempt
        claim = LeaseClaim(owner, max(1, attempt), now, expires_at)
        return replace(self, state=RunState.RUNNING, attempt=claim.attempt, lease=claim)

    def finish(self, state: RunState, *, now: datetime, code: str | None = None) -> RunAggregate:
        if self.terminal:
            return self
        allowed = TERMINAL_STATES | {RunState.PARTIAL}
        if state not in allowed or self.state not in {RunState.QUEUED, RunState.RUNNING}:
            raise InvalidTransition(f"cannot finish {self.state} as {state}")
        return replace(self, state=state, lease=None, terminal_code=code, completed_at=now)

    def resume_partial(self, *, snapshot: RunSnapshot) -> RunAggregate:
        if self.state is not RunState.PARTIAL:
            raise InvalidTransition("only a partial discovery run may resume")
        self.snapshot.require_same(snapshot)
        return replace(self, state=RunState.QUEUED, lease=None, completed_at=None)


def permits_active_run(existing: RunAggregate | None) -> bool:
    """Return whether a config may create another run."""
    return existing is None or not existing.active
