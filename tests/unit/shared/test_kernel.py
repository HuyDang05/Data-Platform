"""Behavior tests for the framework-independent shared kernel."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import FixedClock, SystemClock
from data_platform.shared.kernel.errors import PlatformError
from data_platform.shared.kernel.identifiers import CorrelationId, RunId


@pytest.mark.unit
def test_identifiers_generate_and_parse_canonical_uuids() -> None:
    correlation_id = CorrelationId.new()
    run_id = RunId.parse("2b568c16-5be1-4d8d-9e4c-b8ba37c4d5f1")

    assert UUID(str(correlation_id)).version == 4
    assert str(run_id) == "2b568c16-5be1-4d8d-9e4c-b8ba37c4d5f1"
    assert CorrelationId.parse(str(correlation_id)) == correlation_id


@pytest.mark.unit
def test_invalid_identifier_is_rejected() -> None:
    with pytest.raises(ValueError, match="valid UUID"):
        CorrelationId.parse("not-a-uuid")


@pytest.mark.unit
def test_clocks_always_return_utc() -> None:
    instant = datetime(2026, 9, 10, 8, 30, tzinfo=UTC)

    assert FixedClock(instant).now() == instant
    assert SystemClock().now().tzinfo is UTC

    with pytest.raises(ValueError, match="timezone-aware UTC"):
        FixedClock(datetime(2026, 9, 10, 8, 30))


@pytest.mark.unit
def test_platform_error_exposes_only_typed_safe_fields() -> None:
    error = PlatformError(
        code="DEPENDENCY_UNAVAILABLE",
        message="Operational database is unavailable",
        retryable=True,
        details={"dependency": "operational_db"},
    )

    assert str(error) == "Operational database is unavailable"
    assert error.code == "DEPENDENCY_UNAVAILABLE"
    assert error.retryable is True
    assert error.details == {"dependency": "operational_db"}


@pytest.mark.unit
def test_application_build_is_validated_and_immutable() -> None:
    build = ApplicationBuild(
        application_name="data-platform",
        application_version="0.1.0",
        source_revision="a" * 40,
        built_at=datetime(2026, 9, 10, 8, 30, tzinfo=UTC),
        supported_migration_heads=frozenset({"f000_0001"}),
    )

    assert build.supports_migration_heads({"f000_0001"})
    assert not build.supports_migration_heads({"f000_0002"})
    with pytest.raises(FrozenInstanceError):
        build.application_version = "0.2.0"  # type: ignore[misc]


@pytest.mark.unit
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("application_version", "v1"),
        ("source_revision", "not-a-sha"),
        ("built_at", datetime(2026, 9, 10, 8, 30)),
        ("supported_migration_heads", frozenset()),
    ],
)
def test_application_build_rejects_invalid_provenance(field: str, value: object) -> None:
    values: dict[str, object] = {
        "application_name": "data-platform",
        "application_version": "0.1.0",
        "source_revision": "a" * 40,
        "built_at": datetime(2026, 9, 10, 8, 30, tzinfo=UTC),
        "supported_migration_heads": frozenset({"f000_0001"}),
    }
    values[field] = value

    with pytest.raises(ValueError):
        ApplicationBuild(**values)  # type: ignore[arg-type]
