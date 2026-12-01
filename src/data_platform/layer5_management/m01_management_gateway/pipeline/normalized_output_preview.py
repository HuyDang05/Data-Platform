"""Operator-facing projection of terminal M04 normalized outputs.

M04 seals each normalized batch into immutable 500-output pages.  The
management console needs to show what those outputs actually contain (field
states, canonical values, document elements) without re-implementing M04
semantics, so this module only *projects* the public v1 contracts: every value
shown is taken verbatim from ``NormalizedRecordV1``/``NormalizedArtifactV1``.
"""

from __future__ import annotations

import base64
import binascii
import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from typing import Any

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizedArtifactV1,
    NormalizedFieldV1,
    NormalizedOutputV1,
    NormalizedRecordV1,
    NormalizedValueV1,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)

PREVIEW_MAX_PAGE_SIZE = 100
_TEXT_KINDS = {"TEXT", "EMAIL", "PHONE", "CUSTOMER_CODE", "ENUM"}


def encode_preview_cursor(page_cursor: str | None, offset: int, position: int) -> str:
    """Encode an M04 page cursor plus the offset inside that 500-output page."""
    body = json.dumps({"c": page_cursor, "o": offset, "p": position}, separators=(",", ":"))
    return base64.urlsafe_b64encode(body.encode()).decode().rstrip("=")


def decode_preview_cursor(cursor: str | None) -> tuple[str | None, int, int]:
    if cursor is None:
        return None, 0, 0
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        body = json.loads(base64.urlsafe_b64decode(padded.encode()))
        page_cursor = body["c"]
        offset = int(body["o"])
        position = int(body["p"])
    except (ValueError, KeyError, TypeError, binascii.Error) as error:
        raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422) from error
    if (page_cursor is not None and not isinstance(page_cursor, str)) or offset < 0 or position < 0:
        raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422)
    return page_cursor, offset, position


def display_value(value: NormalizedValueV1 | None) -> Any:
    """Render a canonical typed value as plain JSON for display."""
    if value is None:
        return None
    kind = str(value.kind)
    if kind == "ARRAY":
        return [display_value(item) for item in value.items or ()]
    if kind == "OBJECT":
        return {key: display_value(item) for key, item in value.entries or ()}
    if kind == "MONEY":
        return f"{value.value} {value.currency}"
    if kind == "QUANTITY":
        return f"{value.value} {value.unit}"
    return value.value


def project_field(field: NormalizedFieldV1) -> dict[str, Any]:
    return {
        "field_id": field.field_id,
        "canonical_path": field.canonical_path,
        "state": str(field.state),
        "value_kind": None if field.value is None else str(field.value.kind),
        "display_value": display_value(field.value),
        "empty_subtype": None if field.empty_subtype is None else str(field.empty_subtype),
        "mapping_rule_id": field.mapping_rule_id,
        "transformation_reason": field.transformation_reason,
        "source_paths": sorted({item.source_path for item in field.evidence}),
        "evidence_count": len(field.evidence),
        "event_count": len(field.event_ids),
        "observation_count": len(field.observation_ids),
    }


def _element_text(fields: Iterable[NormalizedFieldV1]) -> str:
    parts = [
        str(item.value.value)
        for item in fields
        if item.value is not None
        and str(item.value.kind) in _TEXT_KINDS
        and isinstance(item.value.value, str)
    ]
    return " ".join(parts)


def project_output(output: NormalizedOutputV1, position: int) -> dict[str, Any]:
    states = Counter(str(item.state) for item in output.fields)
    projected: dict[str, Any] = {
        "position": position,
        "output_id": output.output_id,
        "message_type": output.message_type,
        "output_version": output.output_version,
        "completeness": str(output.completeness),
        "created_at": output.created_at.isoformat(),
        "output_checksum": output.output_checksum,
        "lineage_root": output.lineage_root,
        "observation_root": output.observation_root,
        "predecessor_output_id": output.predecessor_output_id,
        "normalization_policy": (
            f"{output.policy_binding.normalization_policy_id}"
            f"@{output.policy_binding.normalization_policy_version}"
        ),
        "mapping_policy": (
            f"{output.policy_binding.mapping_policy_id}"
            f"@{output.policy_binding.mapping_policy_version}"
        ),
        "input_kind": str(output.input_binding.input_kind),
        "field_count": len(output.fields),
        "state_counts": dict(sorted(states.items())),
        "fields": [project_field(item) for item in output.fields],
        "review_reasons": [item.model_dump(mode="json") for item in output.review_reasons],
        "raw": output.model_dump(mode="json"),
    }
    if isinstance(output, NormalizedRecordV1):
        projected.update(
            source_record_id=output.source_record_id,
            rejected=output.rejected,
            rejection_codes=list(output.rejection_codes),
            duplicate_group_ids=list(output.duplicate_group_ids),
            values={
                item.canonical_path: (display_value(item.value) if item.value is not None else None)
                for item in output.fields
            },
        )
    elif isinstance(output, NormalizedArtifactV1):
        projected.update(
            document_version_id=output.document_version_id,
            element_count=len(output.elements),
            elements=[
                {
                    "document_element_id": str(element.document_element_id),
                    "element_kind": str(element.element_kind),
                    "reading_order": element.reading_order,
                    "parent_element_id": (
                        None
                        if element.parent_element_id is None
                        else str(element.parent_element_id)
                    ),
                    "table_row": element.table_row,
                    "table_column": element.table_column,
                    "citation_locator_id": str(element.citation_locator_id),
                    "text": _element_text(element.fields),
                    "fields": [project_field(item) for item in element.fields],
                }
                for element in output.elements
            ],
        )
    return projected


