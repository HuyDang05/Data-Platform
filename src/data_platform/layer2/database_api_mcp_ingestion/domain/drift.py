"""Bounded, non-mutating BSON shape comparison."""

import hashlib
from collections import defaultdict
from dataclasses import dataclass

from .bson_values import BsonValue


@dataclass(frozen=True, slots=True)
class DriftObservation:
    drift_class: str
    field_path: str | None
    field_path_hash: str
    prior_type_signature: str | None
    current_type_signature: str | None
    affected_record_count: int
    first_ordinal: int
    last_ordinal: int


def shape(value: BsonValue, prefix: str = "") -> dict[str, str]:
    result: dict[str, str] = {}
    if value.tag != "DOCUMENT":
        return result
    for key, item in value.entries:
        path = f"{prefix}.{key}" if prefix else key
        result[path] = item.tag
        if item.tag == "DOCUMENT":
            result.update(shape(item, path))
    return result


def detect_drift(
    documents: tuple[BsonValue, ...],
    prior: dict[str, str] | None,
    *,
    limit: int = 1000,
) -> tuple[DriftObservation, ...]:
    if not documents:
        return ()
    shapes = [shape(document) for document in documents]
    baseline = prior if prior is not None else shapes[0]
    grouped: dict[tuple[str, str | None, str | None], list[int]] = defaultdict(list)
    all_paths = set(baseline)
    for observed in shapes:
        all_paths.update(observed)
    for ordinal, observed in enumerate(shapes):
        for path in all_paths:
            before, current = baseline.get(path), observed.get(path)
            if before is None and current is not None:
                grouped[(path, None, current)].append(ordinal)
            elif before is not None and current is None:
                grouped[(path, before, None)].append(ordinal)
            elif before != current:
                grouped[(path, before, current)].append(ordinal)
    output: list[DriftObservation] = []
    ordered_groups = sorted(
        grouped.items(),
        key=lambda item: (item[0][0], item[0][1] or "", item[0][2] or ""),
    )
    for (path, before, current), ordinals in ordered_groups[:limit]:
        classification = (
            "FIELD_ADDED"
            if before is None
            else "FIELD_REMOVED"
            if current is None
            else "TYPE_CHANGED"
        )
        output.append(
            DriftObservation(
                classification,
                path if len(path) <= 1024 else None,
                hashlib.sha256(path.encode()).hexdigest(),
                before,
                current,
                len(ordinals),
                min(ordinals),
                max(ordinals),
            )
        )
    signatures = {tuple(sorted(item.items())) for item in shapes}
    if len(signatures) > 1 and len(output) < limit:
        output.append(
            DriftObservation(
                "MIXED_SHAPE",
                None,
                hashlib.sha256(b"MIXED_SHAPE").hexdigest(),
                None,
                None,
                len(documents),
                0,
                len(documents) - 1,
            )
        )
    return tuple(output)


__all__ = ["DriftObservation", "detect_drift", "shape"]
