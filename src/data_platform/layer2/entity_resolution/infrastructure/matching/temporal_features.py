from datetime import datetime


def temporal_bucket(left: datetime | None, right: datetime | None) -> tuple[str, int]:
    if left is None or right is None:
        return "MISSING", 0
    days = abs((left - right).total_seconds()) // 86400
    if days <= 1:
        return "WITHIN_DAY", 10_000
    if days <= 30:
        return "WITHIN_MONTH", 7_500
    if days <= 365:
        return "WITHIN_YEAR", 3_000
    return "DISTANT", 0
