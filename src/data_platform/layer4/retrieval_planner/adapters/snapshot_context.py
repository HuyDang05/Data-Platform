"""Translate exact accepted M04 head/receipt facts into immutable bindings."""

from ..domain.errors import PlannerError, ReasonCode
from ..domain.values import SelectorMode, SnapshotBinding, validate_bindings
from ..public.v1.planning import SnapshotBindingV1


def to_snapshot_binding(value: SnapshotBindingV1) -> SnapshotBinding:
    if value.selector_mode == "CURRENT" and not value.head_token:
        raise PlannerError(
            ReasonCode.SNAPSHOT_UNUSABLE,
            "CURRENT binding requires an accepted head token",
            "L3_M04",
        )
    return SnapshotBinding(
        binding_ref=value.binding_ref,
        organization_id=value.organization_id,
        scope_key=value.scope_key,
        selector_mode=SelectorMode(value.selector_mode),
        manifest_id=value.manifest_id,
        manifest_version=value.manifest_version,
        manifest_checksum=value.manifest_checksum,
        receipt_id=value.receipt_id,
        receipt_checksum=value.receipt_checksum,
        head_token=value.head_token,
        projection_versions=tuple(sorted(value.store_projection_versions.items())),
    )


def to_snapshot_bindings(
    organization_id: str, values: tuple[SnapshotBindingV1, ...]
) -> tuple[SnapshotBinding, ...]:
    bindings = tuple(
        sorted((to_snapshot_binding(item) for item in values), key=lambda item: item.scope_key)
    )
    validate_bindings(organization_id, bindings)
    return bindings


__all__ = ["to_snapshot_binding", "to_snapshot_bindings"]
