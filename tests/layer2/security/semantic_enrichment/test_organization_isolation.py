import pytest

from data_platform.layer2.semantic_enrichment.application.authorization import (
    AccessBinding,
    require_access,
)
from data_platform.layer2.semantic_enrichment.domain.errors import SemanticDomainError


def test_cross_tenant_and_revoked_access_are_always_denied() -> None:
    with pytest.raises(SemanticDomainError):
        require_access("b", AccessBinding("a", "a" * 64, 1))
    with pytest.raises(SemanticDomainError):
        require_access("a", AccessBinding("a", "a" * 64, 1, revoked=True))
