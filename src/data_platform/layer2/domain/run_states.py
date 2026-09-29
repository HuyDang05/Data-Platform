"""Layer 2 intake and structured-processing states."""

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
    RUNNING = "RUNNING"
    RETRYING = "RETRYING"
    PARTIAL = "PARTIAL"
    READY_FOR_ENTITY_RESOLUTION = "READY_FOR_ENTITY_RESOLUTION"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"


class StepRunStatus(StrEnum):
    PLANNED = "PLANNED"
    QUEUED = "QUEUED"
    PREFLIGHT = "PREFLIGHT"
    RUNNING = "RUNNING"
    CHECKPOINTED = "CHECKPOINTED"
    RETRYING = "RETRYING"
    SUCCEEDED = "SUCCEEDED"
    SUCCEEDED_WITH_WARNINGS = "SUCCEEDED_WITH_WARNINGS"
    PARTIAL = "PARTIAL"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ProcessingPhase(StrEnum):
    PREFLIGHT = "PREFLIGHT"
    EXTRACTING = "EXTRACTING"
    NORMALIZING = "NORMALIZING"
    QUALITY_VALIDATION = "QUALITY_VALIDATION"
    STAGING = "STAGING"
    COMPLETE = "COMPLETE"


class DatasetDisposition(StrEnum):
    PASS = "PASS"  # noqa: S105
    PASS_WITH_WARNINGS = "PASS_WITH_WARNINGS"  # noqa: S105
    FAIL = "FAIL"


F008_FORBIDDEN_RUN_STATUS = frozenset({"RUNNING"})
F009_FORBIDDEN_RUN_STATUS = frozenset({"SUCCEEDED"})


def assert_f008_run_status(status: str) -> None:
    if status in F008_FORBIDDEN_RUN_STATUS:
        raise ValueError("F008 must not transition ProcessingRun to RUNNING")
    ProcessingRunStatus(status)


def assert_f009_run_status(status: str) -> None:
    if status in F009_FORBIDDEN_RUN_STATUS:
        raise ValueError("F009 must not transition ProcessingRun to SUCCEEDED")
    ProcessingRunStatus(status)
