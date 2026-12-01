from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.errors import (
    PublicationRejected,
    ReferenceUnavailable,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.publication import (
    PublicationGates,
    decide_publication,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.references import (
    ReferenceState,
    issue_reference,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.values import ChangeType

NOW = datetime(2026, 12, 1, tzinfo=UTC)


@pytest.mark.tc("TC-L1-012")
@pytest.mark.req("FR-03")
@pytest.mark.parametrize("age", [899, 900, 901])
def test_publish_candidate_at_age_boundary(age: int) -> None:
    args = dict(
        candidate_id=UUID(int=1),
        change_type=ChangeType.INITIAL,
        candidate_created_at=NOW,
        now=NOW + timedelta(seconds=age),
        gates=PublicationGates(True, True, True, True, True),
    )
    if age > 900:
        with pytest.raises(PublicationRejected):
            decide_publication(**args)
    else:
        result = decide_publication(**args)
        assert result.create_manifest and result.create_reference


@pytest.mark.tc("TC-L1-014", "TC-L1-015")
@pytest.mark.req("FR-03", "NFR-02")
@pytest.mark.parametrize("age", [86399, 86400, 86401])
def test_reference_expiry_at_exact_boundary_and_fixed_capabilities(age: int) -> None:
    reference = issue_reference(
        reference_id=UUID(int=1),
        source_id=UUID(int=2),
        config_version_id=UUID(int=3),
        manifest_id=UUID(int=4),
        capabilities={"READ"},
        allowed_capabilities={"READ"},
        now=NOW,
    )
    when = NOW + timedelta(seconds=age)
    if age < 86400:
        assert reference.resolve(now=when, requested={"READ"}) == reference
        with pytest.raises(ReferenceUnavailable):
            reference.resolve(now=when, requested={"WRITE"})
    else:
        expired = reference.expire(when)
        assert expired.state == ReferenceState.EXPIRED
        assert expired.terminal_reason == "TTL_EXPIRED"
        with pytest.raises(ReferenceUnavailable):
            reference.resolve(now=when, requested={"READ"})
    with pytest.raises(ReferenceUnavailable):
        reference.revoke("TEST").resolve(now=NOW, requested={"READ"})
    assert reference.state == ReferenceState.ACTIVE
