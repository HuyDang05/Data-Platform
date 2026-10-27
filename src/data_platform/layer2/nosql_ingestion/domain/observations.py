"""Safe read and orchestration observations."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ReadObservation:
    organization_id: str
    batch_reference_id: UUID
    provider_version: str
    published_scope_digest: str
    observation_mode: str
    observation_boundary: str
    source_observed_at: datetime
    record_count: int
    raw_bson_bytes: int
    read_policy_version: str


@dataclass(frozen=True, slots=True)
class IngestionDecision:
    organization_id: str
    session_id: UUID
    decision: str
    reason_code: str | None
    correlation_id: UUID
    causation_id: UUID | None
    fencing_token: int
    source_binding_digest: str
    policy_version: str
    occurred_at: datetime


__all__ = ["IngestionDecision", "ReadObservation"]
