"""Immutable policy catalog used by local/checkpoint composition."""

from data_platform.layer2_processing.m01_processing_workflow.domain import WorkflowPolicy
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError


class ImmutablePolicyCatalog:
    def __init__(
        self,
        policies: dict[str, WorkflowPolicy],
        assignments: dict[str, str],
        *,
        default_policy_id: str,
    ) -> None:
        self._policies = dict(policies)
        self._assignments = dict(assignments)
        self._default = default_policy_id

    def resolve(self, organization_id: str) -> WorkflowPolicy:
        policy_id = self._assignments.get(organization_id, self._default)
        try:
            return self._policies[policy_id]
        except KeyError as error:
            raise WorkflowError("L2-M01-POLICY-NOT-FOUND", "QUARANTINED") from error


__all__ = ["ImmutablePolicyCatalog"]
