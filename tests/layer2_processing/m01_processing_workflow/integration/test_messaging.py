from pathlib import Path

import pytest

from data_platform.layer2_processing.m01_processing_workflow.domain import QuarantineError
from data_platform.layer2_processing.m01_processing_workflow.infrastructure.messaging import (
    OutboxDispatcher,
    deserialize_message,
    serialize_message,
)
from data_platform.layer2_processing.m01_processing_workflow.ports.messaging import DeliveryIntent
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    WorkflowControlCommandV1,
)


def test_message_round_trip_is_strict() -> None:
    path = Path(
        "specs/l2-m01-processing-workflow/contracts/examples/workflow-control-command-v1.json"
    )
    command = WorkflowControlCommandV1.model_validate_json(path.read_text(encoding="utf-8"))
    assert deserialize_message(serialize_message(command)) == command


@pytest.mark.parametrize(
    "payload",
    [
        b"not-json",
        b"[]",
        b'{"schema_version":"2.0"}',
        b'{"schema_version":"1.0","message_type":"UNKNOWN"}',
    ],
)
def test_invalid_messages_fail_closed(payload: bytes) -> None:
    with pytest.raises(QuarantineError):
        deserialize_message(payload)


class FakeDeliveries:
    def __init__(self, intent: DeliveryIntent) -> None:
        self.intent = intent
        self.state = "PENDING"

    def claim_pending(self, *, limit: int) -> tuple[DeliveryIntent, ...]:
        return (self.intent,) if self.state == "PENDING" and limit else ()

    def mark_published(self, intent: DeliveryIntent) -> None:
        self.state = "PUBLISHED"

    def reschedule(self, intent: DeliveryIntent, *, reason_code: str) -> None:
        self.state = reason_code


class FakePublisher:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail

    def publish(self, intent: DeliveryIntent) -> None:
        if self.fail:
            raise RuntimeError("temporary")


def test_outbox_dispatch_success_and_retry() -> None:
    command = WorkflowControlCommandV1.model_validate_json(
        Path(
            "specs/l2-m01-processing-workflow/contracts/examples/workflow-control-command-v1.json"
        ).read_text(encoding="utf-8")
    )
    intent = DeliveryIntent(
        command.organization_id,
        command.command_id,
        command.run_id,
        serialize_message(command),
        "a" * 64,
        1,
        1,
        command.requested_at,
    )
    deliveries = FakeDeliveries(intent)
    assert OutboxDispatcher(deliveries, FakePublisher()).dispatch() == 1
    assert deliveries.state == "PUBLISHED"
    deliveries.state = "PENDING"
    assert OutboxDispatcher(deliveries, FakePublisher(fail=True)).dispatch() == 0
    assert deliveries.state == "L2-M01-TRANSPORT-UNAVAILABLE"
