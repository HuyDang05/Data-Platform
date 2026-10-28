import pytest

from data_platform.layer2.cleaning_normalization.infrastructure.policy_catalog import (
    StaticPolicyCatalog,
)


def test_policy_catalog_fails_closed_without_exact_assignment() -> None:
    catalog = StaticPolicyCatalog({})
    with pytest.raises(ValueError, match="ASSIGNMENT-NOT-FOUND"):
        catalog.resolve("org", "workflow", "1", "source", "asset", "RAW_ENVELOPE_BATCH")
