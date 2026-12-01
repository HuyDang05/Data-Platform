from datetime import datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.errors import (
    InvalidTransition,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.runs import RunAggregate
from data_platform.layer1_integration.m03_validation_discovery.domain.values import RunSnapshot


@pytest.mark.integration
def test_worker_claim_race_has_one_owner(snapshot: RunSnapshot, now: datetime) -> None:
    claimed = RunAggregate(UUID(int=99), snapshot).claim(
        owner="a", now=now, expires_at=now + timedelta(seconds=30)
    )
    with pytest.raises(InvalidTransition):
        claimed.claim(owner="b", now=now, expires_at=now + timedelta(seconds=30))
