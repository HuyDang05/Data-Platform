"""SEMANTIC_TEXT context header from *accepted* M06 artifacts (template, no model).

The header is generated text: it is cited as ``GENERATED_LABEL`` (never as
source evidence), counts toward the chunk token budget and records the exact
M06 artifacts it was derived from as semantic dependencies.  Review-required,
rejected or superseded results never reach it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class AcceptedArtifact:
    """An accepted M06 artifact body (JSON) with its payload value, if any."""

    reference: dict[str, Any]
    body: dict[str, Any]
    payload: Any = None

    @property
    def semantic_key(self) -> str:
        return str(self.body.get("semantic_key") or "")

    @property
    def subject_kind(self) -> str:
        return str((self.body.get("subject") or {}).get("kind") or "")

    @property
    def subject_object_id(self) -> str | None:
        reference = (self.body.get("subject") or {}).get("reference") or {}
        value = reference.get("object_id")
        return None if value is None else str(value)

    def exact_ref(self) -> dict[str, Any]:
        """The same exact identity M06 publishes for its artifacts."""
        return {
            "owner": "L2-M06",
            "kind": "SEMANTIC_ARTIFACT",
            "organization_id": self.reference["organization_id"],
            "object_id": self.reference["artifact_id"],
            "version": int(self.reference["version"]),
            "schema_name": "data-platform.l2.m06.semantic-artifact",
            "schema_version": "1.0",
            "checksum": self.reference["checksum"],
        }


@dataclass(frozen=True, slots=True)
class SemanticHeader:
    lines: tuple[str, ...]
    dependencies: tuple[dict[str, Any], ...]
    labels: Mapping[str, Any]

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def _value(payload: Any, key: str = "value") -> Any:
    if isinstance(payload, dict):
        return payload.get(key)
    return payload


def document_artifacts(
    artifacts: Sequence[AcceptedArtifact], *, output_id: str, single_document: bool
) -> list[AcceptedArtifact]:
    """Accepted artifacts about one document (mentions belong to a lone document)."""
    selected: list[AcceptedArtifact] = []
    for item in artifacts:
        about_document = item.subject_kind == "DOCUMENT" and item.subject_object_id == output_id
        lone_mention = item.subject_kind == "DOCUMENT_MENTION" and single_document
        if about_document or lone_mention:
            selected.append(item)
    return selected


def build_semantic_header(
    artifacts: Sequence[AcceptedArtifact], config: Mapping[str, Any]
) -> SemanticHeader:
    document_types: dict[str, str] = dict(config.get("document_types", {}))
    topic_labels: dict[str, str] = dict(config.get("topics", {}))
    claim_labels: dict[str, str] = dict(config.get("claims", {}))
    mention_labels: dict[str, str] = dict(config.get("mention_types", {}))
    used: dict[str, AcceptedArtifact] = {}
    document_type: str | None = None
    topics: set[str] = set()
    claims: set[str] = set()
    policies: set[str] = set()
    mentions: Counter[tuple[str, str]] = Counter()
    for item in sorted(
        artifacts, key=lambda value: (value.semantic_key, value.reference["artifact_id"])
    ):
        key = item.semantic_key
        if key == "document.type":
            code = _value(item.payload)
            if isinstance(code, str) and document_type is None:
                document_type = code
                used[item.reference["artifact_id"]] = item
        elif key.startswith("document.topic."):
            code = _value(item.payload)
            if isinstance(code, str):
                topics.add(code)
                used[item.reference["artifact_id"]] = item
        elif key.startswith("document.claim."):
            predicate = item.body.get("predicate")
            polarity = item.body.get("polarity") or "POSITIVE"
            if isinstance(predicate, str):
                claims.add(f"{predicate}:{polarity}")
                used[item.reference["artifact_id"]] = item
        elif key.startswith("document.policy_reference."):
            code = _value(item.payload, "policy_code") or (
                ((item.body.get("object_subject") or {}).get("reference") or {}).get("object_id")
            )
            if isinstance(code, str):
                policies.add(code)
                used[item.reference["artifact_id"]] = item
        elif key.startswith("document.mention."):
            mention_type = str(item.body.get("mention_type") or "UNRESOLVED_IDENTIFIER")
            link_state = str(item.body.get("link_state") or "UNLINKED")
            mentions[(mention_type, link_state)] += 1
            used[item.reference["artifact_id"]] = item
    lines: list[str] = []
    if document_type is not None:
        lines.append(f"Loại tài liệu: {document_types.get(document_type, document_type)}")
    if topics:
        lines.append(
            "Chủ đề: " + "; ".join(topic_labels.get(code, code) for code in sorted(topics))
        )
    if claims:
        lines.append(
            "Nhận định: " + "; ".join(claim_labels.get(code, code) for code in sorted(claims))
        )
    if policies:
        lines.append("Chính sách liên quan: " + ", ".join(sorted(policies)))
    if mentions:
        parts = []
        for (mention_type, link_state), count in sorted(mentions.items()):
            label = mention_labels.get(mention_type, mention_type.lower())
            state = " (đã liên kết)" if link_state == "LINKED" else ""
            parts.append(f"{label}: {count}{state}")
        lines.append("Thực thể được nhắc: " + "; ".join(parts))
    if lines:
        lines.insert(0, f"[{config.get('title', 'Ngữ cảnh đã kiểm chứng')}]")
    ordered = sorted(used.values(), key=lambda value: value.reference["artifact_id"])
    return SemanticHeader(
        tuple(lines),
        tuple(item.exact_ref() for item in ordered),
        {
            "document_type": document_type,
            "topics": sorted(topics),
            "claims": sorted(claims),
            "policies": sorted(policies),
            "mentions": {
                f"{kind}:{state}": count for (kind, state), count in sorted(mentions.items())
            },
        },
    )


def fit_header(header: SemanticHeader, *, max_tokens: int, count: Any) -> SemanticHeader:
    """Drop trailing context lines until the header fits its token budget."""
    lines = list(header.lines)
    while lines and count("\n".join(lines)) > max_tokens:
        lines.pop()
    if len(lines) == 1:  # a title without any context line carries nothing
        lines = []
    return SemanticHeader(tuple(lines), header.dependencies if lines else (), header.labels)


__all__ = [
    "AcceptedArtifact",
    "SemanticHeader",
    "build_semantic_header",
    "document_artifacts",
    "fit_header",
]
