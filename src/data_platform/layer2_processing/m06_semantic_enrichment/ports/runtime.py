"""Clock, identity and lease runtime ports."""

from datetime import datetime
from typing import Protocol


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class IdPort(Protocol):
    def new_id(self) -> str: ...


__all__ = ["ClockPort", "IdPort"]
