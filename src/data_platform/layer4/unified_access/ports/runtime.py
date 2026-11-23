"""Clock, cancellation, readiness, and checkpoint boundaries."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class RuntimePort(Protocol):
    def now(self) -> datetime: ...

    def monotonic(self) -> float: ...

    def cancelled(self) -> bool: ...


class ReadinessPort(Protocol):
    def dependency_ready(self, name: str) -> bool: ...

    def contract_version(self, name: str) -> str | None: ...

    def accepted_checkpoint(self, name: str) -> str | None: ...


__all__ = ["ReadinessPort", "RuntimePort"]
