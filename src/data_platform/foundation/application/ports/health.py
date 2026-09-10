"""Application-owned health probe port."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class HealthProbeResult:
    """Sanitized outcome from one bounded dependency probe."""

    status: Literal["pass", "fail"]
    duration_ms: float
    error_code: str | None = None


class HealthProbe(Protocol):
    """A bounded check implemented by an infrastructure adapter."""

    def check(self) -> HealthProbeResult:
        """Observe one dependency without exposing its connection details."""
        ...
