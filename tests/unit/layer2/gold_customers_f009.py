"""Gold public.customer rows used by F009 extract tests. Synthetic only."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def gold_customer_rows(*, extra: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    overlay = dict(extra or {})
    rows = [
        {
            "id": 1,
            "name": "Clean Customer",
            "email": "clean@example.com",
            "profile": {"phone": "+84901234567", "birth_date": "1990-01-15"},
            "created_at": "2020-01-15T08:00:00+00:00",
        },
        {
            "id": 2,
            "name": "  Nguyễn  Văn   A  ",
            "email": "nguyen.a@example.com",
            "profile": {"phone": "+84901112222", "birth_date": "1988-05-01"},
            "created_at": "2020-02-01T08:00:00+00:00",
        },
        {
            "id": 3,
            "name": "Caf\u0065\u0301 Dupont",
            "email": "cafe@example.com",
            "profile": {"phone": "+84903334444"},
            "created_at": "2020-03-01T08:00:00+00:00",
        },
        {
            "id": 4,
            "name": "Email Casing",
            "email": "  User@EXAMPLE.COM  ",
            "profile": {"phone": "+84905556666"},
            "created_at": "2020-04-01T08:00:00+00:00",
        },
        {
            "id": 5,
            "name": "Null Email",
            "email": None,
            "profile": {"phone": "+84907778888"},
            "created_at": "2020-05-01T08:00:00+00:00",
        },
        {
            "id": 6,
            "name": "Phone Formatted",
            "email": "phone.ok@example.com",
            "profile": {"phone": "090-123-4567", "birth_date": "1992-12-31"},
            "created_at": "2020-06-01T08:00:00+00:00",
        },
        {
            "id": 7,
            "name": "Phone Unknown",
            "email": "phone.bad@example.com",
            "profile": {"phone": "00-11-22"},
            "created_at": "2020-07-01T08:00:00+00:00",
        },
        {
            "id": 8,
            "name": "Invalid Email",
            "email": "not-an-email",
            "profile": {"phone": "+84909990000"},
            "created_at": "2020-08-01T08:00:00+00:00",
        },
        {
            "id": 9,
            "name": "   ",
            "email": "blank.name@example.com",
            "profile": {"phone": "+84901230000"},
            "created_at": "2020-09-01T08:00:00+00:00",
        },
        {
            "id": 10,
            "name": "Invalid Birth Date",
            "email": "birth@example.com",
            "profile": {"phone": "+84901239999", "birth_date": "32-13-99"},
            "created_at": "2020-10-01T08:00:00+00:00",
        },
    ]
    return [{**row, **overlay} for row in rows]
