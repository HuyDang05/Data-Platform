import pytest

from data_platform.layer2.chunking_embedding.application.authorization import authorize_outbound
from data_platform.layer2.chunking_embedding.application.models import AuthorizationContext
from data_platform.layer2.chunking_embedding.infrastructure.security import PolicySecurityAdapter


def test_revoked_or_unattested_request_is_blocked_before_outbound() -> None:
    context = AuthorizationContext("org", "user", "acl", "RESTRICTED")
    security = PolicySecurityAdapter(
        grants=frozenset({("org", "acl", "user", "embedding.dispatch")}),
        attestations=frozenset(),
        allowed_providers=frozenset({("org", "external")}),
    )
    with pytest.raises(ValueError):
        authorize_outbound(
            context, security, provider_id="external", external=True, attestation_ref="missing"
        )
