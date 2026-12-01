from typing import Any, Protocol

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import EntityResolutionPolicyV1


class PolicyCatalog(Protocol):
    def resolve(
        self, organization_id: str, input_root: str, segment_id: str
    ) -> EntityResolutionPolicyV1: ...

    def resolve_runtime(
        self,
        organization_id: str,
        *,
        mapping_policy_id: str,
        mapping_policy_version: str,
        input_kind: str,
        source_id: str,
        asset_id: str,
        normalization_policy_root: str | None = None,
        effective_at: str | None = None,
    ) -> Any: ...

    def list_policies(self, organization_id: str) -> list[dict[str, Any]]: ...
    def list_assignments(self, organization_id: str) -> list[dict[str, Any]]: ...
    def list_promotions(self, organization_id: str) -> list[dict[str, Any]]: ...
