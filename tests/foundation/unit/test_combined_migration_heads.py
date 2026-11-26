from typing import Any

from data_platform.foundation.infrastructure.db.migrations import CombinedMigrationHeadReader


class _Result:
    def __init__(self, row: tuple[Any, ...] | None = None, values: list[str] | None = None) -> None:
        self._row, self._values = row, values or []

    def one(self) -> tuple[Any, ...]:
        assert self._row is not None
        return self._row

    def scalars(self) -> list[str]:
        return self._values


class _Engine:
    def __init__(self, exists: tuple[bool, ...]) -> None:
        self.exists = exists
        self.connects = 0
        self.statements: list[str] = []

    def connect(self) -> Any:
        engine = self

        class _Connection:
            def __enter__(self) -> Any:
                engine.connects += 1
                return self

            def __exit__(self, *args: object) -> None:
                return None

            def execute(self, statement: Any, params: Any = None) -> _Result:
                engine.statements.append(str(statement))
                if "to_regclass" in str(statement):
                    return _Result(row=engine.exists)
                return _Result(values=["f000_0001", "l2w5_0001"])

        return _Connection()


def test_all_heads_are_read_with_one_connection_and_two_statements() -> None:
    engine = _Engine((True, False, True, False, False))
    heads = CombinedMigrationHeadReader(engine).read_current_heads()  # type: ignore[arg-type]

    assert heads == frozenset({"f000_0001", "l2w5_0001"})
    assert engine.connects == 1
    assert len(engine.statements) == 2
    assert engine.statements[1].count("SELECT version_num") == 2


def test_no_version_table_means_no_heads() -> None:
    engine = _Engine((False,) * 5)

    heads = CombinedMigrationHeadReader(engine).read_current_heads()  # type: ignore[arg-type]

    assert heads == frozenset()
    assert len(engine.statements) == 1
