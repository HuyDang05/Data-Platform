"""Clock, IDs, policy, deadline and bounded execution ports."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from data_platform.layer2_processing.m03_document_extraction.domain import ExtractionPolicy


class Clock(Protocol):
    def now(self) -> datetime: ...


class IdGenerator(Protocol):
    def new(self) -> UUID: ...


class PolicyResolver(Protocol):
    def resolve(self, policy_id: str, policy_version: str) -> ExtractionPolicy: ...


class DeadlineGuard(Protocol):
    def require_time(self, deadline: datetime) -> None: ...


__all__ = ["Clock", "DeadlineGuard", "IdGenerator", "PolicyResolver"]
