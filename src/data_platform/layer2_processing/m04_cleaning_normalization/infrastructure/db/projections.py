"""Safe metadata-only persistence projections."""

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import NormalizedFieldV1


def field_index_projection(field: NormalizedFieldV1) -> dict[str, object]:
    return {
        "identity": field.field_id,
        "path": field.canonical_path,
        "state": field.state.value,
        "kind": None if field.value is None else field.value.kind.value,
        "checksum": field.field_checksum,
        "evidence_count": len(field.evidence),
        "event_count": len(field.event_ids),
        "observation_count": len(field.observation_ids),
    }


__all__ = ["field_index_projection"]
