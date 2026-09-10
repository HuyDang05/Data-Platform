"""Exact migration compatibility policy for schema-dependent operations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.errors import PlatformError


class MigrationHeadReader(Protocol):
    """Read the complete current foundation revision set."""

    def read_current_heads(self) -> frozenset[str]:
        """Return every row in the foundation Alembic version table."""
        ...


@dataclass(frozen=True, slots=True)
class MigrationCompatibility:
    """Sanitized exact-head comparison result."""

    status: Literal["compatible", "incompatible", "unknown"]
    current_heads: frozenset[str] | None
    expected_heads: frozenset[str]
    error_code: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "current_heads": sorted(self.current_heads) if self.current_heads is not None else None,
            "expected_heads": sorted(self.expected_heads),
            "error_code": self.error_code,
        }


class MigrationCompatibilityError(PlatformError):
    """Controlled startup/readiness failure for an unsafe schema revision."""


class CheckMigration:
    """Compare current heads with the immutable set supported by this build."""

    def __init__(self, reader: MigrationHeadReader, build: ApplicationBuild) -> None:
        self._reader = reader
        self._build = build

    def execute(self) -> MigrationCompatibility:
        try:
            current_heads = self._reader.read_current_heads()
        except Exception:
            return MigrationCompatibility(
                status="unknown",
                current_heads=None,
                expected_heads=self._build.supported_migration_heads,
                error_code="MIGRATION_STATUS_UNAVAILABLE",
            )
        if self._build.supports_migration_heads(current_heads):
            return MigrationCompatibility(
                status="compatible",
                current_heads=current_heads,
                expected_heads=self._build.supported_migration_heads,
            )
        return MigrationCompatibility(
            status="incompatible",
            current_heads=current_heads,
            expected_heads=self._build.supported_migration_heads,
            error_code="MIGRATION_INCOMPATIBLE",
        )

    def require_compatible(self) -> MigrationCompatibility:
        result = self.execute()
        if result.status == "compatible":
            return result
        current_revision = (
            ",".join(sorted(result.current_heads)) if result.current_heads is not None else None
        )
        expected_revision = ",".join(sorted(result.expected_heads))
        raise MigrationCompatibilityError(
            code=result.error_code or "MIGRATION_STATUS_UNAVAILABLE",
            message=(
                "Foundation migration status is unavailable"
                if result.status == "unknown"
                else "Foundation migration revision is incompatible"
            ),
            retryable=result.status == "unknown",
            details={
                "current_revision": current_revision,
                "expected_revision": expected_revision,
            },
        )
