"""Immutable policy assignment lookup port."""

from dataclasses import dataclass
from typing import Protocol

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    MappingPolicyV1,
    NormalizationPolicyV1,
)


@dataclass(frozen=True, slots=True)
class PolicyAssignment:
    normalization: NormalizationPolicyV1
    mapping: MappingPolicyV1


class PolicyCatalog(Protocol):
    def resolve(
        self,
        organization_id: str,
        workflow_policy_id: str,
        workflow_policy_version: str,
        source_id: str,
        asset_id: str,
        input_kind: str,
        *,
        asset_name: str | None = None,
    ) -> PolicyAssignment:
        """``asset_name`` is the provider asset (e.g. Mongo collection) name, if known."""
        ...

    def record_schema_observation(
        self,
        organization_id: str,
        run_id: str,
        source_id: str,
        asset_id: str,
        records: tuple[dict[str, str], ...],
    ) -> str | None: ...


__all__ = ["PolicyAssignment", "PolicyCatalog"]
