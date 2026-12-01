"""M01 contracts for M08 blocker sets, reevaluation and completion."""

from typing import Literal
from uuid import UUID

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m08_quality_review.public.v1.common import ExactRefV1


class M08WaitSetStatusV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    run_id: UUID
    generation: int = Field(ge=0)
    wait_set_ref: ExactRefV1
    human_blockers: tuple[ExactRefV1, ...] = ()
    owner_effect_blockers: tuple[ExactRefV1, ...] = ()
    quality_blockers: tuple[ExactRefV1, ...] = ()


class M08ReevaluationReadyV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    run_id: UUID
    generation: int = Field(ge=0)
    wait_set_ref: ExactRefV1
    dependency_scope_ref: ExactRefV1
    successor_refs: tuple[ExactRefV1, ...] = Field(min_length=1)


class M08FinalCompletionV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    run_id: UUID
    generation: int = Field(ge=0)
    manifest_ref: ExactRefV1
    manifest_checksum: Sha256
    publication_receipt_ref: ExactRefV1
    outcome: Literal["SUCCEEDED", "PARTIAL"]


__all__ = ["M08FinalCompletionV2", "M08ReevaluationReadyV2", "M08WaitSetStatusV2"]
