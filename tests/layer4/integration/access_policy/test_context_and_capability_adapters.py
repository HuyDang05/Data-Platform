from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from tests.layer4.access_policy_support import CHECKSUM, context

from data_platform.layer4.access_policy.adapters.checksums import normalize_checksum
from data_platform.layer4.access_policy.adapters.m01_principal import map_verified_principal
from data_platform.layer4.access_policy.adapters.m02_context import to_m02
from data_platform.layer4.access_policy.adapters.m03_context import to_m03
from data_platform.layer4.access_policy.adapters.m05_context import to_m05
from data_platform.layer4.access_policy.adapters.m06_context import to_m06
from data_platform.layer4.access_policy.adapters.m07_post import project_m07
from data_platform.layer4.access_policy.adapters.snapshot_revalidation import map_snapshot_states


def test_adapter_matrix_preserves_or_fails_closed() -> None:
    item = context()
    assert to_m02(item).principal_id == item.principal_id
    assert to_m03(item).obligation_codes == item.obligation_ids
    assert to_m06(item).filters.source_ids == item.source_ids
    with pytest.raises(ValueError, match="UNSUPPORTED"):
        to_m05(item)


def test_boundary_integrity_and_authority_mapping() -> None:
    item = context()
    assert normalize_checksum("1" * 64) == CHECKSUM
    server = SimpleNamespace(
        principal_id="p", organization_id="org-a", roles=("r",), scopes=("orders",)
    )
    principal = map_verified_principal(server, verified_at=datetime.now(UTC))
    assert principal.organization_id == "org-a"
    composed = SimpleNamespace(
        request_id=item.request_id,
        authorization_context_fingerprint=item.context_fingerprint,
        contract_checksum=CHECKSUM,
        evidence=(),
        assertions=(),
        redaction_addresses=(),
    )
    assert project_m07(item, composed, expected_contract_checksum=CHECKSUM) == ({}, ())
    observed = SimpleNamespace(status="RETRY_WHOLE_REQUEST", manifest_id="m")
    assert map_snapshot_states(observed) == {"m": "CHANGED"}
