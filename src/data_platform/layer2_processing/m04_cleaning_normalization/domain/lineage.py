"""Deterministic transformation event and lineage builders."""

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    LineageEdgeV1,
    TransformationEventV1,
    TransformationLineageV1,
)

from .canonicalization import checksum


def build_event(
    *,
    field_id: str,
    rule_id: str,
    rule_version: str,
    reason_code: str,
    ordinal: int,
    before_checksum: str,
    after_checksum: str,
    contributor_ids: tuple[str, ...] = (),
) -> TransformationEventV1:
    material = {
        "field_id": field_id,
        "rule_id": rule_id,
        "rule_version": rule_version,
        "reason_code": reason_code,
        "ordinal": ordinal,
        "before_checksum": before_checksum,
        "after_checksum": after_checksum,
        "contributor_ids": tuple(sorted(contributor_ids)),
    }
    event_id = checksum("L2-M04-EVENT-ID-V1", material)
    return TransformationEventV1(
        event_id=event_id,
        field_id=field_id,
        rule_id=rule_id,
        rule_version=rule_version,
        reason_code=reason_code,
        ordinal=ordinal,
        before_checksum=before_checksum,
        after_checksum=after_checksum,
        contributor_ids=tuple(sorted(contributor_ids)),
        event_checksum=checksum("L2-M04-EVENT-V1", material),
    )


def build_lineage(
    events: tuple[TransformationEventV1, ...], edges: tuple[LineageEdgeV1, ...]
) -> TransformationLineageV1:
    ordered_events = tuple(
        sorted(events, key=lambda item: (item.field_id, item.ordinal, item.event_id))
    )
    ordered_edges = tuple(
        sorted(edges, key=lambda item: (item.source_node_id, item.target_node_id, item.ordinal))
    )
    material = {
        "events": [item.event_checksum for item in ordered_events],
        "edges": [item.model_dump() for item in ordered_edges],
    }
    return TransformationLineageV1(
        event_ids=tuple(item.event_id for item in ordered_events),
        edges=ordered_edges,
        lineage_root=checksum("L2-M04-LINEAGE-ROOT-V1", material),
    )


__all__ = ["build_event", "build_lineage"]
