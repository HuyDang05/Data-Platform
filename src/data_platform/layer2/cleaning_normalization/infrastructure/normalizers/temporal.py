"""Explicit-format temporal normalization with pinned zone data."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo


def parse_datetime(
    value: str,
    *,
    format_string: str,
    timezone_name: str | None = None,
    fold: int | None = None,
) -> tuple[str, str]:
    parsed = datetime.strptime(value, format_string)
    if parsed.tzinfo is None:
        if timezone_name is None:
            raise ValueError("TIMEZONE_MISSING")
        if fold not in {0, 1}:
            raise ValueError("DST_RESOLUTION_REQUIRED")
        parsed = parsed.replace(tzinfo=ZoneInfo(timezone_name), fold=fold)
    instant = parsed.astimezone(UTC)
    return instant.isoformat().replace("+00:00", "Z"), parsed.isoformat()


__all__ = ["parse_datetime"]
