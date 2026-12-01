from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum


class JobState(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIAL_FAILED = "PARTIAL_FAILED"
    FAILED_INTEGRITY = "FAILED_INTEGRITY"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    SUPERSEDED_BEFORE_SYNC = "SUPERSEDED_BEFORE_SYNC"
    REVOKED = "REVOKED"


class EntryState(StrEnum):
    PENDING = "PENDING"
    FETCHED = "FETCHED"
    VERIFIED = "VERIFIED"
    INDEXED = "INDEXED"
    FAILED_INTEGRITY = "FAILED_INTEGRITY"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    OMITTED = "OMITTED"


_TRANSITIONS = {
    JobState.PENDING: {JobState.RUNNING, JobState.REVOKED, JobState.SUPERSEDED_BEFORE_SYNC},
    JobState.RUNNING: {
        JobState.COMPLETED,
        JobState.PARTIAL_FAILED,
        JobState.FAILED_INTEGRITY,
        JobState.FAILED_RETRYABLE,
        JobState.REVOKED,
        JobState.SUPERSEDED_BEFORE_SYNC,
    },
    JobState.FAILED_RETRYABLE: {JobState.PENDING, JobState.REVOKED},
}


@dataclass(frozen=True, slots=True)
class Job:
    job_id: str
    organization_id: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    state: JobState
    attempt: int
    updated_at: datetime | None = None

    @classmethod
    def new(
        cls, job_id: str, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> "Job":
        return cls(job_id, organization_id, manifest_id, version, checksum, JobState.PENDING, 0)

    def transition(self, state: JobState, at: datetime) -> "Job":
        if state not in _TRANSITIONS.get(self.state, set()):
            raise ValueError("ILLEGAL_JOB_TRANSITION")
        attempt = self.attempt + (
            1 if self.state == JobState.FAILED_RETRYABLE and state == JobState.PENDING else 0
        )
        return replace(self, state=state, attempt=attempt, updated_at=at)


def deterministic_job_key(
    organization_id: str, manifest_id: str, version: int, checksum: str
) -> str:
    from .manifests import canonical_hash

    return canonical_hash("L3-M04-JOB-V1", (organization_id, manifest_id, version, checksum))


__all__ = ["EntryState", "Job", "JobState", "deterministic_job_key"]
