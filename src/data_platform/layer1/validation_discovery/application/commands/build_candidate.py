"""Streaming canonical candidate assembly."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from ...domain.canonicalization import canonical_json, canonical_structure, fingerprint
from ...domain.classification import classify
from ...domain.manifests import ManifestCandidate, StructureLocation
from ..ports.artefacts import ArtefactPort


def build_candidate(
    *,
    candidate_id: UUID,
    source_id: UUID,
    config_version_id: UUID,
    discovery_run_id: UUID,
    items: list[dict[str, object]],
    previous: list[dict[str, object]] | None,
    created_at: datetime,
    artefacts: ArtefactPort,
    config_changed: bool = False,
    provenance: dict[str, object] | None = None,
    policy_version: str = "",
) -> ManifestCandidate:
    ordered = canonical_structure(items)
    payload = canonical_json(ordered)
    checksum = fingerprint(ordered)
    if len(payload) <= 10 * 1024 * 1024:
        location = StructureLocation(len(payload), checksum, inline=payload)
    else:
        uri = artefacts.put_immutable((payload,), checksum)
        location = StructureLocation(len(payload), checksum, artefact_uri=uri)
    diff = classify(previous, ordered, config_changed=config_changed)
    return ManifestCandidate(
        candidate_id,
        source_id,
        config_version_id,
        discovery_run_id,
        location,
        checksum,
        diff.change_type,
        created_at,
        provenance=provenance,
        policy_version=policy_version,
    )
