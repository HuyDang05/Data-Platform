import pytest

from data_platform.layer2.semantic_enrichment.application.authorization import (
    AccessBinding,
    require_access,
)
from data_platform.layer2.semantic_enrichment.domain.errors import SemanticDomainError
from data_platform.layer2.semantic_enrichment.domain.subjects import SemanticValue, ValueState


def test_frozen_tenant_context_and_sensitivity_fail_closed() -> None:
    source = AccessBinding("tenant-a", "a" * 64, 3)
    require_access("tenant-a", source, AccessBinding("tenant-a", "b" * 64, 3))
    with pytest.raises(SemanticDomainError):
        require_access("tenant-b", source)
    with pytest.raises(SemanticDomainError):
        require_access("tenant-a", source, AccessBinding("tenant-a", "b" * 64, 2))


def test_missing_value_never_becomes_semantic_text() -> None:
    value = SemanticValue(ValueState.MISSING)
    assert value.protected_value_ref is None
    with pytest.raises(ValueError, match="only VALID"):
        SemanticValue(ValueState.MISSING, "ref", "a" * 64)
