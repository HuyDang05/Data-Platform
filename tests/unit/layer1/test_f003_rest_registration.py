"""F003/US1 REST source registration stores credential_ref only."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError
from tests.unit.layer1.f003_openapi_support import NOW

from data_platform.layer1.application.use_cases.register_source import RegisterSource
from data_platform.layer1.contracts.v3.sources import SourceCreate
from data_platform.layer1.domain.source import ProtocolSourceConfiguration, SourceType
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock

REGISTRATION = json.loads(
    Path("infra/fixtures/openapi/source-registration.json").read_text(encoding="utf-8")
)


@pytest.mark.unit
def test_rest_registration_contract_rejects_plaintext_secrets() -> None:
    document = dict(REGISTRATION)
    configuration = dict(document["configuration"])
    configuration["password"] = "plaintext-canary"  # noqa: S105
    document["configuration"] = configuration
    with pytest.raises(ValidationError):
        SourceCreate.model_validate(document)


@pytest.mark.unit
def test_register_source_persists_openapi_reference_without_secret() -> None:
    added: dict[str, object] = {}

    class _Unit:
        def find_source_by_name(self, *_: object) -> None:
            return None

        def find_source_by_endpoint(self, *_: object) -> None:
            return None

        def add_registration(self, source: object, configuration: object, scope: object) -> None:
            added["source"] = source
            added["configuration"] = configuration
            added["scope"] = scope

    class _Repository:
        def transaction(self) -> object:
            return self

        def __enter__(self) -> _Unit:
            return _Unit()

        def __exit__(self, *_: object) -> None:
            return None

    request = SourceCreate.model_validate(REGISTRATION)
    result = RegisterSource(_Repository(), FixedClock(NOW)).execute(  # type: ignore[arg-type]
        request,
        AccessContext(
            environment_id="f003-test",
            tenant_id="synthetic-tenant",
            actor_id="tester",
            correlation_id=uuid4(),
        ),
    )
    configuration = result.configuration
    assert result.source.source_type is SourceType.REST_API
    assert isinstance(configuration, ProtocolSourceConfiguration)
    assert configuration.credential_ref is None
    dumped = json.dumps(configuration.payload)
    assert "password" not in dumped
    assert "token" not in dumped
    assert "DemoApiKey" not in dumped
