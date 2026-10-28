from typing import Protocol

from data_platform.layer2.entity_resolution.public.v1 import EntityResolutionPolicyV1


class PolicyCatalog(Protocol):
    def resolve(
        self, organization_id: str, input_root: str, segment_id: str
    ) -> EntityResolutionPolicyV1: ...
