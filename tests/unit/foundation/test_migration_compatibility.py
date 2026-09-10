"""Exact migration compatibility policy tests."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from data_platform.foundation.application.use_cases.check_migration import (
    CheckMigration,
    MigrationCompatibilityError,
)
from data_platform.shared.kernel.build import ApplicationBuild


class _Heads:
    def __init__(self, heads: frozenset[str] | Exception) -> None:
        self._heads = heads

    def read_current_heads(self) -> frozenset[str]:
        if isinstance(self._heads, Exception):
            raise self._heads
        return self._heads


def _build() -> ApplicationBuild:
    return ApplicationBuild(
        application_name="data-platform",
        application_version="0.1.0",
        source_revision="c" * 40,
        built_at=datetime(2026, 9, 10, tzinfo=UTC),
        supported_migration_heads=frozenset({"f000_0001"}),
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    ("current", "status", "code"),
    [
        (frozenset({"f000_0001"}), "compatible", None),
        (frozenset(), "incompatible", "MIGRATION_INCOMPATIBLE"),
        (frozenset({"f999_0001"}), "incompatible", "MIGRATION_INCOMPATIBLE"),
        (
            frozenset({"f000_0001", "f999_0001"}),
            "incompatible",
            "MIGRATION_INCOMPATIBLE",
        ),
    ],
)
def test_exact_current_and_supported_heads(
    current: frozenset[str], status: str, code: str | None
) -> None:
    result = CheckMigration(_Heads(current), _build()).execute()

    assert result.status == status
    assert result.error_code == code
    assert result.current_heads == current
    assert result.expected_heads == frozenset({"f000_0001"})


@pytest.mark.unit
def test_unknown_status_and_incompatible_status_block_schema_operations() -> None:
    unknown = CheckMigration(_Heads(RuntimeError("raw DSN must not escape")), _build())
    incompatible = CheckMigration(_Heads(frozenset({"f999_0001"})), _build())

    assert unknown.execute().status == "unknown"
    with pytest.raises(MigrationCompatibilityError) as unavailable:
        unknown.require_compatible()
    with pytest.raises(MigrationCompatibilityError) as mismatch:
        incompatible.require_compatible()

    assert unavailable.value.code == "MIGRATION_STATUS_UNAVAILABLE"
    assert unavailable.value.details == {
        "current_revision": None,
        "expected_revision": "f000_0001",
    }
    assert mismatch.value.code == "MIGRATION_INCOMPATIBLE"
    assert "raw DSN" not in str(unavailable.value.details)
