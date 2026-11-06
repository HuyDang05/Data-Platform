"""Clock, identity and lease runtime ports."""

from datetime import datetime
from typing import Protocol


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class IdPort(Protocol):
    def new_id(self) -> str: ...


class LeasePort(Protocol):
    def is_current(self, organization_id: str, session_id: str, fence_token: int) -> bool: ...


__all__ = ["ClockPort", "IdPort", "LeasePort"]