def _source_identifier(output: NormalizedOutputV1) -> str | None:
    """Business identifier (``/source_id``) of a record, for example lists."""
    if not isinstance(output, NormalizedRecordV1):
        return None
    return next(
        (
            str(item.value.value)
            for item in output.fields
            if item.canonical_path == "/source_id"
            and item.value is not None
            and item.value.value is not None
        ),
        None,
    )


class BatchSummary:
    """Whole-batch field-state statistics accumulated page by page."""

    def __init__(self) -> None:
        self.output_count = 0
        self.completeness: Counter[str] = Counter()
        self.rejected = 0
        self.rejection_codes: Counter[str] = Counter()
        self.duplicate_flagged = 0
        self.duplicate_primary = 0
        self.review_reasons: Counter[tuple[str, str, str]] = Counter()
        self.review_examples: dict[tuple[str, str, str], list[str]] = {}
        self.element_kinds: Counter[str] = Counter()
        self.element_count = 0
        self.text_characters = 0
        self._states: defaultdict[str, Counter[str]] = defaultdict(Counter)
        self._kinds: defaultdict[str, Counter[str]] = defaultdict(Counter)
        self._rules: dict[str, tuple[str | None, tuple[str, ...]]] = {}
        self._samples: dict[str, Any] = {}

    def _field(self, field: NormalizedFieldV1) -> None:
        path = field.canonical_path
        self._states[path][str(field.state)] += 1
        if field.value is not None:
            self._kinds[path][str(field.value.kind)] += 1
            self._samples.setdefault(path, display_value(field.value))
        self._rules.setdefault(
            path,
            (field.mapping_rule_id, tuple(sorted({item.source_path for item in field.evidence}))),
        )

    def add(self, output: NormalizedOutputV1) -> None:
        self.output_count += 1
        self.completeness[str(output.completeness)] += 1
        for reason in output.review_reasons:
            key = (
                reason.code,
                reason.canonical_path or reason.source_path or "",
                reason.expected_type or "",
            )
            self.review_reasons[key] += 1
            examples = self.review_examples.setdefault(key, [])
            identifier = _source_identifier(output)
            if identifier is not None and len(examples) < 5:
                examples.append(identifier)
        if isinstance(output, NormalizedRecordV1):
            self.rejected += int(output.rejected)
            self.rejection_codes.update(output.rejection_codes)
            self.duplicate_flagged += int(bool(output.duplicate_group_ids))
            self.duplicate_primary += int(
                bool(output.duplicate_group_ids)
                and not any(item.code.startswith("DUPLICATE_") for item in output.review_reasons)
            )
            for field in output.fields:
                self._field(field)
        elif isinstance(output, NormalizedArtifactV1):
            for element in output.elements:
                self.element_count += 1
                self.element_kinds[str(element.element_kind)] += 1
                self.text_characters += len(_element_text(element.fields))
                for field in element.fields:
                    self._field(field)

    def as_dict(self) -> dict[str, Any]:
        observations = sum(
            sum(counter.values()) for counter in self._states.values()
        )  # total field observations across the batch
        fields = []
        for path in sorted(self._states):
            states = self._states[path]
            total = sum(states.values())
            mapping_rule_id, source_paths = self._rules.get(path, (None, ()))
            fields.append(
                {
                    "canonical_path": path,
                    "total": total,
                    "valid": states.get("VALID", 0),
                    "valid_ratio": round(states.get("VALID", 0) / total, 4) if total else 0.0,
                    "state_counts": dict(sorted(states.items())),
                    "value_kinds": dict(sorted(self._kinds[path].items())),
                    "mapping_rule_id": mapping_rule_id,
                    "source_paths": list(source_paths),
                    "sample_value": self._samples.get(path),
                }
            )
        return {
            "output_count": self.output_count,
            "field_observation_count": observations,
            "completeness": dict(sorted(self.completeness.items())),
            "rejected": self.rejected,
            "rejection_codes": dict(sorted(self.rejection_codes.items())),
            "duplicate_flagged": self.duplicate_flagged,
            "duplicate_primary": self.duplicate_primary,
            "review_reasons": [
                {
                    "code": code,
                    "path": path or None,
                    "expected_type": expected or None,
                    "count": count,
                    "examples": self.review_examples.get((code, path, expected), []),
                }
                for (code, path, expected), count in sorted(
                    self.review_reasons.items(), key=lambda item: (-item[1], item[0])
                )
            ],
            "element_count": self.element_count,
            "element_kinds": dict(sorted(self.element_kinds.items())),
            "text_characters": self.text_characters,
            "fields": fields,
        }


__all__ = [
    "PREVIEW_MAX_PAGE_SIZE",
    "BatchSummary",
    "decode_preview_cursor",
    "display_value",
    "encode_preview_cursor",
    "project_field",
    "project_output",
]
