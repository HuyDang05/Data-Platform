"""Clock, ID and sealed policy ports."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from data_platform.layer2.database_api_mcp_ingestion.domain import IngestionPolicy


class Clock(Protocol):
    def now(self) -> datetime: ...


class IdGenerator(Protocol):
    def new(self) -> UUID: ...


class IngestionPolicyResolver(Protocol):
    def resolve(self, policy_id: str, policy_version: str) -> IngestionPolicy: ...


__all__ = ["Clock", "IdGenerator", "IngestionPolicyResolver"]
