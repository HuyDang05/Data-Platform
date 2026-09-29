"""Claim and publish Layer 2 structured-processing commands. Does not extract."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from data_platform.layer2.application.ports.intake_store import IntakeStore
from data_platform.layer2.application.ports.structured_publisher import (
    StructuredProcessingPublisher,
)
from data_platform.layer2.contracts.errors import Layer2ErrorCode
from data_platform.layer2.contracts.v1.structured_task import Layer2StructuredProcessingTaskV1
from data_platform.layer2.domain.outbox import (
    ENQUEUE_STRUCTURED_EXTRACTION,
    LAYER2_OUTBOX_MAX_ATTEMPTS,
    Layer2OutboxState,
)
from data_platform.shared.kernel.clock import Clock


@dataclass(frozen=True, slots=True)
class DispatchLayer2OutboxResult:
    command_id: UUID | None
    state: str
    published: bool


class DispatchLayer2Outbox:
    def __init__(
        self,
        store: IntakeStore,
        publisher: StructuredProcessingPublisher,
        clock: Clock,
        *,
        max_attempts: int = LAYER2_OUTBOX_MAX_ATTEMPTS,
    ) -> None:
        self._store = store
        self._publisher = publisher
        self._clock = clock
        self._max_attempts = max_attempts

    def execute(self, tenant_id: str, run_id: UUID) -> DispatchLayer2OutboxResult:
        now = self._clock.now()
        with self._store.transaction() as unit:
            command = unit.claim_dispatchable_outbox(
                tenant_id=tenant_id,
                run_id=run_id,
                command_type=ENQUEUE_STRUCTURED_EXTRACTION,
                now=now,
                max_attempts=self._max_attempts,
            )
        if command is None:
            return DispatchLayer2OutboxResult(None, Layer2OutboxState.SENT.value, False)
        state = str(command["state"])
        command_id = UUID(str(command["command_id"]))
        if state == Layer2OutboxState.DEAD_LETTER.value:
            return DispatchLayer2OutboxResult(command_id, state, False)
        if state != Layer2OutboxState.CLAIMED.value:
            return DispatchLayer2OutboxResult(command_id, state, False)
        task = Layer2StructuredProcessingTaskV1(
            tenant_id=str(command["tenant_id"]),
            run_id=UUID(str(command["run_id"])),
            command_id=command_id,
            correlation_id=UUID(str(command["correlation_id"])),
            published_at=now,
        )
        try:
            self._publisher.publish(task)
        except Exception:
            with self._store.transaction() as unit:
                failed = unit.mark_outbox_failed(
                    command_id,
                    error_code=Layer2ErrorCode.L2_INTERNAL_ERROR.value,
                    now=self._clock.now(),
                    max_attempts=self._max_attempts,
                )
            return DispatchLayer2OutboxResult(command_id, str(failed["state"]), False)
        with self._store.transaction() as unit:
            sent = unit.mark_outbox_sent(command_id, now=self._clock.now())
        return DispatchLayer2OutboxResult(command_id, str(sent["state"]), True)
