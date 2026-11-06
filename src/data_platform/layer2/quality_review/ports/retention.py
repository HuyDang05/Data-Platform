from typing import Protocol


class RetentionGraphPort(Protocol):
    def is_referenced(self, organization_id: str, reference_id: str) -> bool: ...
    def apply_lifecycle(self, organization_id: str, reference_id: str, action: str) -> None: ...


__all__ = ["RetentionGraphPort"]
