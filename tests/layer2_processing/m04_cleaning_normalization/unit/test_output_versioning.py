from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db import (
    InMemoryNormalizationStore,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import OutputVersionReceipt


def test_output_version_replay_is_idempotent_and_policy_change_links_predecessor() -> None:
    store = InMemoryNormalizationStore()
    assert store.resolve_output_version("org", "a" * 64, "b" * 64) == (1, None)
    store.put_output_version(
        OutputVersionReceipt(
            organization_id="org",
            lineage_key="a" * 64,
            output_id="1" * 64,
            output_version=1,
            policy_binding_digest="b" * 64,
            output_checksum="c" * 64,
        )
    )

    assert store.resolve_output_version("org", "a" * 64, "b" * 64) == (1, None)
    assert store.resolve_output_version("org", "a" * 64, "d" * 64) == (2, "1" * 64)

    store.put_output_version(
        OutputVersionReceipt(
            organization_id="org",
            lineage_key="a" * 64,
            output_id="2" * 64,
            output_version=2,
            policy_binding_digest="d" * 64,
            output_checksum="e" * 64,
            predecessor_output_id="1" * 64,
        )
    )
    assert store.resolve_output_version("org", "a" * 64, "d" * 64) == (2, "1" * 64)
