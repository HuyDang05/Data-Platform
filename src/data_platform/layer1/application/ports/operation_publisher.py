"""Reference-only operation publication boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from data_platform.layer1.domain.operation import OperationRun


@dataclass(frozen=True, slots=True)
class DispatchOutcome:
    confirmed: bool
    attempts: int


class OperationPublisher(Protocol):
    def publish(self, run: OperationRun) -> DispatchOutcome: ...
