"""Reference-only structured-processing publisher."""

from __future__ import annotations

from typing import Protocol

from data_platform.layer2.contracts.v1.structured_task import Layer2StructuredProcessingTaskV1


class StructuredProcessingPublisher(Protocol):
    def publish(self, task: Layer2StructuredProcessingTaskV1) -> None: ...
