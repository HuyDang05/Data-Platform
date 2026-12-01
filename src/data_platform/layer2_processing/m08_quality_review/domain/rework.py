"""Root-lineage rework accounting."""

from dataclasses import dataclass, replace

from .errors import ReworkLimitError


@dataclass(frozen=True, slots=True)
class ReworkLineage:
    root_target_id: str
    content_cycles: int = 0

    def consume(self, action: str, content_changed: bool) -> "ReworkLineage":
        consumes = action == "REWORK" or (action == "EDIT" and content_changed)
        if not consumes:
            return self
        if self.content_cycles >= 2:
            raise ReworkLimitError("manual escalation required")
        return replace(self, content_cycles=self.content_cycles + 1)


__all__ = ["ReworkLineage"]
