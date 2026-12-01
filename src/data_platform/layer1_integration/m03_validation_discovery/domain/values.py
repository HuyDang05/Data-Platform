"""Closed states and immutable execution snapshots for L1-M03."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from .errors import BudgetExceeded, SnapshotMismatch


class RunState(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class ChangeType(StrEnum):
    INITIAL = "INITIAL"
    NO_CHANGE = "NO_CHANGE"
    CONFIG_ONLY = "CONFIG_ONLY"
    NON_BREAKING = "NON_BREAKING"
    BREAKING = "BREAKING"


class ObservedHealth(StrEnum):
    UNKNOWN = "UNKNOWN"
    CHECKING = "CHECKING"
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNREACHABLE = "UNREACHABLE"
    AUTH_FAILED = "AUTH_FAILED"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    TLS_FAILED = "TLS_FAILED"
    MISCONFIGURED = "MISCONFIGURED"
    RATE_LIMITED = "RATE_LIMITED"


@dataclass(frozen=True, slots=True)
class AdapterSnapshot:
    key: str
    version: str
    checksum: str
    connector_key: str | None = None


@dataclass(frozen=True, slots=True)
class ExecutionBudget:
    max_attempts: int = 3
    max_pages: int = 10_000
    max_items: int = 1_000_000
    max_bytes: int = 1_073_741_824
    deadline_seconds: int = 900

    def __post_init__(self) -> None:
        limits = (
            self.max_attempts,
            self.max_pages,
            self.max_items,
            self.max_bytes,
            self.deadline_seconds,
        )
        if min(limits) <= 0:
            raise BudgetExceeded("all execution budgets must be positive")


@dataclass(frozen=True, slots=True)
class RunSnapshot:
    organization_id: str
    source_id: UUID
    config_version_id: UUID
    config_hash: str
    adapter: AdapterSnapshot
    policy_version: str
    budget: ExecutionBudget
    queued_at: datetime

    @property
    def connector_key(self) -> str:
        """Connector identity retained with new snapshots; derive only for legacy rows."""
        if self.adapter.connector_key:
            return self.adapter.connector_key
        legacy = {
            "mongodb-metadata": "mongodb",
            "google-drive-metadata": "google-drive",
            "postgresql": "postgresql",
        }
        return legacy.get(self.adapter.key, self.adapter.key)

    @property
    def deadline(self) -> datetime:
        return self.queued_at + timedelta(seconds=self.budget.deadline_seconds)

    def require_same(self, other: RunSnapshot) -> None:
        if self != other:
            raise SnapshotMismatch("run snapshot changed")
