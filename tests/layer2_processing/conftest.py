from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pytest

from data_platform.layer1_integration.contracts.v1 import EventEnvelopeV1
from data_platform.layer2_processing.m01_processing_workflow.composition import (
    ProcessingWorkflowComposition,
    ProcessingWorkflowGate,
    build_processing_workflow_composition,
)


@dataclass(frozen=True)
class FrozenClock:
    value: datetime

    def now(self) -> datetime:
        return self.value


@pytest.fixture
def manifest_event() -> EventEnvelopeV1:
    document = json.loads(
        Path(
            "specs/l1-m03-validation-discovery/contracts/examples/event-envelope-v1.json"
        ).read_text(encoding="utf-8")
    )
    payload = next(
        item
        for item in document["events"]
        if item["event_type"] == "layer1.source-manifest.published.v1"
    )
    return EventEnvelopeV1.model_validate(payload)


@pytest.fixture
def workflow_composition(manifest_event: EventEnvelopeV1) -> ProcessingWorkflowComposition:
    return build_processing_workflow_composition(
        ProcessingWorkflowGate(True, True, True),
        clock=FrozenClock(manifest_event.occurred_at),
    )
