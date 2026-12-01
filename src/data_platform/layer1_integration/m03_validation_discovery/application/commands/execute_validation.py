"""Worker-owned seven-step validation execution."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from ...domain.evidence import SafeEvidence, sanitize_evidence
from ...domain.runs import RunAggregate
from ...domain.validation import VALIDATION_ORDER, ValidationStep, normalize_failure, should_retry
from ...domain.values import RunState

StepExecutor = Callable[[ValidationStep], dict[str, object]]


def execute_validation(
    run: RunAggregate,
    *,
    execute_step: StepExecutor,
    now: datetime,
) -> tuple[RunAggregate, tuple[SafeEvidence, ...]]:
    evidence: list[SafeEvidence] = []
    for step in VALIDATION_ORDER:
        try:
            evidence.append(sanitize_evidence(execute_step(step)))
        except Exception as error:  # provider errors are normalized at this boundary
            code = getattr(error, "code", "PROVIDER_ERROR")
            failure = normalize_failure(str(code))
            if should_retry(
                failure, attempt=run.attempt, max_attempts=run.snapshot.budget.max_attempts
            ):
                return run, tuple(evidence)
            evidence.append(
                sanitize_evidence({"code": failure.code, "status": "FAILED"}, native_error=error)
            )
            return run.finish(RunState.FAILED, now=now, code=failure.code), tuple(evidence)
    return run.finish(RunState.SUCCEEDED, now=now), tuple(evidence)
