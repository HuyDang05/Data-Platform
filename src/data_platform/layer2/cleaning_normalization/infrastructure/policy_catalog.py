"""Append-only exact policy assignment catalog."""

from data_platform.layer2.cleaning_normalization.ports import PolicyAssignment

AssignmentKey = tuple[str, str, str, str, str, str]


class StaticPolicyCatalog:
    def __init__(self, assignments: dict[AssignmentKey, PolicyAssignment]) -> None:
        self._assignments = dict(assignments)

    def resolve(
        self,
        organization_id: str,
        workflow_policy_id: str,
        workflow_policy_version: str,
        source_id: str,
        asset_id: str,
        input_kind: str,
    ) -> PolicyAssignment:
        key = (
            organization_id,
            workflow_policy_id,
            workflow_policy_version,
            source_id,
            asset_id,
            input_kind,
        )
        try:
            return self._assignments[key]
        except KeyError as exc:
            raise ValueError("L2-M04-POLICY-ASSIGNMENT-NOT-FOUND") from exc


__all__ = ["AssignmentKey", "StaticPolicyCatalog"]
