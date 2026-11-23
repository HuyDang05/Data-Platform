"""Server-owned verified principal mapping."""

from datetime import datetime
from typing import Any

from ..public.v1 import VerifiedPrincipalV1


def map_verified_principal(server_identity: Any, *, verified_at: datetime) -> VerifiedPrincipalV1:
    return VerifiedPrincipalV1(
        principal_id=server_identity.principal_id,
        organization_id=server_identity.organization_id,
        roles=tuple(server_identity.roles),
        scopes=tuple(server_identity.scopes),
        authentication_method="SERVER_VERIFIED",
        verified_at=verified_at,
    )
