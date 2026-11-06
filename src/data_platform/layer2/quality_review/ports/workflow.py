from typing import Protocol

from data_platform.layer2.processing_workflow.public.v2.review import (
    M08FinalCompletionV2,
    M08ReevaluationReadyV2,
)


class WorkflowPort(Protocol):
    def reevaluation_ready(self, event: M08ReevaluationReadyV2) -> None: ...
    def request_rework(self, run_id: str, generation: int, root_target_id: str) -> int: ...
    def complete(self, completion: M08FinalCompletionV2) -> None: ...


__all__ = ["WorkflowPort"]
