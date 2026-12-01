from __future__ import annotations

import pytest

from data_platform.layer4_access.m03_structured_retriever.infrastructure.m08_context import (
    to_port_authorization,
)
from data_platform.layer4_access.m03_structured_retriever.public.v1 import (
    AuthorizationContextV1,
    VersionedRefV1,
)

SHA = "a" * 64


def authority() -> AuthorizationContextV1:
    return AuthorizationContextV1(
        principal_id="principal",
        organization_id="org",
        purpose_code="support",
        policy=VersionedRefV1(id="policy", version="1", checksum=SHA),
        permitted_scope_keys=("scope",),
        mandatory_filter_dimensions=("FIELD",),
        obligation_codes=("MASK_SECRET",),
    )


@pytest.mark.security
def test_policy_purpose_and_all_obligations_are_preserved() -> None:
    mapped = to_port_authorization(
        authority(),
        roles=("reader",),
        data_scopes=("scope",),
        obligation_mapping={"MASK_SECRET": "MASK_SECRET"},
    )
    assert mapped.purpose_code == "support"
    assert mapped.policy_version == f"policy:1:{SHA}"
    assert mapped.obligation_codes == ("MASK_SECRET",)


@pytest.mark.security
def test_lossy_obligation_mapping_is_rejected() -> None:
    with pytest.raises(ValueError):
        to_port_authorization(
            authority(), roles=("reader",), data_scopes=("scope",), obligation_mapping={}
        )
