import json
from contextlib import AbstractContextManager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)
from data_platform.layer2_processing.m03_document_extraction.application import ConsumeStep
from data_platform.layer2_processing.m03_document_extraction.domain import ExtractionSession
from data_platform.layer2_processing.m03_document_extraction.ports import CommandReceipt


class Store:
    def __init__(self) -> None:
        self.commands: dict[tuple[str, UUID], CommandReceipt] = {}
        self.sessions: dict[tuple[str, UUID], ExtractionSession] = {}

    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None:
        return self.commands.get((organization_id, command_id))

    def add_command(self, receipt: CommandReceipt) -> None:
        self.commands[(receipt.organization_id, receipt.command_id)] = receipt

    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt:
        updated = replace(receipt, delivery_count=receipt.delivery_count + 1)
        self.add_command(updated)
        return updated

    def get_session(self, organization_id: str, session_id: UUID) -> ExtractionSession | None:
        return self.sessions.get((organization_id, session_id))

    def get_session_by_effect(self, organization_id: str, key: str) -> ExtractionSession | None:
        return next(
            (
                session
                for (tenant, _), session in self.sessions.items()
                if tenant == organization_id and session.semantic_effect_key == key
            ),
            None,
        )

    def add_session(self, session: ExtractionSession) -> None:
        self.sessions[(session.organization_id, session.session_id)] = session


class Uow(AbstractContextManager["Uow"]):
    def __init__(self, store: Store) -> None:
        self.store = store

    def __exit__(self, *args: object) -> None:
        return None

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None


class Clock:
    def now(self) -> datetime:
        return datetime(2026, 10, 27, tzinfo=UTC)


class Ids:
    def new(self) -> UUID:
        return uuid4()


@pytest.mark.unit
def test_one_hundred_deliveries_create_one_session() -> None:
    payload = json.loads(
        Path(
            "specs/l2-m01-processing-workflow/contracts/examples/processing-step-command-m03-v1.json"
        ).read_text()
    )
    command = ProcessingStepCommandV1.model_validate(payload)
    store = Store()
    consume = ConsumeStep(lambda: Uow(store), Clock(), Ids())  # type: ignore[arg-type]
    results = [consume(command) for _ in range(100)]
    assert len(store.sessions) == 1
    assert sum(not result.duplicate for result in results) == 1
    assert next(iter(store.commands.values())).delivery_count == 100


@pytest.mark.unit
def test_same_command_identity_with_changed_payload_is_rejected() -> None:
    payload = json.loads(
        Path(
            "specs/l2-m01-processing-workflow/contracts/examples/processing-step-command-m03-v1.json"
        ).read_text()
    )
    command = ProcessingStepCommandV1.model_validate(payload)
    store = Store()
    consume = ConsumeStep(lambda: Uow(store), Clock(), Ids())  # type: ignore[arg-type]
    consume(command)
    changed = command.model_copy(update={"fencing_token": 2})
    with pytest.raises(ValueError, match="different digest"):
        consume(changed)
