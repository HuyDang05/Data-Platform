"""M05 V2 public reader adapter and endpoint completeness proof."""

from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    EntityResolutionBatchPageV2,
)


def complete_endpoint_index(page: EntityResolutionBatchPageV2) -> dict[str, tuple[str, str]]:
    index: dict[str, tuple[str, str]] = {}
    for snapshot in page.snapshots:
        if snapshot.entity_id in index:
            raise ValueError("duplicate entity snapshot in sealed batch page")
        index[snapshot.entity_id] = (snapshot.entity_type, snapshot.snapshot_checksum)
    for relation in page.relations:
        if relation.source_entity_id not in index or relation.target_entity_id not in index:
            raise ValueError("relation endpoint is absent from the exact sealed batch page")
    return index


__all__ = ["complete_endpoint_index"]
