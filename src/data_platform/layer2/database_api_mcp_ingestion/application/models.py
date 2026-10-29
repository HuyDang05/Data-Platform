"""Identity/reference-only application models."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from data_platform.layer2.database_api_mcp_ingestion.domain import SourceBinding


@dataclass(frozen=True, slots=True)
class AcceptedCommand:
    organization_id: str
    command_id: UUID
    session_id: UUID
    run_id: UUID
    step_run_id: UUID
    snapshot_id: UUID
    semantic_effect_key: str
    fencing_token: int
    deadline_at: datetime
    source_binding: SourceBinding
    policy_id: str
    policy_version: str


@dataclass(frozen=True, slots=True)
class IntakeResult:
    session_id: UUID
    duplicate: bool
    delivery_count: int


@dataclass(frozen=True, slots=True)
class IngestionResult:
    session_id: UUID
    batch_reference_id: UUID
    checkpoint_reference_id: UUID
    artifact_id: UUID
    duplicate: bool
    terminal: bool


__all__ = ["AcceptedCommand", "IngestionResult", "IntakeResult"]
