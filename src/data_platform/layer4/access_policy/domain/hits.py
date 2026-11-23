"""Metadata-only hit authorization."""

from __future__ import annotations

from dataclasses import dataclass

from .grants import GrantSet


@dataclass(frozen=True, slots=True)
class HitMetadata:
    hit_id: str
    organization_id: str
    scope: str
    manifest_id: str
    classification: str
    source_id: str | None
    asset_id: str | None
    field_ids: tuple[str, ...]
    context_fingerprint: str


def authorize_hit(
    hit: HitMetadata,
    *,
    organization_id: str,
    fingerprint: str,
    grants: GrantSet,
    manifests: tuple[str, ...],
) -> tuple[bool, str]:
    checks = (
        (hit.organization_id == organization_id, "HIT_ORGANIZATION_DENIED"),
        (hit.context_fingerprint == fingerprint, "HIT_CONTEXT_MISMATCH"),
        (hit.scope in grants.scopes, "HIT_SCOPE_DENIED"),
        (not manifests or hit.manifest_id in manifests, "HIT_MANIFEST_DENIED"),
        (
            not grants.classifications or hit.classification in grants.classifications,
            "HIT_CLASSIFICATION_DENIED",
        ),
        (not grants.source_ids or hit.source_id in grants.source_ids, "HIT_SOURCE_DENIED"),
        (not grants.asset_ids or hit.asset_id in grants.asset_ids, "HIT_ASSET_DENIED"),
        (not grants.field_ids or set(hit.field_ids).issubset(grants.field_ids), "HIT_FIELD_DENIED"),
    )
    for allowed, reason in checks:
        if not allowed:
            return False, reason
    return True, "HIT_ALLOWED"
