import pytest

from data_platform.layer2.quality_review.application.authorization import require_authorized
from data_platform.layer2.quality_review.application.models import Principal
from data_platform.layer2.quality_review.domain.errors import UnauthorizedError
from data_platform.layer2.quality_review.infrastructure.adapters.security import (
    StaticSecurityAdapter,
)

pytestmark = pytest.mark.security


def test_tenant_role_and_scope_are_all_required() -> None:
    principal = Principal("alice", "org-a", frozenset({"REVIEWER"}), frozenset({"quality:review"}))
    require_authorized(principal, "org-a", "REVIEWER", "quality:review")
    for org, role, scope in (
        ("org-b", "REVIEWER", "quality:review"),
        ("org-a", "OPERATOR", "quality:review"),
        ("org-a", "REVIEWER", "publication:write"),
    ):
        with pytest.raises(UnauthorizedError):
            require_authorized(principal, org, role, scope)


def test_current_revoke_overlay_denies_previously_known_reference() -> None:
    adapter = StaticSecurityAdapter(set(), {("org-a", "ref")})
    assert adapter.is_revoked("org-a", "ref")
    assert not adapter.is_revoked("org-b", "ref")
