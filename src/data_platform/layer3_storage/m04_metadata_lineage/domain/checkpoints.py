from dataclasses import dataclass
from datetime import datetime, timedelta

from .errors import StaleFenceError


@dataclass(frozen=True, slots=True)
class LeaseFence:
    owner: str
    revision: int
    fence: int
    expires_at: datetime

    @classmethod
    def acquire(
        cls, current: "LeaseFence | None", owner: str, now: datetime, duration: timedelta
    ) -> "LeaseFence":
        if current is not None and current.expires_at > now and current.owner != owner:
            raise StaleFenceError("LEASE_ALREADY_HELD")
        revision = 1 if current is None else current.revision + 1
        fence = 1 if current is None else current.fence + 1
        return cls(owner, revision, fence, now + duration)

    def assert_current(self, current: "LeaseFence", at: datetime) -> None:
        if (self.revision, self.fence, self.owner) != (
            current.revision,
            current.fence,
            current.owner,
        ) or current.expires_at <= at:
            raise StaleFenceError()


@dataclass(frozen=True, slots=True)
class PageCheckpoint:
    page_number: int
    page_checksum: str
    accumulated_count: int
    accumulated_root: str
    lease_revision: int
    fence: int
    recorded_at: datetime

    @property
    def next_page(self) -> int:
        return self.page_number + 1

    @classmethod
    def record(
        cls,
        previous: "PageCheckpoint | None",
        page_number: int,
        page_checksum: str,
        accumulated_count: int,
        accumulated_root: str,
        lease: LeaseFence,
        at: datetime,
        *,
        current_lease: LeaseFence | None = None,
    ) -> "PageCheckpoint":
        lease.assert_current(current_lease or lease, at)
        expected = page_number if previous is None else previous.page_number + 1
        if (
            page_number < 1
            or page_number != expected
            or accumulated_count < (0 if previous is None else previous.accumulated_count)
        ):
            raise ValueError("CHECKPOINT_NOT_MONOTONIC")
        return cls(
            page_number,
            page_checksum,
            accumulated_count,
            accumulated_root,
            lease.revision,
            lease.fence,
            at,
        )


__all__ = ["LeaseFence", "PageCheckpoint"]
