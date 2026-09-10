"""Shared pytest configuration for the data platform test suites."""

from __future__ import annotations

from typing import Final

import pytest

_MARKERS: Final[dict[str, str]] = {
    "unit": "isolated tests without external services",
    "contract": "machine-readable API and message contract tests",
    "integration": "tests using real infrastructure adapters",
    "security": "authentication, isolation, redaction, and secret tests",
    "architecture": "dependency direction and module boundary tests",
    "e2e": "complete vertical workflow tests",
}


def pytest_configure(config: pytest.Config) -> None:
    """Register the project test taxonomy for strict marker validation."""
    for name, description in _MARKERS.items():
        config.addinivalue_line("markers", f"{name}: {description}")
