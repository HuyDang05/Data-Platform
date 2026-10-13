"""Normalized failures and bound cursor rules."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1.connector_adapters.domain.cursors import InvalidCursor, ProviderCursor
from data_platform.layer1.connector_adapters.domain.descriptors import AdapterPin
from data_platform.layer1.connector_adapters.domain.errors import AdapterFailure, ErrorCategory


def test_error_retryability_is_category_driven() -> None:
    retryable = AdapterFailure(
        "L1-TIMEOUT", ErrorCategory.TIMEOUT, "timed out", "DISCOVER", 1, "a" * 64
    )
    terminal = AdapterFailure(
        "L1-AUTH", ErrorCategory.AUTHENTICATION, "denied", "DISCOVER", 1, "b" * 64
    )
    assert retryable.retryable is True
    assert terminal.retryable is False


def test_cursor_rejects_corruption_cross_binding_and_expiry() -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    pin = AdapterPin("postgresql", "1.0.0", "a" * 64)
    ids = [UUID(int=index) for index in (1, 2, 3)]
    cursor = ProviderCursor.issue(
        adapter_pin=pin,
        source_id=ids[0],
        config_version_id=ids[1],
        run_id=ids[2],
        cursor_kind="CATALOG",
        opaque_value="next",
        expires_at=now + timedelta(minutes=1),
    )
    cursor.validate(
        adapter_pin=pin, source_id=ids[0], config_version_id=ids[1], run_id=ids[2], now=now
    )
    with pytest.raises(InvalidCursor, match="another"):
        cursor.validate(
            adapter_pin=pin, source_id=UUID(int=9), config_version_id=ids[1], run_id=ids[2], now=now
        )
    with pytest.raises(InvalidCursor, match="expired"):
        cursor.validate(
            adapter_pin=pin,
            source_id=ids[0],
            config_version_id=ids[1],
            run_id=ids[2],
            now=now + timedelta(minutes=2),
        )
