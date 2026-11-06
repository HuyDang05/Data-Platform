import pytest

from data_platform.layer2.semantic_enrichment.application.authorization import (
    AccessBinding,
    require_access,
)
from data_platform.layer2.semantic_enrichment.domain.errors import SemanticDomainError


def test_stale_or_revoked_review_binding_is_rejected() -> None:
    with pytest.raises(SemanticDomainError):
        require_access("tenant", AccessBinding("tenant", "a" * 64, 2, revoked=True))
