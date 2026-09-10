"""Application-owned health probe port."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

HealthProbeStatus = Literal["up", "down", "compatible", "incompatible", "unknown"]


@dataclass(frozen=True, slots=True)
class HealthProbeResult:
    """Sanitized outcome from one bounded dependency probe."""

    status: HealthProbeStatus
    duration_ms: int
    error_code: str | None = None

    def __post_init__(self) -> None:
        if not 0 <= self.duration_ms <= 5000:
            raise ValueError("health probe duration must be between 0 and 5000 milliseconds")
        if self.error_code is not None and not self.error_code.isupper():
            raise ValueError("health probe error code must be uppercase")


class HealthProbe(Protocol):
    """A bounded check implemented by an infrastructure adapter."""

    def check(self) -> HealthProbeResult:
        """Observe one dependency without exposing its connection details."""
        ...
