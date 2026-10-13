"""Safe M03 failure-to-Problem Details mapping."""

from __future__ import annotations

from uuid import UUID

from ..contracts.v2 import ProblemDetailsV2
from ..domain.errors import M03DomainError


def problem_from_error(
    error: Exception,
    *,
    request_id: UUID,
    correlation_id: UUID,
    status: int = 409,
    failed_gates: tuple[str, ...] = (),
) -> ProblemDetailsV2:
    code = error.code if isinstance(error, M03DomainError) else "L1-M03-REQUEST-FAILED"
    retryable = error.retryable if isinstance(error, M03DomainError) else False
    return ProblemDetailsV2(
        type=f"urn:data-platform:error:{code.lower()}",
        title="Layer 1 operation failed",
        status=status,
        detail="The requested operation could not be completed.",
        error_code=code,
        retryable=retryable,
        request_id=request_id,
        correlation_id=correlation_id,
        failed_gates=failed_gates,
    )
