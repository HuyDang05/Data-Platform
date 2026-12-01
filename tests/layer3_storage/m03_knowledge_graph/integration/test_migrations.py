from typing import Any

import pytest

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.migrations import (
    GraphMigration,
    GraphMigrationRunner,
)


class _Result:
    def __init__(self, value: dict[str, str] | None = None) -> None:
        self.value = value

    def single(self) -> dict[str, str] | None:
        return self.value


class _Transaction:
    def __init__(self) -> None:
        self.ledger: dict[str, str] = {}
        self.statements: list[str] = []

    def run(self, query: str, **parameters: Any) -> _Result:
        self.statements.append(query)
        if query.startswith("MATCH"):
            checksum = self.ledger.get(str(parameters["version"]))
            return _Result({"checksum": checksum} if checksum else None)
        if query.startswith("CREATE (:L3M03Migration"):
            self.ledger[str(parameters["version"])] = str(parameters["checksum"])
        return _Result()


@pytest.mark.integration
def test_forward_migration_replay_is_unchanged_and_checksum_conflict_fails() -> None:
    transaction = _Transaction()
    runner = GraphMigrationRunner((GraphMigration("001", "a" * 64, ("CREATE INDEX x",)),))
    assert runner.apply(transaction) == ("001",)
    assert runner.apply(transaction) == ()
    with pytest.raises(ValueError, match="checksum"):
        GraphMigrationRunner((GraphMigration("001", "b" * 64, ()),)).apply(transaction)
