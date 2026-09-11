"""Producer/consumer compatibility tests for the reviewed queue schema."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import ValidationError

from data_platform.foundation.contracts.smoke import SmokeTaskMessageV1


def _message() -> dict[str, object]:
    now = datetime(2026, 9, 10, 12, 0, tzinfo=UTC)
    return {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "task_id": "11111111-1111-4111-8111-111111111111",
        "idempotency_key": "contract-key-0001",
        "payload_checksum": "a" * 64,
        "correlation_id": "22222222-2222-4222-8222-222222222222",
        "environment_id": "f000-test",
        "tenant_id": "synthetic-tenant",
        "deadline_at": (now + timedelta(seconds=60)).isoformat(),
        "published_at": now.isoformat(),
    }


@pytest.mark.contract
def test_message_matches_reviewed_required_fields_and_is_reference_only() -> None:
    schema = json.loads(
        Path("specs/001-project-bootstrap/contracts/smoke-task.schema.json").read_text(
            encoding="utf-8"
        )
    )
    message = SmokeTaskMessageV1.model_validate(_message())
    serialized = message.model_dump(mode="json")

    assert set(serialized) == set(schema["required"])
    assert schema["additionalProperties"] is False
    assert serialized["schema_version"] == schema["properties"]["schema_version"]["const"]
    assert serialized["producer"] == schema["properties"]["producer"]["const"]
    assert "payload" not in serialized
    assert "token" not in serialized


@pytest.mark.contract
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("schema_version", "2.0"),
        ("producer", "unknown"),
        ("task_id", "not-a-uuid"),
        ("payload_checksum", "bad"),
        ("environment_id", "UPPER"),
    ],
)
def test_consumer_rejects_invalid_message_before_processing(field: str, value: object) -> None:
    raw = _message()
    raw[field] = value
    with pytest.raises(ValidationError):
        SmokeTaskMessageV1.model_validate(raw)

    raw = _message()
    raw["unexpected"] = str(UUID(int=0))
    with pytest.raises(ValidationError):
        SmokeTaskMessageV1.model_validate(raw)
