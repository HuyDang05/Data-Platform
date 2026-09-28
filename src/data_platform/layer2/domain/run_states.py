"""Layer 2 intake and run states. F008 must not enter RUNNING."""

from __future__ import annotations

from enum import StrEnum


class InboxStatus(StrEnum):
    RECEIVED = "RECEIVED"
    ACCEPTED = "ACCEPTED"
    DEDUPLICATED = "DEDUPLICATED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


class ProcessingRunStatus(StrEnum):
    RECEIVED = "RECEIVED"
    VALIDATING = "VALIDATING"
    PLANNED = "PLANNED"
    QUEUED = "QUEUED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class StepRunStatus(StrEnum):
    PLANNED = "PLANNED"
    QUEUED = "QUEUED"


F008_FORBIDDEN_RUN_STATUS = frozenset({"RUNNING"})


def assert_f008_run_status(status: str) -> None:
    if status in F008_FORBIDDEN_RUN_STATUS:
        raise ValueError("F008 must not transition ProcessingRun to RUNNING")
    ProcessingRunStatus(status)
