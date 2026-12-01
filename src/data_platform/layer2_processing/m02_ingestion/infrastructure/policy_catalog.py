"""Immutable M02 policy catalog."""

from data_platform.layer2_processing.m02_ingestion.domain import IngestionPolicy
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    BindingError,
)


class StaticIngestionPolicyCatalog:
    def __init__(self, policies: dict[str, IngestionPolicy] | None = None) -> None:
        default = IngestionPolicy()
        self._policies = policies or {default.version: default, "1.0": default}

    def resolve(self, _policy_id: str, policy_version: str) -> IngestionPolicy:
        policy = self._policies.get(policy_version)
        if policy is None:
            raise BindingError("L2-M02-POLICY-UNSUPPORTED")
        return policy


__all__ = ["StaticIngestionPolicyCatalog"]
