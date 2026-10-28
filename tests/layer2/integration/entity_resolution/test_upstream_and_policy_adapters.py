# ruff: noqa: E501

import pytest

from data_platform.layer2.entity_resolution.infrastructure import InMemoryPolicyCatalog
from data_platform.layer2.entity_resolution.public.v1 import EntityResolutionPolicyV1


def test_policy_assignment_is_exact_and_immutable() -> None:
    catalog = InMemoryPolicyCatalog()
    policy = EntityResolutionPolicyV1(policy_id="p", policy_version="1", policy_checksum="a" * 64, blocking_version="1", feature_version="1", conflict_version="1", threshold_version="1", survivorship_version="1")
    catalog.assign("org-a", "b" * 64, "customer", policy)
    assert catalog.resolve("org-a", "b" * 64, "customer") == policy
    with pytest.raises(ValueError):
        catalog.resolve("org-b", "b" * 64, "customer")
    with pytest.raises(ValueError):
        catalog.assign("org-a", "b" * 64, "customer", policy.model_copy(update={"policy_version": "2"}))
