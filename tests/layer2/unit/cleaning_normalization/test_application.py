import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from data_platform.layer2.cleaning_normalization.application import ConsumeStep
from data_platform.layer2.cleaning_normalization.infrastructure.db import (
    InMemoryUnitOfWorkFactory,
)
from data_platform.layer2.processing_workflow.public.v1 import ProcessingStepCommandV1


class Clock:
    def now(self) -> datetime:
        return datetime(2026, 10, 28, tzinfo=UTC)


class Ids:
    def new(self) -> UUID:
        return UUID(int=999)


def command() -> ProcessingStepCommandV1:
    path = Path(
        "specs/006-l2-m01-processing-orchestrator/contracts/examples/processing-step-command-v1.json"
    )
    payload = json.loads(path.read_text("utf-8"))
    payload["input_artifacts"][0]["artifact_kind"] = "RAW_ENVELOPE_BATCH"
    payload["lease_expires_at"] = "2026-10-28T01:00:00Z"
    payload["context"]["deadline_at"] = "2026-10-29T00:00:00Z"
    return ProcessingStepCommandV1.model_validate(payload)


def test_one_hundred_deliveries_create_one_session_and_one_effect() -> None:
    factory = InMemoryUnitOfWorkFactory()
    consume = ConsumeStep(factory, Clock(), Ids())
    results = [consume(command()) for _ in range(100)]
    assert len(factory.store.sessions) == 1
    assert len(factory.store.commands) == 1
    assert results[0].duplicate is False
    assert results[-1].duplicate is True
    assert results[-1].delivery_count == 100
