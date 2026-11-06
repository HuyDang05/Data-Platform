"""Exact-bound immutable M08 outcome application."""

from __future__ import annotations

from dataclasses import dataclass

from ...domain.errors import M07DomainError, M07ErrorCode


@dataclass(frozen=True, slots=True)
class AppliedReview:
    outcome_ref: str
    action: str
    successor_required: bool


def apply_review(
    *,
    outcome_ref: str,
    action: str,
    expected_generation: int,
    actual_generation: int,
    expected_input_root: str,
    actual_input_root: str,
    expected_fence: int,
    actual_fence: int,
) -> AppliedReview:
    if (expected_generation, expected_input_root, expected_fence) != (
        actual_generation,
        actual_input_root,
        actual_fence,
    ):
        raise M07DomainError(M07ErrorCode.STALE_INPUT)
    if action not in {"ACCEPT", "REWORK", "REJECT"}:
        raise ValueError("unsupported review action")
    return AppliedReview(outcome_ref, action, action == "REWORK")


__all__ = ["AppliedReview", "apply_review"]
