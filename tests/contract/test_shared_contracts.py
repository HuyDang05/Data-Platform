"""Contract tests for shared error, context, and build envelopes."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from data_platform.shared.contracts.build import ApplicationBuildContract
from data_platform.shared.contracts.context import RequestContext
from data_platform.shared.contracts.errors import ErrorEnvelope
from data_platform.shared.kernel.build import ApplicationBuild

NOW = datetime(2026, 9, 10, 8, 30, tzinfo=UTC)
CORRELATION_ID = UUID("2b568c16-5be1-4d8d-9e4c-b8ba37c4d5f1")


@pytest.mark.contract
def test_error_envelope_is_exact_versioned_and_immutable() -> None:
    envelope = ErrorEnvelope(
        producer="data-platform-api",
        code="DEPENDENCY_UNAVAILABLE",
        message="Broker is unavailable",
        retryable=True,
        timestamp=NOW,
        correlation_id=CORRELATION_ID,
        details={"dependency": "broker"},
    )

    assert envelope.model_dump(mode="json") == {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "code": "DEPENDENCY_UNAVAILABLE",
        "message": "Broker is unavailable",
        "retryable": True,
        "timestamp": "2026-09-10T08:30:00Z",
        "correlation_id": str(CORRELATION_ID),
        "details": {"dependency": "broker"},
    }
    with pytest.raises(ValidationError):
        ErrorEnvelope.model_validate({**envelope.model_dump(), "unknown": "rejected"})


@pytest.mark.contract
def test_error_envelope_rejects_naive_timestamp_and_unstable_code() -> None:
    values = {
        "producer": "data-platform-api",
        "code": "lowercase-code",
        "message": "Safe message",
        "retryable": False,
        "timestamp": datetime(2026, 9, 10),
        "correlation_id": CORRELATION_ID,
    }

    with pytest.raises(ValidationError) as error:
        ErrorEnvelope.model_validate(values)

    assert {item["loc"] for item in error.value.errors()} == {("code",), ("timestamp",)}


@pytest.mark.contract
def test_request_context_accepts_only_scoped_version_one_data() -> None:
    context = RequestContext(
        producer="data-platform-api",
        environment_id="f000-dev",
        tenant_id="synthetic-tenant",
        actor_id="local-developer",
        correlation_id=CORRELATION_ID,
        timestamp=NOW,
    )

    assert context.schema_version == "1.0"
    assert context.model_dump(mode="json")["timestamp"] == "2026-09-10T08:30:00Z"
    with pytest.raises(ValidationError):
        RequestContext.model_validate({**context.model_dump(), "schema_version": "2.0"})
    with pytest.raises(ValidationError, match="timezone-aware"):
        RequestContext.model_validate({**context.model_dump(), "timestamp": datetime(2026, 9, 10)})


@pytest.mark.contract
def test_build_contract_is_derived_from_the_validated_kernel_value() -> None:
    build = ApplicationBuild(
        application_name="data-platform",
        application_version="0.1.0",
        source_revision="a" * 40,
        built_at=NOW,
        supported_migration_heads=frozenset({"f000_0001"}),
    )

    contract = ApplicationBuildContract.from_build(build)

    assert contract.name == "data-platform"
    assert contract.version == "0.1.0"
    assert contract.source_revision == "a" * 40
    assert contract.supported_migration_heads == frozenset({"f000_0001"})
    with pytest.raises(ValidationError, match="timezone-aware"):
        ApplicationBuildContract.model_validate(
            {**contract.model_dump(), "built_at": datetime(2026, 9, 10)}
        )
