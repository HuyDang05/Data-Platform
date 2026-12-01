"""Reference-only application models."""

from dataclasses import dataclass
from uuid import UUID

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationInputBindingV1,
    PolicyBindingV1,
)


@dataclass(frozen=True, slots=True)
class IntakeResult:
    session_id: UUID
    duplicate: bool
    delivery_count: int


@dataclass(frozen=True, slots=True)
class ResolvedInput:
    input_binding: NormalizationInputBindingV1
    policy_binding: PolicyBindingV1
    semantic_effect_key: str


@dataclass(frozen=True, slots=True)
class UnitResult:
    session_id: UUID
    unit_receipt_id: str
    checkpoint_id: UUID
    terminal_input: bool


@dataclass(frozen=True, slots=True)
class SealResult:
    session_id: UUID
    batch_id: UUID
    root_checksum: str
    checkpoint_id: UUID
    duplicate: bool = False


__all__ = ["IntakeResult", "ResolvedInput", "SealResult", "UnitResult"]
