from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer2_processing.m05_entity_resolution.application import (
    ResolutionCommand,
    authorize,
    project_status,
)
from data_platform.layer2_processing.m05_entity_resolution.application.commands import (
    ConsumeResolutionStep,
    RecoverResolution,
    SealBatch,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.unit_of_work import (
    InMemoryResolutionUnitOfWorkFactory,
)


def test_authorization_dedupe_seal_recovery_and_safe_status() -> None:
    now = datetime.now(UTC)
    authorize("org-a", "org-a", 2, 2, now + timedelta(seconds=2), now)
    with pytest.raises(ValueError):
        authorize("org-b", "org-a", 2, 2, now + timedelta(seconds=2), now)
    factory = InMemoryResolutionUnitOfWorkFactory()
    command = ResolutionCommand("org-a", "command", str(UUID(int=1)), "a" * 64, "b" * 64, 1)
    consumer = ConsumeResolutionStep(factory)
    first = consumer(command)
    assert consumer(command) == first
    reference = SealBatch()("org-a", UUID(int=2), UUID(int=3), ("d",), ("s",), ())
    assert reference.decision_count == 1 and RecoverResolution()(None) == ("WORK_MANIFEST", 0)
    status = project_status("SUCCEEDED", {"batch": str(reference.batch_id)}, {"decisions": 1})
    assert b"SUCCEEDED" in status and b"body" not in status
