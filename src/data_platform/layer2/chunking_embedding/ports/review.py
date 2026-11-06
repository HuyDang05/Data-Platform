"""M08 review intake/outcome boundary."""

from __future__ import annotations

from typing import Any, Protocol


class ReviewPort(Protocol):
    def submit(self, sealed_event: Any) -> str: ...
    def read_outcome(self, outcome_ref: str) -> Any: ...
    def record_applied_effect(self, effect_id: str, outcome_ref: str) -> bool: ...


__all__ = ["ReviewPort"]
