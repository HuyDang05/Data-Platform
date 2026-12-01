"""Owner-local JSON record value (thesis reports, rule results, requirements)."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class JsonRecord:
    kind: str
    body: dict[str, Any] = field(default_factory=dict)
    state: str = "ACTIVE"


__all__ = ["JsonRecord"]
