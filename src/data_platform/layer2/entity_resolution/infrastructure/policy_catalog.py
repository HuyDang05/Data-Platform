from data_platform.layer2.entity_resolution.public.v1 import EntityResolutionPolicyV1


class InMemoryPolicyCatalog:
    def __init__(self) -> None:
        self.assignments: dict[tuple[str, str, str], EntityResolutionPolicyV1] = {}

    def assign(
        self,
        organization_id: str,
        input_root: str,
        segment_id: str,
        policy: EntityResolutionPolicyV1,
    ) -> None:
        key = (organization_id, input_root, segment_id)
        existing = self.assignments.get(key)
        if existing is not None and existing != policy:
            raise ValueError("policy assignment is immutable")
        self.assignments[key] = policy

    def resolve(
        self, organization_id: str, input_root: str, segment_id: str
    ) -> EntityResolutionPolicyV1:
        try:
            return self.assignments[(organization_id, input_root, segment_id)]
        except KeyError as error:
            raise ValueError("L2-M05-POLICY-NOT-FOUND") from error
