from collections.abc import Mapping
from typing import Protocol


class SafeAudit(Protocol):
    def record(self, event_code: str, fields: Mapping[str, str | int | bool]) -> None: ...
