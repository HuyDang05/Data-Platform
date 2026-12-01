"""Safe, body-free error mapping for M01 status messages."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import ProcessingStepStatusV1
from data_platform.layer2_processing.m01_processing_workflow.public.v1.common import CorrelationV1
from data_platform.layer2_processing.m03_document_extraction.domain.errors import ExtractionError


def failure_status(
    *,
    status_id: UUID,
    command_id: UUID,
    organization_id: str,
    run_id: UUID,
    step_run_id: UUID,
    attempt: int,
    fencing_token: int,
    error: ExtractionError,
    occurred_at: datetime,
    correlation: CorrelationV1,
) -> ProcessingStepStatusV1:
    state: Literal["RETRYABLE_FAILED", "NON_RETRYABLE_FAILED"] = (
        "RETRYABLE_FAILED" if error.retryable else "NON_RETRYABLE_FAILED"
    )
    return ProcessingStepStatusV1(
        status_id=status_id,
        command_id=command_id,
        organization_id=organization_id,
        run_id=run_id,
        step_run_id=step_run_id,
        producer_module="L2-M03",
        state=state,
        attempt=attempt,
        fencing_token=fencing_token,
        retryable=error.retryable,
        reason_code=error.reason_code,
        checkpoint=None,
        output_artifacts=(),
        evidence=(),
        effect_receipt_id=None,
        occurred_at=occurred_at,
        correlation=correlation,
    )


__all__ = ["failure_status"]
