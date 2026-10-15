from __future__ import annotations

from contextlib import AbstractContextManager
from types import TracebackType
from typing import Any

import pytest

from data_platform.demo.seed_data import prepare_demo_business_data

pytestmark = pytest.mark.unit


class _Result:
    def __init__(self, value: int) -> None:
        self._value = value

    def scalar_one(self) -> int:
        return self._value


class _Connection:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute(self, statement: Any) -> _Result:
        sql = str(statement)
        self.statements.append(sql)
        if "demo_order_items" in sql:
            return _Result(4)
        return _Result(3)


class _Transaction(AbstractContextManager[_Connection]):
    def __init__(self, connection: _Connection) -> None:
        self._connection = connection

    def __enter__(self) -> _Connection:
        return self._connection

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        del exc_type, exc_value, traceback


class _Engine:
    def __init__(self) -> None:
        self.connection = _Connection()

    def begin(self) -> _Transaction:
        return _Transaction(self.connection)


def test_demo_seed_creates_related_tables_and_is_conflict_safe() -> None:
    engine = _Engine()

    counts = prepare_demo_business_data(engine)  # type: ignore[arg-type]
    sql = "\n".join(engine.connection.statements)

    assert counts == {
        "demo_customers": 3,
        "demo_orders": 3,
        "demo_order_items": 4,
    }
    assert "REFERENCES public.demo_customers" in sql
    assert "REFERENCES public.demo_orders" in sql
    assert sql.count("ON CONFLICT") == 3
