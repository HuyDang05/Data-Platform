"""Versioned, immutable orchestration policy values."""

from dataclasses import dataclass
from datetime import timedelta
from typing import Literal


@dataclass(frozen=True, slots=True)
class WorkflowPolicy:
    policy_id: str
    version: str
    checksum: str
    deadline: timedelta
    lease_interval: timedelta
    max_attempts_per_step: int
    max_total_attempts: int
    enable_m05: bool = True
    enable_m06: bool = False
    enable_m07: bool = False
    enable_m08: bool = False
    semantic_dependency_profile: Literal["M04_ONLY", "M04_AND_M05"] = "M04_AND_M05"
    m07_input_profile: Literal["DOCUMENT_TEXT", "RECORD_TEXT", "SEMANTIC_TEXT"] = "DOCUMENT_TEXT"
    completion_mode: Literal["INTERMEDIATE_ONLY", "FINAL_PUBLISH"] = "INTERMEDIATE_ONLY"
    #: MANUAL opens M06 only by an explicit operator action once the whole M05
    #: graph of the cohort is complete (semantics read cross-asset relations).
    m06_activation: Literal["CONDITIONAL", "MANUAL"] = "CONDITIONAL"
    #: MANUAL opens M07 only by an explicit operator action once the accepted
    #: M06 results of the cohort exist.
    m07_activation: Literal["CONDITIONAL", "MANUAL"] = "CONDITIONAL"
    #: DOCUMENTS_ONLY disables M07 for assets that are not documents (step 1:
    #: tabular records are queried, not embedded).  It never limits M08.
    m07_asset_scope: Literal["ALL", "DOCUMENTS_ONLY"] = "ALL"
    #: MANUAL opens the run-level M08 quality gate only by an explicit operator
    #: action once every M05-M07 step of the run has succeeded.
    m08_activation: Literal["CONDITIONAL", "MANUAL"] = "CONDITIONAL"

    def __post_init__(self) -> None:
        if self.max_attempts_per_step < 1 or self.max_total_attempts < 1:
            raise ValueError("attempt budgets must be positive")
        if self.deadline.total_seconds() <= 0 or self.lease_interval.total_seconds() <= 0:
            raise ValueError("time budgets must be positive")
        if (
            self.enable_m06
            and self.semantic_dependency_profile == "M04_AND_M05"
            and not self.enable_m05
        ):
            raise ValueError("M04_AND_M05 semantic profile requires M05")
        if self.m07_input_profile == "SEMANTIC_TEXT" and not self.enable_m06:
            raise ValueError("SEMANTIC_TEXT requires M06")
        if self.completion_mode == "FINAL_PUBLISH" and not self.enable_m08:
            raise ValueError("FINAL_PUBLISH requires M08")
        if self.m08_activation == "MANUAL" and not self.enable_m08:
            raise ValueError("a manual M08 gate requires M08")


__all__ = ["WorkflowPolicy"]
