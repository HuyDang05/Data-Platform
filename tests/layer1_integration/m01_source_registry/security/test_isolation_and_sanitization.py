"""Business-required tenant isolation and representation sanitization."""

import pytest

from data_platform.layer1_integration.m01_source_registry.application.models import AccessContext
from data_platform.layer1_integration.m01_source_registry.application.queries.sources import (
    GetSource,
)
from data_platform.layer1_integration.m01_source_registry.domain.canonicalization import (
    canonical_json,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from tests.layer1_integration.m01_source_registry.unit.fakes import MemoryState, MemoryUoWFactory
from tests.layer1_integration.m01_source_registry.unit.helpers import source, uuid7

pytestmark = pytest.mark.security


def test_foreign_source_is_indistinguishable_from_missing_source() -> None:
    aggregate = source()
    factory = MemoryUoWFactory(
        MemoryState(sources={("acme-data", aggregate.source_id.value): aggregate})
    )
    context = AccessContext(
        "other-org", "outsider", frozenset({"PLATFORM_ADMIN"}), uuid7(90), uuid7(91)
    )

    with pytest.raises(SourceRegistryError) as foreign:
        GetSource(factory).execute(aggregate.source_id.value, context)
    with pytest.raises(SourceRegistryError) as missing:
        GetSource(factory).execute(uuid7(999), context)

    assert foreign.value.code == missing.value.code == "L1-SOURCE-NOT-FOUND"
    assert foreign.value.detail == missing.value.detail


def test_sensitive_values_are_redacted_before_hash_or_audit_representation() -> None:
    canary = "canary-secret-value"
    rendered = canonical_json(
        {
            "authorization": f"Bearer {canary}",
            "nested": {"password": canary, "safe": "retained"},
        }
    )
    assert canary not in rendered
    assert rendered.count("[REDACTED]") == 2
    assert "retained" in rendered
