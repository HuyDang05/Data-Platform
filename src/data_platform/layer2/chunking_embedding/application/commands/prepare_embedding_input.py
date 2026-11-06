"""Mask/render/token preparation and eligibility decisions."""

from __future__ import annotations

from dataclasses import dataclass

from ...domain.rendering import PreparedInput, mask_codepoint_ranges, prepare_input


@dataclass(frozen=True, slots=True)
class PreparationDecision:
    prepared: PreparedInput | None
    eligible: bool
    reason_code: str | None = None


def prepare_embedding_input(
    text: str,
    *,
    mask_ranges: tuple[tuple[int, int], ...],
    prefix: str,
    context: str,
    tokenize: object,
    model_token_limit: int,
    policy_allows: bool = True,
) -> PreparationDecision:
    if not policy_allows:
        return PreparationDecision(None, False, "POLICY_BLOCKED")
    masked = mask_codepoint_ranges(text, mask_ranges)
    prepared = prepare_input(masked, prefix=prefix, context=context, tokenize=tokenize)
    if prepared.token_count > model_token_limit:
        return PreparationDecision(prepared, False, "OVERSIZE_MODEL_LIMIT")
    return PreparationDecision(prepared, True)


__all__ = ["PreparationDecision", "prepare_embedding_input"]
