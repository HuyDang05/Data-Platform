from datetime import datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.errors import (
    PublicationRejected,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.publication import (
    PublicationGates,
    decide_publication,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.values import ChangeType


@pytest.mark.unit
def test_publication_gates_age_breaking_and_no_change(now: datetime) -> None:
    gates = PublicationGates(True, True, True, True, True)
    no_change = decide_publication(
        candidate_id=UUID(int=1),
        change_type=ChangeType.NO_CHANGE,
        candidate_created_at=now,
        now=now,
        gates=gates,
    )
    assert not no_change.create_manifest
    with pytest.raises(PublicationRejected):
        decide_publication(
            candidate_id=UUID(int=1),
            change_type=ChangeType.BREAKING,
            candidate_created_at=now,
            now=now + timedelta(seconds=901),
            gates=gates,
        )
    with pytest.raises(PublicationRejected):
        decide_publication(
            candidate_id=UUID(int=1),
            change_type=ChangeType.INITIAL,
            candidate_created_at=now,
            now=now,
            gates=PublicationGates(False, True, True, True, True),
        )
    breaking = decide_publication(
        candidate_id=UUID(int=1),
        change_type=ChangeType.BREAKING,
        candidate_created_at=now,
        now=now,
        gates=PublicationGates(True, True, True, True, True, True),
    )
    assert breaking.create_manifest and breaking.create_reference
