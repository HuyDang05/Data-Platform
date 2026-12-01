from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class Fence(Protocol):
    def validate(self, organization_id: str, step_run_id: str, fencing_token: int) -> bool: ...


class Deadline(Protocol):
    def expired(self) -> bool: ...
