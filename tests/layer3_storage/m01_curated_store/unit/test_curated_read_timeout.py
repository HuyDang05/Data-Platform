"""Every public L3-M01 read is bounded on PostgreSQL by a transaction-scoped statement timeout.

Regression: ``layer3_curated_statement_timeout_seconds`` was declared but never applied, so a
slow Layer 4 read kept running (and holding a pooled connection) after its caller's deadline.
"""

from types import SimpleNamespace
from typing import Any

import pytest

from data_platform.layer3_storage.m01_curated_store.composition import compose_curated_store


class _Session:
    """Records statements; the probe stops the read right after the session is prepared."""

    def __init__(self, dialect: str) -> None:
        self.dialect = dialect
        self.statements: list[tuple[str, Any]] = []

    def __enter__(self) -> "_Session":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def get_bind(self) -> Any:
        return SimpleNamespace(dialect=SimpleNamespace(name=self.dialect))

    def execute(self, statement: Any, params: Any = None) -> Any:
        self.statements.append((str(statement), params))
        return None


def _statements(dialect: str, timeout: float | None) -> list[tuple[str, Any]]:
    session = _Session(dialect)
    store = compose_curated_store(
        session_factory=lambda: session,  # type: ignore[arg-type,return-value]
        reference_validation=object(),  # type: ignore[arg-type]
        cursor_signing_key=b"k" * 32,
        read_statement_timeout_seconds=timeout,
    )
    # An incomplete request: the reader rejects it after the session is prepared.
    with pytest.raises(AttributeError):
        store.read.read(SimpleNamespace(query=SimpleNamespace(query_kind="LIST_FACTS")))  # type: ignore[arg-type]
    return session.statements


def test_a_postgres_read_first_sets_a_transaction_scoped_statement_timeout() -> None:
    statements = _statements("postgresql", 30.0)
    assert len(statements) == 1
    sql, params = statements[0]
    assert "set_config('statement_timeout'" in sql and "true)" in sql  # is_local: one transaction
    assert params == {"timeout": "30000ms"}


@pytest.mark.parametrize(("dialect", "timeout"), [("sqlite", 30.0), ("postgresql", None)])
def test_no_timeout_without_a_setting_or_outside_postgres(
    dialect: str, timeout: float | None
) -> None:
    assert _statements(dialect, timeout) == []
