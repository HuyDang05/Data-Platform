"""RULE_ONLY semantic extraction over one asset's M04 outputs and the M05 graph.

Every rule comes from the approved, checksum-pinned M06 policy document; this
module never invents field semantics.  Two classes of output are produced:

* deterministic - exact projections of M05 graph facts (relations, mention
  links), exact identifier matches and arithmetic derivations under a pinned
  policy (counts, SLA minutes).  They are machine-accepted (score 10000).
* heuristic - keyword rules over untrusted document text (topics, claims,
  unrecognised document types).  Their score is capped below machine
  acceptance, so they always require review.  This is exactly the work an
  LLM-backed mode is meant to improve later.

The engine returns drafts; versioning, payload storage and sealing belong to
the step command that persists them.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizedArtifactV1,
    NormalizedRecordV1,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    CanonicalEntitySnapshotV2,
    EntityResolutionBatchPageV2,
    ExactEntityMemberRefV2,
    UpstreamEntityRelationRefV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.canonicalization import digest
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import SemanticArtifactKind

DETERMINISTIC = "DETERMINISTIC"
HEURISTIC = "HEURISTIC"
#: Rule and model independently found the same fact with verified evidence.
CORROBORATED = "CORROBORATED"
#: Only the model found it (evidence verified); a human confirms.
MODEL_ONLY = "MODEL_ONLY"
#: The rule fired but the model, having read the document, did not confirm it.
CONFLICT = "CONFLICT"


@dataclass(frozen=True, slots=True)
class DocumentQuestion:
    """What the model is asked about one document (only when rules need help)."""

    organization_id: str
    document_key: str
    lines: tuple[str, ...]
    rule_document_type: str | None
    rule_topics: tuple[str, ...]
    rule_claims: tuple[str, ...]


#: Returns the validated model answer, or ``None`` when no model answer exists
#: (not needed, budget exhausted, provider unavailable) - rules then decide alone.
DocumentAssist = Callable[[DocumentQuestion], dict[str, Any] | None]


@dataclass(frozen=True, slots=True)
class ArtifactDraft:
    """Everything of an artifact except identity, version and timestamps."""

    kind: SemanticArtifactKind
    logical_id: str
    semantic_key: str
    subject: dict[str, Any]
    evidence: tuple[tuple[ExactRefV1, str], ...]
    tier: str
    rule_id: str
    taxonomy_code: str | None = None
    payload_value: Any | None = None
    extra: dict[str, Any] = field(default_factory=dict)
    #: Logical ids of drafts whose final refs become ``fact_refs`` (assessments).
    fact_logical_ids: tuple[str, ...] = ()


@dataclass(slots=True)
class GraphView:
    """The M05 V2 view for one batch, indexed for rule evaluation."""

    members: dict[str, ExactEntityMemberRefV2] = field(default_factory=dict)
    member_entity: dict[str, str] = field(default_factory=dict)
    snapshots: dict[str, CanonicalEntitySnapshotV2] = field(default_factory=dict)
    relations: dict[str, UpstreamEntityRelationRefV2] = field(default_factory=dict)

    def add_page(self, page: EntityResolutionBatchPageV2) -> None:
        for member in page.members:
            self.members[member.member_version_id] = member
        for membership in page.memberships:
            self.members.setdefault(membership.member.member_version_id, membership.member)
            self.member_entity[membership.member.member_version_id] = membership.entity_id
        for snapshot in page.snapshots:
            self.snapshots[snapshot.entity_id] = snapshot
            for membership in snapshot.memberships:
                self.member_entity[membership.member.member_version_id] = snapshot.entity_id
                self.members.setdefault(membership.member.member_version_id, membership.member)
        for relation in page.relations:
            self.relations[relation.relation_id] = relation

    def by_output(self) -> dict[str, list[ExactEntityMemberRefV2]]:
        """Members keyed by the checksum of the exact M04 output they slice."""
        grouped: dict[str, list[ExactEntityMemberRefV2]] = defaultdict(list)
        for member in self.members.values():
            grouped[member.normalized_output.checksum].append(member)
        return grouped


# --- exact references --------------------------------------------------------


def output_ref(output: NormalizedRecordV1 | NormalizedArtifactV1) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M04",
        kind="NORMALIZED_OUTPUT",
        organization_id=output.organization_id,
        object_id=output.output_id,
        version=output.output_version,
        schema_name="data-platform.l2.m04.normalized-output",
        schema_version="1.0",
        checksum=output.output_checksum,
    )


def element_ref(output: NormalizedArtifactV1, element: Any) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M04",
        kind="NORMALIZED_DOCUMENT_ELEMENT",
        organization_id=output.organization_id,
        object_id=str(element.document_element_id),
        version=output.output_version,
        schema_name="data-platform.l2.m04.normalized-document-element",
        schema_version="1.0",
        checksum=element.element_checksum,
    )


def snapshot_ref(snapshot: CanonicalEntitySnapshotV2) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M05",
        kind="ENTITY_SNAPSHOT",
        organization_id=snapshot.organization_id,
        object_id=snapshot.entity_id,
        version=snapshot.snapshot_version,
        schema_name="data-platform.l2.m05.canonical-entity-snapshot",
        schema_version="2.0",
        checksum=snapshot.snapshot_checksum,
    )


def member_ref(member: ExactEntityMemberRefV2) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M05",
        kind="ENTITY_MEMBER",
        organization_id=member.organization_id,
        object_id=member.member_version_id,
        version=1,
        schema_name="data-platform.l2.m05.entity-member",
        schema_version="2.0",
        checksum=member.member_checksum,
    )


def relation_ref(relation: UpstreamEntityRelationRefV2) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M05",
        kind="ENTITY_RELATION",
        organization_id=relation.organization_id,
        object_id=relation.relation_id,
        version=1,
        schema_name="data-platform.l2.m05.entity-relation",
        schema_version="2.0",
        checksum=relation.relation_checksum,
    )


def policy_reference_ref(organization_id: str, code: str) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M06",
        kind="POLICY_REFERENCE",
        organization_id=organization_id,
        object_id=code[:128],
        version=1,
        schema_name="data-platform.l2.m06.policy-reference",
        schema_version="1.0",
        checksum=digest("policy-reference", code),
    )


def _subject(kind: str, reference: ExactRefV1) -> dict[str, Any]:
    return {"kind": kind, "reference": reference}


def _logical(organization_id: str, kind: str, subject_id: str, semantic_key: str) -> str:
    return digest("logical-artifact", [organization_id, kind, subject_id, semantic_key])


# --- values ------------------------------------------------------------------


def _value(output: NormalizedRecordV1 | NormalizedArtifactV1, path: str) -> Any:
    for item in output.fields:
        if item.canonical_path == path and item.value is not None:
            return _plain_value(item.value)
    return None


def _plain_value(value: Any) -> Any:
    kind = str(value.kind)
    if kind == "ARRAY":
        return [_plain_value(item) for item in value.items or ()]
    if kind == "OBJECT":
        return {key: _plain_value(item) for key, item in value.entries or ()}
    return value.value


def _instant(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _element_text(element: Any) -> str:
    for item in element.fields:
        if item.canonical_path == "/text" and item.value is not None:
            text = _plain_value(item.value)
            return text if isinstance(text, str) else ""
    return ""


@dataclass(frozen=True, slots=True)
class _Document:
    output: NormalizedArtifactV1
    elements: tuple[Any, ...]
    text: str
    #: Start offset of each element in ``text``.
    starts: tuple[int, ...]

    @classmethod
    def build(cls, output: NormalizedArtifactV1) -> _Document:
        elements = tuple(sorted(output.elements, key=lambda item: item.reading_order))
        parts: list[str] = []
        starts: list[int] = []
        offset = 0
        for element in elements:
            text = _element_text(element)
            starts.append(offset)
            parts.append(text)
            offset += len(text) + 1
        return cls(output, elements, " ".join(parts), tuple(starts))

    def element_at(self, offset: int) -> Any:
        index = 0
        for position, start in enumerate(self.starts):
            if start <= offset:
                index = position
            else:
                break
        return self.elements[index]


# --- engine ------------------------------------------------------------------


class RuleEngine:
    def __init__(self, policy: dict[str, Any], schema: dict[str, Any]) -> None:
        self._policy = policy
        self._keys = tuple(str(item) for item in schema.get("semantic_keys", ()))
        self._taxonomy = frozenset(str(item) for item in schema.get("taxonomy", ()))
        flags = re.IGNORECASE | re.UNICODE
        self._doc_types = tuple(
            (str(item["code"]), re.compile(str(item["pattern"]), flags))
            for item in policy.get("document_types", ())
        )
        self._topics = tuple(
            (str(item["code"]), tuple(re.compile(str(p), flags) for p in item["patterns"]))
            for item in policy.get("topics", ())
        )
        self._claims = tuple(
            (
                str(item["predicate"]),
                str(item["polarity"]),
                str(item["modality"]),
                tuple(re.compile(str(p), flags) for p in item["patterns"]),
            )
            for item in policy.get("claims", ())
        )
        pattern = policy.get("policy_reference_pattern")
        self._policy_reference = re.compile(str(pattern)) if pattern else None
        self._projected = frozenset(
            str(item) for item in policy.get("relation_projection", {}).get("relation_types", ())
        )
        self._claim_meta = {
            str(item["predicate"]): (str(item["polarity"]), str(item["modality"]))
            for item in policy.get("claims", ())
        }
        assist_policy = dict(policy.get("model_assist", {}))
        self._assist_enabled = bool(assist_policy.get("enabled", False))
        self._call_when = frozenset(
            str(item) for item in assist_policy.get("call_when", ("UNCLASSIFIED",))
        )
        self._assist: DocumentAssist | None = None

    # -- validation -----------------------------------------------------
    def key_allowed(self, semantic_key: str) -> bool:
        for allowed in self._keys:
            if allowed.endswith(".*") and semantic_key.startswith(allowed[:-1]):
                return True
            if semantic_key == allowed:
                return True
        return False

    def taxonomy_allowed(self, code: str | None) -> bool:
        return code is None or code in self._taxonomy

    # -- entry point ----------------------------------------------------
    def run(
        self,
        organization_id: str,
        outputs: Iterable[NormalizedRecordV1 | NormalizedArtifactV1],
        graph: GraphView,
        policy_ref: ExactRefV1,
        assist: DocumentAssist | None = None,
    ) -> list[ArtifactDraft]:
        self._assist = assist if self._assist_enabled else None
        outputs = tuple(outputs)
        output_ids = {item.output_checksum for item in outputs}
        members_by_output = graph.by_output()
        own_entities = {
            graph.member_entity[member.member_version_id]
            for output_id in output_ids
            for member in members_by_output.get(output_id, ())
            if member.member_version_id in graph.member_entity
        }
        drafts: list[ArtifactDraft] = []
        drafts.extend(self._relation_claims(organization_id, graph, own_entities))
        drafts.extend(self._relation_counts(organization_id, graph, own_entities))
        for output in outputs:
            if isinstance(output, NormalizedArtifactV1):
                drafts.extend(self._document(organization_id, output, graph, members_by_output))
            else:
                drafts.extend(
                    self._first_response(
                        organization_id, output, graph, members_by_output, policy_ref
                    )
                )
        return drafts

    # -- graph rules ----------------------------------------------------
    def _relation_claims(
        self, organization_id: str, graph: GraphView, own: set[str]
    ) -> list[ArtifactDraft]:
        drafts: list[ArtifactDraft] = []
        for relation in sorted(graph.relations.values(), key=lambda item: item.relation_id):
            kind = relation.relation_type.value
            if kind not in self._projected or relation.source_entity_id not in own:
                continue
            source = graph.snapshots.get(relation.source_entity_id)
            target = graph.snapshots.get(relation.target_entity_id)
            if source is None or target is None:
                continue
            semantic_key = f"relation.{kind.lower()}"
            drafts.append(
                ArtifactDraft(
                    kind=SemanticArtifactKind.RELATIONSHIP_CLAIM,
                    logical_id=_logical(
                        organization_id, "RELATIONSHIP_CLAIM", relation.relation_id, semantic_key
                    ),
                    semantic_key=semantic_key,
                    subject=_subject("CANONICAL_ENTITY", snapshot_ref(source)),
                    evidence=((relation_ref(relation), "PRIMARY"),),
                    tier=DETERMINISTIC,
                    rule_id="PROJECT_M05_RELATION",
                    extra={
                        "relation_type": kind,
                        "object_subject": _subject("CANONICAL_ENTITY", snapshot_ref(target)),
                        "upstream_relation": relation_ref(relation),
                    },
                )
            )
        return drafts

    def _relation_counts(
        self, organization_id: str, graph: GraphView, own: set[str]
    ) -> list[ArtifactDraft]:
        touching: dict[str, list[UpstreamEntityRelationRefV2]] = defaultdict(list)
        for relation in graph.relations.values():
            touching[relation.source_entity_id].append(relation)
            touching[relation.target_entity_id].append(relation)
        drafts: list[ArtifactDraft] = []
        for rule in self._policy.get("relation_counts", ()):
            for entity_id in sorted(own):
                snapshot = graph.snapshots.get(entity_id)
                if snapshot is None or snapshot.entity_type.value != rule["entity_type"]:
                    continue
                endpoint = "source_entity_id" if rule["direction"] == "OUT" else "target_entity_id"
                matched = sorted(
                    (
                        item
                        for item in touching.get(entity_id, ())
                        if item.relation_type.value == rule["relation_type"]
                        and getattr(item, endpoint) == entity_id
                    ),
                    key=lambda item: item.relation_id,
                )
                semantic_key = str(rule["semantic_key"])
                evidence = (
                    (snapshot_ref(snapshot), "PRIMARY"),
                    *((relation_ref(item), "CORROBORATING") for item in matched[:31]),
                )
                drafts.append(
                    ArtifactDraft(
                        kind=SemanticArtifactKind.ENRICHMENT_VALUE,
                        logical_id=_logical(
                            organization_id, "ENRICHMENT_VALUE", entity_id, semantic_key
                        ),
                        semantic_key=semantic_key,
                        subject=_subject("CANONICAL_ENTITY", snapshot_ref(snapshot)),
                        evidence=evidence,
                        tier=DETERMINISTIC,
                        rule_id="COUNT_M05_RELATIONS",
                        payload_value=len(matched),
                        extra={
                            "value_state": "VALID",
                            "datatype": "INTEGER",
                            "derivation_formula": (
                                f"COUNT({rule['relation_type']} {rule['direction']})"
                            ),
                        },
                    )
                )
        return drafts

    # -- record rules ---------------------------------------------------
    def _record_subject(
        self,
        output: NormalizedRecordV1 | NormalizedArtifactV1,
        graph: GraphView,
        members_by_output: dict[str, list[ExactEntityMemberRefV2]],
    ) -> tuple[dict[str, Any], str]:
        for member in members_by_output.get(output.output_checksum, ()):
            entity_id = graph.member_entity.get(member.member_version_id)
            snapshot = None if entity_id is None else graph.snapshots.get(entity_id)
            if snapshot is not None:
                return _subject("CANONICAL_ENTITY", snapshot_ref(snapshot)), snapshot.entity_id
        return _subject("RECORD", output_ref(output)), output.output_id

    def _first_response(
        self,
        organization_id: str,
        output: NormalizedRecordV1,
        graph: GraphView,
        members_by_output: dict[str, list[ExactEntityMemberRefV2]],
        policy_ref: ExactRefV1,
    ) -> list[ArtifactDraft]:
        rule = self._policy.get("first_response_sla")
        if not rule or output.rejected:
            return []
        if any(_value(output, path) in (None, "") for path in rule.get("required_paths", ())):
            return []
        subject, subject_id = self._record_subject(output, graph, members_by_output)
        start = _instant(_value(output, rule["start_path"]))
        end = _instant(_value(output, rule["end_path"]))
        minutes = None
        if start is not None and end is not None and end >= start:
            minutes = int((end - start).total_seconds() // 60)
        evidence = ((output_ref(output), "PRIMARY"),)
        value_key = "ticket.first_response_minutes"
        value_logical = _logical(organization_id, "ENRICHMENT_VALUE", subject_id, value_key)
        drafts = [
            ArtifactDraft(
                kind=SemanticArtifactKind.ENRICHMENT_VALUE,
                logical_id=value_logical,
                semantic_key=value_key,
                subject=subject,
                evidence=evidence,
                tier=DETERMINISTIC,
                rule_id=str(rule["rule_id"]),
                payload_value=minutes,
                extra={
                    "value_state": "VALID" if minutes is not None else "MISSING",
                    "datatype": "INTEGER",
                    "derivation_formula": (f"MINUTES({rule['end_path']} - {rule['start_path']})"),
                },
            )
        ]
        priority = _value(output, rule["class_path"])
        threshold = rule.get("threshold_minutes", {}).get(str(priority).upper())
        if minutes is None or threshold is None:
            conclusion = "UNKNOWN"
        else:
            conclusion = "WITHIN_SLA" if minutes <= int(threshold) else "BREACHED"
        assessment_key = "ticket.first_response_sla"
        drafts.append(
            ArtifactDraft(
                kind=SemanticArtifactKind.DERIVED_ASSESSMENT,
                logical_id=_logical(
                    organization_id, "DERIVED_ASSESSMENT", subject_id, assessment_key
                ),
                semantic_key=assessment_key,
                subject=subject,
                evidence=evidence,
                tier=DETERMINISTIC,
                rule_id=str(rule["rule_id"]),
                taxonomy_code=conclusion,
                payload_value={
                    "conclusion": conclusion,
                    "minutes": minutes,
                    "priority": priority,
                    "threshold_minutes": threshold,
                },
                extra={"conclusion_code": conclusion, "policy_refs": (policy_ref,)},
                fact_logical_ids=(value_logical,),
            )
        )
        return drafts

    # -- document rules -------------------------------------------------
    @staticmethod
    def _adjudicate(
        rule_hit: bool, model_item: dict[str, Any] | None, answer: dict[str, Any] | None
    ) -> tuple[str, str, list[str]]:
        """Combine an independent rule signal with the model's verified reading."""
        if rule_hit and model_item is not None:
            return CORROBORATED, "RULE_MODEL_AGREEMENT", ["RULE", "MODEL"]
        if rule_hit and answer is not None:
            return CONFLICT, "RULE_MODEL_DISAGREEMENT", ["RULE"]
        if rule_hit:
            return HEURISTIC, "KEYWORD_RULE", ["RULE"]
        return MODEL_ONLY, "MODEL_FINDING", ["MODEL"]

    def _heuristic_hits(
        self, document: _Document, patterns: tuple[re.Pattern[str], ...]
    ) -> list[re.Match[str]]:
        hits: list[re.Match[str]] = []
        for pattern in patterns:
            hits.extend(pattern.finditer(document.text))
        return sorted(hits, key=lambda item: item.start())

    def _document(
        self,
        organization_id: str,
        output: NormalizedArtifactV1,
        graph: GraphView,
        members_by_output: dict[str, list[ExactEntityMemberRefV2]],
    ) -> list[ArtifactDraft]:
        document = _Document.build(output)
        doc_ref = output_ref(output)
        subject = _subject("DOCUMENT", doc_ref)
        drafts: list[ArtifactDraft] = []

        opening_count = int(self._policy.get("opening_elements", 3))
        opening = " ".join(_element_text(item) for item in document.elements[:opening_count])
        doc_type = next(
            (code for code, pattern in self._doc_types if pattern.search(opening)), None
        )
        topic_hits: dict[str, list[re.Match[str]]] = {}
        for code, patterns in self._topics:
            hits = self._heuristic_hits(document, patterns)
            if hits:
                topic_hits[code] = hits
        claim_hits: dict[str, list[re.Match[str]]] = {}
        for predicate, _polarity, _modality, patterns in self._claims:
            hits = self._heuristic_hits(document, patterns)
            if hits:
                claim_hits[predicate] = hits

        # The model is asked only when the document needs reading, never for
        # facts the rules settle exactly (identifiers, graph links, SLA math).
        reasons = set()
        if doc_type is None:
            reasons.add("UNCLASSIFIED")
        if topic_hits or claim_hits:
            reasons.add("HEURISTIC_SIGNALS")
        answer: dict[str, Any] | None = None
        if self._assist is not None and reasons & self._call_when:
            answer = self._assist(
                DocumentQuestion(
                    organization_id=organization_id,
                    document_key=output.output_checksum,
                    lines=tuple(_element_text(item) for item in document.elements),
                    rule_document_type=doc_type,
                    rule_topics=tuple(sorted(topic_hits)),
                    rule_claims=tuple(sorted(claim_hits)),
                )
            )

        def line_ref(line: int) -> tuple[ExactRefV1, str]:
            element = document.elements[min(max(line, 1), len(document.elements)) - 1]
            return (element_ref(output, element), "PRIMARY")

        # -- document type ----------------------------------------------------
        opening_evidence = tuple(
            (element_ref(output, item), "PRIMARY") for item in document.elements[:opening_count]
        ) or ((doc_ref, "PRIMARY"),)
        model_type = (answer or {}).get("document_type") or {}
        type_value = doc_type or "UNCLASSIFIED"
        type_tier, type_rule, type_evidence = HEURISTIC, "DOCUMENT_TYPE_UNMATCHED", opening_evidence
        processors = ["RULE"]
        if doc_type is not None:
            type_tier, type_rule = DETERMINISTIC, "DOCUMENT_TYPE_OPENING_PATTERN"
        elif model_type.get("code") and model_type["code"] != "UNCLASSIFIED":
            type_value = str(model_type["code"])
            type_tier, type_rule = MODEL_ONLY, "DOCUMENT_TYPE_MODEL"
            type_evidence = (line_ref(int(model_type.get("line") or 1)),)
            processors = ["MODEL"]
        drafts.append(
            ArtifactDraft(
                kind=SemanticArtifactKind.SEMANTIC_METADATA,
                logical_id=_logical(
                    organization_id, "SEMANTIC_METADATA", output.output_id, "document.type"
                ),
                semantic_key="document.type",
                subject=subject,
                evidence=type_evidence,
                tier=type_tier,
                rule_id=type_rule,
                taxonomy_code=type_value,
                payload_value={"value": type_value, "processors": processors},
                extra={"metadata_type": "DOCUMENT_TYPE"},
            )
        )

        # -- topics -------------------------------------------------------------
        model_topics = {str(item["code"]): item for item in (answer or {}).get("topics", ())}
        limit = int(self._policy.get("max_topics_per_document", 5))
        topic_codes = [
            code for code, _ in self._topics if code in topic_hits or code in model_topics
        ]
        for code in topic_codes[:limit]:
            hits = topic_hits.get(code, [])
            found = model_topics.get(code)
            tier, rule_id, processors = self._adjudicate(bool(hits), found, answer)
            if hits:
                elements = list(dict.fromkeys(document.element_at(hit.start()) for hit in hits[:3]))
                evidence = tuple((element_ref(output, item), "PRIMARY") for item in elements)
            else:
                evidence = (line_ref(int(found["line"])),) if found else ()
            semantic_key = f"document.topic.{code.lower()}"
            drafts.append(
                ArtifactDraft(
                    kind=SemanticArtifactKind.SEMANTIC_METADATA,
                    logical_id=_logical(
                        organization_id, "SEMANTIC_METADATA", output.output_id, semantic_key
                    ),
                    semantic_key=semantic_key,
                    subject=subject,
                    evidence=evidence,
                    tier=tier,
                    rule_id=rule_id,
                    taxonomy_code=code,
                    payload_value={
                        "value": code,
                        "match_count": len(hits),
                        "processors": processors,
                        **({"model_quote": found["quote"]} if found else {}),
                    },
                    extra={"metadata_type": "CASE_TOPIC"},
                )
            )

        # -- claims -------------------------------------------------------------
        model_claims = {str(item["predicate"]): item for item in (answer or {}).get("claims", ())}
        for predicate, polarity, modality, _patterns in self._claims:
            hits = claim_hits.get(predicate, [])
            found = model_claims.get(predicate)
            if not hits and not found:
                continue
            tier, rule_id, processors = self._adjudicate(bool(hits), found, answer)
            if hits:
                evidence = ((element_ref(output, document.element_at(hits[0].start())), "PRIMARY"),)
                quote = hits[0].group(0)
            else:
                evidence = (line_ref(int(found["line"])),) if found else ()
                quote = str(found["quote"]) if found else ""
            semantic_key = f"document.claim.{predicate.lower()}"
            drafts.append(
                ArtifactDraft(
                    kind=SemanticArtifactKind.SEMANTIC_CLAIM,
                    logical_id=_logical(
                        organization_id, "SEMANTIC_CLAIM", output.output_id, semantic_key
                    ),
                    semantic_key=semantic_key,
                    subject=subject,
                    evidence=evidence,
                    tier=tier,
                    rule_id=rule_id,
                    payload_value={
                        "match_count": len(hits),
                        "quote": quote,
                        "processors": processors,
                        **({"model_quote": found["quote"]} if found else {}),
                    },
                    extra={
                        "predicate": predicate,
                        "polarity": (found or {}).get("polarity", polarity)
                        if not hits
                        else polarity,
                        "modality": (found or {}).get("modality", modality)
                        if not hits
                        else modality,
                    },
                )
            )

        # -- summary (model only, descriptive) ---------------------------------
        summary = (answer or {}).get("summary")
        if isinstance(summary, str) and summary.strip():
            drafts.append(
                ArtifactDraft(
                    kind=SemanticArtifactKind.SEMANTIC_METADATA,
                    logical_id=_logical(
                        organization_id, "SEMANTIC_METADATA", output.output_id, "document.summary"
                    ),
                    semantic_key="document.summary",
                    subject=subject,
                    evidence=((doc_ref, "CONTEXT"),),
                    tier=MODEL_ONLY,
                    rule_id="DOCUMENT_SUMMARY_MODEL",
                    payload_value={"value": summary.strip()[:600], "processors": ["MODEL"]},
                    extra={"metadata_type": "DOCUMENT_SUMMARY"},
                )
            )

        if self._policy_reference is not None:
            seen: dict[str, Any] = {}
            for hit in self._policy_reference.finditer(document.text):
                seen.setdefault(hit.group(0), document.element_at(hit.start()))
            for code, element in sorted(seen.items()):
                semantic_key = f"document.policy_reference.{code.lower()}"
                drafts.append(
                    ArtifactDraft(
                        kind=SemanticArtifactKind.RELATIONSHIP_CLAIM,
                        logical_id=_logical(
                            organization_id, "RELATIONSHIP_CLAIM", output.output_id, semantic_key
                        ),
                        semantic_key=semantic_key,
                        subject=subject,
                        evidence=((element_ref(output, element), "PRIMARY"),),
                        tier=DETERMINISTIC,
                        rule_id="POLICY_CODE_EXACT_MATCH",
                        payload_value={"policy_code": code},
                        extra={
                            "relation_type": "MENTIONS_POLICY",
                            "object_subject": _subject(
                                "DOCUMENT", policy_reference_ref(organization_id, code)
                            ),
                            "upstream_relation": None,
                        },
                    )
                )

        mention_members = sorted(
            (
                member
                for member in members_by_output.get(output.output_checksum, ())
                if member.entity_type.value == "DOCUMENT_MENTION"
                and member.member_version_id in graph.member_entity
            ),
            key=lambda item: item.member_version_id,
        )
        for member in mention_members:
            entity_id = graph.member_entity[member.member_version_id]
            links = sorted(
                (
                    item
                    for item in graph.relations.values()
                    if item.source_entity_id == entity_id and item.relation_type.value == "MENTIONS"
                ),
                key=lambda item: item.relation_id,
            )
            target = next(
                (
                    graph.snapshots[item.target_entity_id]
                    for item in links
                    if item.target_entity_id in graph.snapshots
                ),
                None,
            )
            semantic_key = f"document.mention.{member.member_version_id[:16]}"
            mention_evidence: tuple[tuple[ExactRefV1, str], ...] = (
                (member_ref(member), "PRIMARY"),
            )
            if links:
                mention_evidence += ((relation_ref(links[0]), "CORROBORATING"),)
            drafts.append(
                ArtifactDraft(
                    kind=SemanticArtifactKind.ENTITY_MENTION,
                    logical_id=_logical(
                        organization_id,
                        "ENTITY_MENTION",
                        member.member_version_id,
                        "document.mention",
                    ),
                    semantic_key=semantic_key,
                    subject=_subject("DOCUMENT_MENTION", member_ref(member)),
                    evidence=mention_evidence,
                    tier=DETERMINISTIC,
                    rule_id="PROJECT_M05_MENTION",
                    extra={
                        "mention_type": (
                            f"{target.entity_type.value}_REFERENCE"
                            if target is not None
                            else "UNRESOLVED_IDENTIFIER"
                        ),
                        "surface_form_checksum": member.evidence_root,
                        "link_state": "LINKED" if target is not None else "UNLINKED",
                        "linked_entity": None if target is None else snapshot_ref(target),
                    },
                )
            )
        return drafts


__all__ = [
    "CONFLICT",
    "CORROBORATED",
    "DETERMINISTIC",
    "HEURISTIC",
    "MODEL_ONLY",
    "ArtifactDraft",
    "DocumentAssist",
    "DocumentQuestion",
    "GraphView",
    "RuleEngine",
    "element_ref",
    "member_ref",
    "output_ref",
    "policy_reference_ref",
    "relation_ref",
    "snapshot_ref",
]
