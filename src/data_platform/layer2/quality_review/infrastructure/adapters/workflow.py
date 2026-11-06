from data_platform.layer2.processing_workflow.public.v2.review import (
    M08FinalCompletionV2,
    M08ReevaluationReadyV2,
)


class WorkflowAdapter:
    def __init__(self) -> None:
        self.reevaluations: list[M08ReevaluationReadyV2] = []
        self.completions: list[M08FinalCompletionV2] = []
        self.cycles: dict[tuple[str, str], int] = {}

    def reevaluation_ready(self, event: M08ReevaluationReadyV2) -> None:
        self.reevaluations.append(event)

    def request_rework(self, run_id: str, generation: int, root_target_id: str) -> int:
        key = (run_id, root_target_id)
        value = self.cycles.get(key, 0)
        if value >= 2:
            raise ValueError("L2-REWORK-LIMIT")
        self.cycles[key] = value + 1
        return generation + 1

    def complete(self, completion: M08FinalCompletionV2) -> None:
        self.completions.append(completion)


__all__ = ["WorkflowAdapter"]
