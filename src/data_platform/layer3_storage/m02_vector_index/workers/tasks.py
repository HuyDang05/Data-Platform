"""Bounded M02 materialization worker: page loop, deadline, retry class, durable M04 checkpoint.

Order per page: local atomic commit (page content + local receipt) → M04 checkpoint ack. A crash
between the two replays the page as UNCHANGED on resume, so duplicates stay zero and nothing
becomes current (visibility needs a separate M04 COMPLETED receipt command).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from data_platform.layer3_storage.m02_vector_index.ports import (
    CheckpointPort,
    MaterializationRoute,
    VectorPageSource,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    ReferenceValidationReceiptV1,
    VectorWritePortV1,
)

VECTOR_MATERIALIZATION_TASK = "layer3.m02.vector-materialization.v1"
VECTOR_MATERIALIZATION_QUEUE = "layer3.materialization.v1"
VECTOR_TASK_PAYLOAD = "data-platform.l3.m02.materialization-task.v1"


class VectorMaterializationTaskV1(BaseModel):
    """Exact M04-resolved route for one CHUNK_SETS/EMBEDDING_SETS artifact (never ``latest``)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    contract: Literal["data-platform.l3.m02.materialization-task.v1"] = (
        "data-platform.l3.m02.materialization-task.v1"
    )
    route_id: str = Field(min_length=1, max_length=512)
    organization_id: str = Field(min_length=1, max_length=64)
    correlation_id: str = Field(min_length=1, max_length=512)
    manifest_id: str = Field(min_length=1, max_length=512)
    manifest_version: int = Field(ge=1)
    manifest_checksum: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope_key: str = Field(min_length=1, max_length=512)
    group_kind: Literal["CHUNK_SETS", "EMBEDDING_SETS"]
    artifact_id: str = Field(min_length=1, max_length=1024)
    artifact_version: int = Field(ge=1)
    artifact_checksum: str = Field(pattern=r"^[0-9a-f]{64}$")
    producer_module: Literal["L2-M07"] = "L2-M07"
    reference_validation_receipt: ReferenceValidationReceiptV1

    def route(self) -> MaterializationRoute:
        return MaterializationRoute(
            organization_id=self.organization_id,
            correlation_id=self.correlation_id,
            manifest_id=self.manifest_id,
            manifest_version=self.manifest_version,
            manifest_checksum=self.manifest_checksum,
            scope_key=self.scope_key,
            group_kind=self.group_kind,
            artifact_id=self.artifact_id,
            artifact_version=self.artifact_version,
            artifact_checksum=self.artifact_checksum,
            producer_module=self.producer_module,
            reference_validation_receipt=self.reference_validation_receipt,
            route_id=self.route_id,
        )


@dataclass(frozen=True, slots=True)
class MaterializationOutcome:
    status: Literal["COMPLETED", "PARTIAL", "FAILED", "RETRY"]
    route_id: str
    pages_committed: int
    pages_unchanged: int
    last_page: int
    artifact_state: str
    error_code: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "route_id": self.route_id,
            "pages_committed": self.pages_committed,
            "pages_unchanged": self.pages_unchanged,
            "last_page": self.last_page,
            "artifact_state": self.artifact_state,
            "error_code": self.error_code,
        }


class VectorArtifactMaterializer:
    """Resume from the durable checkpoint and write bounded pages until done or the deadline."""

    def __init__(
        self,
        pages: VectorPageSource,
        writer: VectorWritePortV1,
        checkpoint: CheckpointPort,
        *,
        clock: Callable[[], float] = time.monotonic,
        deadline_seconds: float = 25.0,
        max_pages_per_run: int = 10_000,
    ) -> None:
        if not 0 < deadline_seconds <= 120 or max_pages_per_run < 1:
            raise ValueError("invalid materialization budget")
        self._pages = pages
        self._writer = writer
        self._checkpoint = checkpoint
        self._clock = clock
        self._deadline_seconds = deadline_seconds
        self._max_pages = max_pages_per_run

    def run(self, task: VectorMaterializationTaskV1) -> MaterializationOutcome:
        route = task.route()
        started = self._clock()
        checkpoint = self._checkpoint.load(route)
        last_page = checkpoint.last_committed_page if checkpoint else 0
        committed = unchanged = 0
        state = "MATERIALIZING"
        # Re-offer the last acknowledged page: its exact replay is UNCHANGED and reports the
        # artifact state even when every page was already committed before a crash.
        for request in self._pages.pages(route, start_page=max(1, last_page)):
            if committed + unchanged >= self._max_pages or (
                self._clock() - started > self._deadline_seconds
            ):
                return MaterializationOutcome(
                    "PARTIAL", route.route_id, committed, unchanged, last_page, state
                )
            result = self._writer.write(request)
            state = result.artifact_state
            if result.status == "FAILED":
                error = result.error
                code = error.code if error else "L3-M02-RETRYABLE-STORE"
                status: Literal["FAILED", "RETRY"] = (
                    "RETRY" if error is not None and error.retryable else "FAILED"
                )
                return MaterializationOutcome(
                    status, route.route_id, committed, unchanged, last_page, state, code
                )
            self._checkpoint.acknowledge(
                route, page_number=request.page_number, item_root=result.item_root
            )
            last_page = request.page_number
            if result.status == "COMMITTED":
                committed += 1
            else:
                unchanged += 1
        final: Literal["COMPLETED", "FAILED"] = "COMPLETED" if state == "VERIFIED" else "FAILED"
        return MaterializationOutcome(
            final,
            route.route_id,
            committed,
            unchanged,
            last_page,
            state,
            None if final == "COMPLETED" else "L3-M02-INCOMPLETE-SET",
        )


__all__ = [
    "VECTOR_MATERIALIZATION_QUEUE",
    "VECTOR_MATERIALIZATION_TASK",
    "VECTOR_TASK_PAYLOAD",
    "MaterializationOutcome",
    "VectorArtifactMaterializer",
    "VectorMaterializationTaskV1",
]
