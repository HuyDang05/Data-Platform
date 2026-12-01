"""M01 step executor adapter for L2-M08."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)

from .common import stable_uuid, success_status


def failure_status(
    command: ProcessingStepCommandV1,
    *,
    producer_module: str,
    reason_code: str,
    retryable: bool = False,
    quarantined: bool = False,
) -> ProcessingStepStatusV1:
    return ProcessingStepStatusV1.model_validate(
        {
            "status_id": stable_uuid("failure", f"{command.command_id}:{reason_code}"),
            "command_id": command.command_id,
            "organization_id": command.context.organization_id,
            "run_id": command.context.run_id,
            "step_run_id": command.context.step_run_id,
            "producer_module": producer_module,
            "state": (
                "QUARANTINED"
                if quarantined
                else "RETRYABLE_FAILED"
                if retryable
                else "NON_RETRYABLE_FAILED"
            ),
            "attempt": command.attempt,
            "fencing_token": command.fencing_token,
            "retryable": retryable,
            "reason_code": reason_code,
            "checkpoint": None,
            "output_artifacts": (),
            "evidence": (),
            "effect_receipt_id": None,
            "occurred_at": datetime.now(UTC),
            "correlation": command.context.correlation,
        }
    )


class QualityReviewStepExecutor:
    """Translate the run-level M01 ``run:quality`` command into one M08 evaluation.

    The command carries exactly one ``RUN_OUTPUT_SET`` reference (the digest of
    every predecessor output).  M08 re-derives it from the run before reading,
    evaluates the rule bundle and publishes the accepted-view manifest; the
    step output is that ``FINAL_MANIFEST``, which lets M01 complete the run by
    FINAL_PUBLISH.  A failed quality gate is a non-retryable step failure.
    """

    def __init__(
        self,
        runtime: Any,
        *,
        heartbeat: Callable[[ProcessingStepCommandV1], None] | None = None,
        heartbeat_interval_seconds: float = 60.0,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if getattr(runtime, "evaluate", None) is None:
            raise ValueError("L2-M08-EXECUTION-NOT-COMPOSED")
        self.runtime = runtime
        self.heartbeat = heartbeat
        self.heartbeat_interval_seconds = heartbeat_interval_seconds
        self._monotonic = monotonic

    def _throttled_heartbeat(self, command: ProcessingStepCommandV1) -> Callable[[], None]:
        heartbeat = self.heartbeat
        last = [self._monotonic()]

        def beat() -> None:
            now = self._monotonic()
            if heartbeat is not None and now - last[0] >= self.heartbeat_interval_seconds:
                heartbeat(command)
                last[0] = now

        return beat

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        from data_platform.layer2_processing.m01_processing_workflow.public.v1.run_outputs import (
            RUN_OUTPUT_SET_KIND,
        )
        from data_platform.layer2_processing.m08_quality_review.public.v1.run_quality import (
            QualityRunCommandV1,
        )

        output_set = next(
            (item for item in command.input_artifacts if item.artifact_kind == RUN_OUTPUT_SET_KIND),
            None,
        )
        if output_set is None:
            return failure_status(
                command, producer_module="L2-M08", reason_code="L2-M08-RUN-OUTPUT-SET-MISSING"
            )
        result = self.runtime.evaluate(
            QualityRunCommandV1(
                organization_id=command.context.organization_id,
                run_id=command.context.run_id,
                step_run_id=command.context.step_run_id,
                snapshot_id=command.context.snapshot_id,
                effect_key=command.semantic_effect_key,
                output_set_id=output_set.artifact_id,
                output_set_checksum=output_set.checksum_sha256,
            ),
            heartbeat=self._throttled_heartbeat(command),
        )
        if result.gate == "FAIL" or result.manifest_id is None or result.manifest_checksum is None:
            return failure_status(
                command,
                producer_module="L2-M08",
                reason_code=result.reason_code or "L2-M08-QUALITY-GATE-FAILED",
            )
        checkpoint_id = stable_uuid("m08-checkpoint", command.semantic_effect_key)
        return success_status(
            command,
            producer_module="L2-M08",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=hashlib.sha256(
                f"m08-terminal:{checkpoint_id}:{result.report_id}".encode()
            ).hexdigest(),
            artifact_id=UUID(result.manifest_id),
            artifact_kind="FINAL_MANIFEST",
            artifact_checksum=result.manifest_checksum,
        )
