import pytest

from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.adapters.m01_curated import (
    M01CuratedAdapter,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.adapters.m02_vector import (
    M02VectorAdapter,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.adapters.m03_graph import (
    M03GraphAdapter,
)
from data_platform.layer3_storage.m04_metadata_lineage.ports.store_writers import (
    StorePageCommand,
    StoreVerification,
)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("adapter_type", "module"),
    [
        (M01CuratedAdapter, "L3-M01"),
        (M02VectorAdapter, "L3-M02"),
        (M03GraphAdapter, "L3-M03"),
    ],
)
def test_commit_before_checkpoint_replay_has_zero_duplicate_effects(
    adapter_type: type, module: str
) -> None:
    committed: dict[tuple[str, int], tuple[int, str]] = {}
    visible: dict[str, int] = {}

    def apply(command: StorePageCommand) -> None:
        committed.setdefault(
            (command.route_key, command.page_number),
            (command.expected_item_count, command.expected_item_root),
        )

    def verify(command: StorePageCommand) -> StoreVerification:
        count, root = committed[(command.route_key, command.page_number)]
        return StoreVerification(module, "VERIFIED", count, root)  # type: ignore[arg-type]

    def publish(
        organization_id: str,
        scope_key: str,
        manifest_id: str,
        manifest_version: int,
        receipt_checksum: str,
    ) -> int:
        del organization_id, manifest_id, receipt_checksum
        visible[scope_key] = max(visible.get(scope_key, 0), manifest_version)
        return visible[scope_key]

    adapter = adapter_type(apply_page=apply, verify_page=verify, apply_visibility=publish)
    command = StorePageCommand("org-a", "route-a", 7, "a" * 64, 3, "b" * 64)

    adapter.apply_page(command)  # store committed; catalog checkpoint is imagined to crash here
    adapter.apply_page(command)  # reconciliation replays the same exact page
    result = adapter.verify_page(command)

    assert len(committed) == 1
    assert (result.item_count, result.item_root, result.state) == (3, "b" * 64, "VERIFIED")
    assert adapter.apply_visibility("org-a", "scope-a", "manifest-a", 2, "c" * 64) == 2
    assert adapter.apply_visibility("org-a", "scope-a", "manifest-a", 1, "d" * 64) == 2


def test_store_verification_cannot_be_attributed_to_another_module() -> None:
    command = StorePageCommand("org-a", "route-a", 1, "a" * 64, 1, "b" * 64)
    adapter = M01CuratedAdapter(
        apply_page=lambda _: None,
        verify_page=lambda _: StoreVerification("L3-M02", "VERIFIED", 1, "b" * 64),
        apply_visibility=lambda *_: 1,
    )
    with pytest.raises(ValueError, match="STORE_VERIFICATION_MODULE_MISMATCH"):
        adapter.verify_page(command)
