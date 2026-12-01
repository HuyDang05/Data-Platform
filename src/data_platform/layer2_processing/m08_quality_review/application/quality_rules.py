"""Thesis rule bundle ``thesis-m08-rules-v1``: deterministic QR-001..QR-018.

Every rule is a pure function of the exact producer outputs a run handed to
M08 (:mod:`public.v1.thesis`) and returns :class:`RuleOutcome` values carrying
the status, the counted denominator, measures and the exact evidence it read.
Nothing here performs I/O, reads a clock or calls a model, so re-evaluating
the same inputs reproduces the same results and checksums.

A run is judged per *unit*: a document (M03 -> M04 -> M05 -> M06 -> M07) or a
record collection (M02 -> M04 -> M05 -> M06; M07 is documents-only).  The same
rule asks the same question of both; where a question has no object in a unit
kind (vectors of a record collection) the rule is NOT_APPLICABLE with a proof.

QR-001..QR-016 follow the generic M08 registry.  The thesis adds:

* QR-017 - a result that cites an M05 object produced by *another* run (a PDF
  mention linked to a Mongo customer) is published only once that object is in
  the other run's current published manifest; otherwise it is omitted as
  CROSS_SOURCE_PENDING.  A timing dependency, not a quality defect: it never
  lowers the score.
* QR-018 - derived values are recomputed from their exact sources (minutes
  between two record fields, relation counts against the cited relations, SLA
  conclusions against minutes and threshold).
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from typing import Any

from data_platform.layer2_processing.m08_quality_review.domain.quality_rules import RULE_IDS
from data_platform.layer2_processing.m08_quality_review.domain.results import RuleResult, RuleStatus
from data_platform.layer2_processing.m08_quality_review.domain.rules import (
    Dimension,
    QualityRule,
    RuleBundle,
    WaiverPolicy,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.run_quality import (
    DocumentInputV1,
    EmbeddingSetViewV1,
    EvidenceRefV1,
    RecordViewV1,
    RunQualityInputV1,
    SemanticItemV1,
)

BUNDLE_ID = "thesis-m08-rules-v1"
MAX_CHUNK_TOKENS = 700
NORM_TOLERANCE = 1e-3
#: Evidence of a COUNT value lists at most this many counted relations.
COUNT_EVIDENCE_CAP = 31
#: Required per-document producer outputs (a document unit).
DOCUMENT_OUTPUTS = {
    "L2-M03": "DOCUMENT_EXTRACTION_BATCH",
    "L2-M04": "NORMALIZATION_BATCH",
    "L2-M05": "ENTITY_RESOLUTION_BATCH",
    "L2-M06": "SEMANTIC_BATCH",
    "L2-M07": "CHUNK_SET",
}
#: Accepted output kinds per producer module.
OUTPUT_KINDS: dict[str, frozenset[str]] = {
    "L2-M02": frozenset({"RAW_ENVELOPE_COLLECTION", "RAW_ENVELOPE_BATCH"}),
    "L2-M03": frozenset({"DOCUMENT_EXTRACTION_BATCH"}),
    "L2-M04": frozenset({"NORMALIZATION_BATCH"}),
    "L2-M05": frozenset({"ENTITY_RESOLUTION_BATCH"}),
    "L2-M06": frozenset({"SEMANTIC_BATCH"}),
    "L2-M07": frozenset({"CHUNK_SET"}),
}
_PUBLISHABLE = frozenset({"ACCEPTED", "REVIEW_REQUIRED"})
_M05_KINDS = frozenset({"ENTITY_SNAPSHOT", "ENTITY_MEMBER", "ENTITY_RELATION"})
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w-])(?:\+?84|0)\d(?:[ .-]?\d){8,9}(?![\w-])")
_WORD = re.compile(r"\w", re.UNICODE)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_MINUTES = re.compile(r"^MINUTES\((?P<end>[^()]+?)\s+-\s+(?P<start>[^()]+?)\)$")
_COUNT = re.compile(r"^COUNT\((?P<relation>[A-Z_]+)\s+(?P<direction>IN|OUT)\)$")

#: (rule id, dimension, blocking, waiver, weight, scope, description)
_DEFINITIONS: tuple[tuple[str, Dimension, bool, WaiverPolicy, int, str, str], ...] = (
    (
        "QR-001",
        Dimension.VALIDITY_SCHEMA,
        True,
        WaiverPolicy.NEVER,
        1,
        "UNIT",
        "Đủ output của mọi module đang bật, đúng loại, đọc được qua reader công khai; "
        "đoạn có văn bản và checksum",
    ),
    (
        "QR-002",
        Dimension.CONSISTENCY_REFERENTIAL,
        True,
        WaiverPolicy.NEVER,
        1,
        "UNIT+RUN",
        "Checksum đầu vào khớp tham chiếu M01; bộ đoạn là bộ hiện hành; RUN_OUTPUT_SET khớp",
    ),
    (
        "QR-003",
        Dimension.EVIDENCE_SUPPORT,
        True,
        WaiverPolicy.NEVER,
        2,
        "UNIT",
        "Trích dẫn M07 và bằng chứng M04 của M06 trỏ đúng dòng / bản ghi nguồn",
    ),
    (
        "QR-004",
        Dimension.EVIDENCE_SUPPORT,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "UNIT",
        "Kết quả M06 đã chấp nhận có bằng chứng PRIMARY và phủ đủ 100%",
    ),
    (
        "QR-005",
        Dimension.CONSISTENCY_REFERENTIAL,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "UNIT",
        "Bằng chứng và chủ thể M05 của M06 tồn tại đúng checksum, không dựa trên liên kết "
        "M05 đang chờ duyệt",
    ),
    (
        "QR-006",
        Dimension.TIMELINESS,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "UNIT",
        "Chính sách hiệu lực theo thời gian",
    ),
    (
        "QR-007",
        Dimension.POLICY_CONFIDENCE,
        True,
        WaiverPolicy.NEVER,
        1,
        "UNIT",
        "Không lộ email / số điện thoại trong văn bản đoạn hoặc giá trị suy diễn phát hành",
    ),
    (
        "QR-008",
        Dimension.COMPLETENESS,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "UNIT",
        "Tài liệu: mọi dòng M04 có chữ nằm trong đoạn; bản ghi: bản ghi M04 không bị loại",
    ),
    (
        "QR-009",
        Dimension.VALIDITY_SCHEMA,
        True,
        WaiverPolicy.NEVER,
        1,
        "UNIT",
        "Đoạn ≤700 token; vector dense đúng chiều, hữu hạn, chuẩn L2; vector BM25 hợp lệ; "
        "chỉ mục phủ bộ đoạn",
    ),
    (
        "QR-010",
        Dimension.LINEAGE,
        True,
        WaiverPolicy.NEVER,
        1,
        "UNIT",
        "Chuỗi nguồn liền mạch (M02/M03 -> M04 -> M05 -> M06 [-> M07]); thực thể M05 trỏ về "
        "output M04 của run; ngữ cảnh đoạn chỉ từ M06 ACCEPTED",
    ),
    (
        "QR-011",
        Dimension.UNIQUENESS,
        True,
        WaiverPolicy.NEVER,
        1,
        "RUN",
        "Không trùng effect key, mã output, mã đoạn hay mã artifact M06",
    ),
    (
        "QR-012",
        Dimension.COMPLETENESS,
        True,
        WaiverPolicy.NEVER,
        1,
        "RUN",
        "Mọi đơn vị có đủ output; mọi tài liệu nằm trong mọi chỉ mục hiện hành",
    ),
    (
        "QR-013",
        Dimension.POLICY_CONFIDENCE,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "UNIT",
        "Tỉ lệ kết quả M06 đã chấp nhận (sau review)",
    ),
    (
        "QR-014",
        Dimension.TIMELINESS,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "UNIT",
        "Giá trị trong miền hợp lệ (token, điểm tin cậy, độ phủ)",
    ),
    (
        "QR-015",
        Dimension.POLICY_CONFIDENCE,
        True,
        WaiverPolicy.NEVER,
        1,
        "UNIT",
        "Mọi quyết định review đã được owner áp dụng (effect APPLIED)",
    ),
    (
        "QR-016",
        Dimension.LINEAGE,
        True,
        WaiverPolicy.NEVER,
        1,
        "RUN",
        "Manifest chỉ chứa tham chiếu chính xác tới output đã kiểm định; head trỏ đúng manifest",
    ),
    (
        "QR-017",
        Dimension.CONSISTENCY_REFERENTIAL,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "UNIT",
        "Đối tượng M05 do nguồn khác tạo (liên kết chéo file ↔ Mongo) đã nằm trong manifest "
        "hiện hành của run nguồn; nếu chưa, kết quả chờ (không trừ điểm)",
    ),
    (
        "QR-018",
        Dimension.CONSISTENCY_REFERENTIAL,
        True,
        WaiverPolicy.NEVER,
        1,
        "UNIT",
        "Giá trị suy diễn M06 tính lại khớp nguồn (số phút, phép đếm quan hệ, kết luận SLA)",
    ),
)
RULE_NAMES = {
    **RULE_IDS,
    "QR-017": "CROSS_SOURCE_PUBLISHED",
    "QR-018": "DERIVED_VALUES_RECOMPUTED",
}


def _checksum(material: Any) -> str:
    return sha256(
        json.dumps(material, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


RULES: dict[str, QualityRule] = {
    rule_id: QualityRule(
        rule_id=rule_id,
        version=1,
        checksum=_checksum([BUNDLE_ID, rule_id, dimension.value, blocking, waiver.value, weight]),
        dimension=dimension,
        blocking=blocking,
        waiver_policy=waiver,
        weight=weight,
    )
    for rule_id, dimension, blocking, waiver, weight, _scope, _text in _DEFINITIONS
}
DESCRIPTIONS = {rule_id: text for rule_id, *_rest, text in _DEFINITIONS}
SCOPES = {item[0]: item[5] for item in _DEFINITIONS}
BUNDLE = RuleBundle(
    BUNDLE_ID,
    1,
    _checksum([[item.rule_id, item.checksum] for item in RULES.values()]),
    tuple(RULES.values()),
)


@dataclass(frozen=True, slots=True)
class ReviewStateV1:
    """M08's own record of a decision on one M06 artifact and its owner effect."""

    action: str  # APPROVE | REJECT
    effect_state: str  # PENDING | APPLIED | FAILED
    result_artifact_id: str | None = None
    result_checksum: str | None = None


@dataclass(frozen=True, slots=True)
class RunContextV1:
    """Run-level facts a unit rule may need (records and results cited across units)."""

    #: M04 output id -> checksum over every unit of the run.
    m04_outputs: Mapping[str, str] = field(default_factory=dict)
    #: M04 record id -> record over every record collection of the run.
    records: Mapping[str, RecordViewV1] = field(default_factory=dict)
    #: M06 artifact id -> item over every unit of the run.
    semantic_items: Mapping[str, SemanticItemV1] = field(default_factory=dict)
    #: M05 object id -> scope of the *other* run's current published manifest.
    published_m05: Mapping[str, str] = field(default_factory=dict)


def run_context(
    run: RunQualityInputV1, published_m05: Mapping[str, str] | None = None
) -> RunContextV1:
    outputs: dict[str, str] = {}
    records: dict[str, RecordViewV1] = {}
    items: dict[str, SemanticItemV1] = {}
    for unit in run.documents:
        if unit.normalized is not None:
            outputs.update(unit.normalized.outputs)
        if unit.records is not None:
            records.update(unit.records.records)
            outputs.update({key: value.checksum for key, value in unit.records.records.items()})
        if unit.semantics is not None:
            items.update({item.artifact_id: item for item in unit.semantics.items})
    return RunContextV1(outputs, records, items, published_m05 or {})


@dataclass(frozen=True, slots=True)
class RuleOutcome:
    rule_id: str
    target: str
    status: str
    message: str
    expected: int | None = None
    valid: int | None = None
    score_bp: int | None = None
    proof: str | None = None
    evidence: tuple[str, ...] = ()
    failures: tuple[str, ...] = ()
    measures: dict[str, Any] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return RULE_NAMES[self.rule_id]

    def to_result(self) -> RuleResult:
        return RuleResult(
            result_id=_checksum(
                [self.rule_id, self.target, self.status, self.expected, self.valid]
            ),
            target_id=self.target,
            rule=RULES[self.rule_id],
            status=RuleStatus(self.status),
            score_bp=self.score_bp,
            expected_count=self.expected,
            valid_count=self.valid,
            applicability_proof=self.proof,
            evidence_refs=self.evidence,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "target": self.target,
            "status": self.status,
            "message": self.message,
            "expected": self.expected,
            "valid": self.valid,
            "score_bp": self.score_bp,
            "proof": self.proof,
            "evidence": list(self.evidence[:20]),
            "evidence_count": len(self.evidence),
            "failures": list(self.failures[:20]),
            "failure_count": len(self.failures),
            "measures": self.measures,
            "blocking": RULES[self.rule_id].blocking,
            "waiver_policy": RULES[self.rule_id].waiver_policy.value,
            "dimension": RULES[self.rule_id].dimension.value,
        }


def _ratio(
    rule_id: str,
    target: str,
    expected: int,
    valid: int,
    *,
    message: str,
    evidence: tuple[str, ...] = (),
    failures: tuple[str, ...] = (),
    warn_at: float | None = None,
    measures: dict[str, Any] | None = None,
    empty_proof: str | None = None,
) -> RuleOutcome:
    """PASS when every counted item is valid; soft rules WARN above ``warn_at``."""
    if expected == 0:
        return RuleOutcome(
            rule_id,
            target,
            "NOT_APPLICABLE",
            message,
            proof=empty_proof or "NO_ITEMS_TO_CHECK",
            measures=measures or {},
        )
    if valid == expected:
        status = "PASS"
    elif warn_at is not None and valid / expected >= warn_at:
        status = "WARN"
    else:
        status = "FAIL"
    return RuleOutcome(
        rule_id,
        target,
        status,
        message,
        expected=expected,
        valid=valid,
        evidence=evidence,
        failures=failures,
        measures=measures or {},
    )


def _modules(doc: DocumentInputV1) -> tuple[str, ...]:
    modules = doc.expected_modules or tuple(DOCUMENT_OUTPUTS)
    return tuple(module for module in modules if module in OUTPUT_KINDS)


def _items(doc: DocumentInputV1) -> tuple[SemanticItemV1, ...]:
    return () if doc.semantics is None else doc.semantics.items


def m05_references(item: SemanticItemV1) -> tuple[EvidenceRefV1, ...]:
    """The M05 objects a result *depends on*: its subjects and PRIMARY evidence."""
    return tuple(
        ref
        for ref in (*item.subjects, *item.evidence)
        if ref.owner == "L2-M05"
        and ref.kind in _M05_KINDS
        and ref.support_role in {"SUBJECT", "OBJECT", "LINKED", "PRIMARY"}
    )


# -- per-unit rules ------------------------------------------------------------------
def qr001_schema(doc: DocumentInputV1) -> RuleOutcome:
    failures: list[str] = []
    expected = 0
    modules = _modules(doc)
    for module in modules:
        expected += 1
        output = doc.output(module)
        if (
            output is None
            or output.artifact_kind not in OUTPUT_KINDS[module]
            or output.state != "SUCCEEDED"
        ):
            failures.append(f"{module}:OUTPUT_MISSING")
    views: dict[str, Any] = {
        "L2-M04": doc.normalized if doc.unit_kind == "DOCUMENT" else doc.records,
        "L2-M05": doc.entities,
        "L2-M06": doc.semantics,
        "L2-M07": doc.chunks,
    }
    for module, view in views.items():
        if module not in modules:
            continue
        expected += 1
        if view is None or not view.resolved:
            failures.append(f"{module}:UNREADABLE:{getattr(view, 'error', None) or 'MISSING'}")
    chunks = () if doc.chunks is None else doc.chunks.chunks
    if "L2-M07" in modules:
        expected += 1
        if doc.chunks is not None and len(chunks) != len(doc.chunks.chunk_ids):
            failures.append("L2-M07:CHUNKS_MISSING")
        for chunk in chunks:
            expected += 1
            if not chunk.text.strip() or not _HEX64.match(chunk.content_checksum):
                failures.append(f"chunk:{chunk.chunk_id}:INVALID_CONTENT")
    measures: dict[str, Any] = {"unit_kind": doc.unit_kind, "modules": list(modules)}
    if doc.unit_kind == "DOCUMENT":
        measures["chunks"] = len(chunks)
    elif doc.records is not None:
        measures["records"] = len(doc.records.records)
    return _ratio(
        "QR-001",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Output và nội dung hợp lệ",
        evidence=tuple(f"{item.module}:{item.artifact_id}" for item in doc.outputs),
        failures=tuple(failures),
        measures=measures,
    )


def qr002_binding(doc: DocumentInputV1) -> RuleOutcome:
    checks: list[tuple[str, bool]] = []
    m04, m05, m06, m07 = (doc.output(module) for module in ("L2-M04", "L2-M05", "L2-M06", "L2-M07"))
    m04_view = doc.normalized if doc.unit_kind == "DOCUMENT" else doc.records
    if m04_view is not None and m04 is not None:
        checks.append(("M04_ROOT", m04_view.checksum == m04.checksum))
    if doc.entities is not None and m05 is not None:
        checks.append(("M05_ROOT", doc.entities.checksum == m05.checksum))
    if doc.semantics is not None and m06 is not None:
        checks.append(("M06_ROOT", doc.semantics.collection_root == m06.checksum))
    if doc.chunks is not None and m07 is not None:
        checks.append(("M07_ROOT", doc.chunks.collection_root == m07.checksum))
        checks.append(("M07_CURRENT", doc.chunks.current))
        if m04 is not None:
            checks.append(("M07_SOURCE_BATCH", doc.chunks.source_batch_id == m04.artifact_id))
    failures = tuple(code for code, ok in checks if not ok)
    return _ratio(
        "QR-002",
        doc.asset_id,
        len(checks),
        len(checks) - len(failures),
        message="Đầu vào khớp đúng tham chiếu M01",
        failures=failures,
        empty_proof="NO_RESOLVED_INPUT",
    )


def qr003_evidence(doc: DocumentInputV1, context: RunContextV1) -> RuleOutcome:
    elements = {} if doc.normalized is None else dict(doc.normalized.elements)
    failures: list[str] = []
    expected = 0
    lines = 0
    for chunk in () if doc.chunks is None else doc.chunks.chunks:
        for line in chunk.lines:
            if line.role != "PRIMARY":
                continue
            expected += 1
            lines += 1
            source = elements.get(line.element_id)
            ok = (
                source is not None
                and 0 <= line.source_start <= line.source_end <= len(source)
                and 0 <= line.render_start <= line.render_end <= len(chunk.text)
                and chunk.text[line.render_start : line.render_end] == line.text
                and (line.masked > 0 or source[line.source_start : line.source_end] == line.text)
            )
            if not ok:
                failures.append(f"chunk:{chunk.chunk_id}:line:{line.element_id}")
    cited = Counter[str]()
    for item in _items(doc):
        for evidence in item.evidence:
            if evidence.owner != "L2-M04":
                continue
            if evidence.kind == "NORMALIZED_DOCUMENT_ELEMENT":
                expected += 1
                cited["element"] += 1
                if evidence.object_id not in elements:
                    failures.append(f"m06:{item.artifact_id}:element:{evidence.object_id}")
            elif evidence.kind == "NORMALIZED_OUTPUT":
                expected += 1
                cited["output"] += 1
                if context.m04_outputs.get(evidence.object_id) != evidence.checksum:
                    failures.append(f"m06:{item.artifact_id}:output:{evidence.object_id}")
    return _ratio(
        "QR-003",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Trích dẫn trỏ đúng nguồn M04",
        failures=tuple(failures),
        measures={
            "chunk_lines": lines,
            "m06_element_evidence": cited["element"],
            "m06_record_evidence": cited["output"],
        },
    )


def qr004_support(doc: DocumentInputV1) -> RuleOutcome:
    accepted = [item for item in _items(doc) if item.disposition == "ACCEPTED"]
    failures = tuple(
        item.artifact_id
        for item in accepted
        if not item.evidence
        or (item.support_coverage_bp is not None and item.support_coverage_bp < 10_000)
    )
    return _ratio(
        "QR-004",
        doc.asset_id,
        len(accepted),
        len(accepted) - len(failures),
        message="Kết quả M06 đã chấp nhận có bằng chứng đầy đủ",
        failures=failures,
        warn_at=0.9,
        empty_proof="NO_ACCEPTED_SEMANTIC_ARTIFACTS",
    )


def qr005_entities(doc: DocumentInputV1) -> RuleOutcome:
    objects = {} if doc.entities is None else dict(doc.entities.objects)
    review_targets = frozenset() if doc.entities is None else doc.entities.review_target_ids
    expected = 0
    failures: list[str] = []
    for item in _items(doc):
        if item.disposition not in _PUBLISHABLE:
            continue
        cited = {
            (ref.object_id, ref.checksum, ref.kind): ref
            for ref in (*item.evidence, *item.subjects)
            if ref.owner == "L2-M05" and ref.kind in _M05_KINDS
        }
        for object_id, checksum, kind in cited:
            expected += 1
            if objects.get(object_id) != checksum:
                failures.append(f"{item.artifact_id}:{kind}:{object_id}")
            elif object_id in review_targets:
                failures.append(f"{item.artifact_id}:M05_REVIEW_OPEN:{object_id}")
    measures: dict[str, Any] = {}
    if doc.entities is not None:
        measures = {
            "members": doc.entities.member_count,
            "snapshots": doc.entities.snapshot_count,
            "relations": doc.entities.relation_count,
            "m05_review_requirements": doc.entities.review_requirement_count,
            "external_objects": len(doc.entities.external_ids),
        }
    return _ratio(
        "QR-005",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Tham chiếu thực thể M05 tồn tại, không dựa trên liên kết chờ duyệt",
        failures=tuple(failures),
        warn_at=0.9,
        measures=measures,
        empty_proof="NO_M05_REFERENCES_IN_SEMANTICS",
    )


def qr006_temporal(doc: DocumentInputV1) -> RuleOutcome:
    return RuleOutcome(
        "QR-006",
        doc.asset_id,
        "NOT_APPLICABLE",
        "Không áp dụng",
        proof=(
            "CORPUS_HAS_NO_EFFECTIVE_DATES: hồ sơ không mang ngày hiệu lực/hết hạn được "
            "chuẩn hóa; policy thesis không có điều kiện thời gian"
        ),
    )


def _strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def qr007_pii(doc: DocumentInputV1) -> RuleOutcome:
    found = Counter[str]()
    failures: list[str] = []
    if doc.unit_kind == "DOCUMENT":
        chunks = () if doc.chunks is None else doc.chunks.chunks
        targets: list[tuple[str, str]] = [(chunk.chunk_id, chunk.text) for chunk in chunks]
        message, empty = "Văn bản đoạn không lộ email/số điện thoại", "NO_CHUNKS"
    else:
        # Record values are governed by the M04 access policy; what M08 publishes
        # from a record collection are the derived M06 values: they must not
        # carry contact data.
        targets = [
            (item.artifact_id, " ".join(_strings(item.payload_value)))
            for item in _items(doc)
            if item.payload_value is not None and item.disposition in _PUBLISHABLE
        ]
        message, empty = (
            "Giá trị suy diễn phát hành không chứa email/số điện thoại",
            ("NO_DERIVED_VALUES"),
        )
    for target, text in targets:
        emails = len(_EMAIL.findall(text))
        phones = len(_PHONE.findall(text))
        found["EMAIL"] += emails
        found["PHONE"] += phones
        if emails or phones:
            failures.append(target)
    return _ratio(
        "QR-007",
        doc.asset_id,
        len(targets),
        len(targets) - len(failures),
        message=message,
        failures=tuple(failures),
        measures={"unmasked_email": found["EMAIL"], "unmasked_phone": found["PHONE"]},
        empty_proof=empty,
    )


def qr008_coverage(doc: DocumentInputV1) -> RuleOutcome:
    if doc.unit_kind == "RECORDS":
        records = {} if doc.records is None else dict(doc.records.records)
        rejected = tuple(key for key, record in records.items() if record.rejected)
        return _ratio(
            "QR-008",
            doc.asset_id,
            len(records),
            len(records) - len(rejected),
            message="Bản ghi M04 dùng được (không bị loại)",
            failures=rejected,
            warn_at=0.95,
            measures={
                "records": len(records),
                "rejected": len(rejected),
                "m04_review_required": sum(
                    1 for record in records.values() if record.completeness != "COMPLETE"
                ),
            },
            empty_proof="NO_RECORDS",
        )
    elements = {} if doc.normalized is None else dict(doc.normalized.elements)
    eligible = sorted(key for key, text in elements.items() if _WORD.search(text or ""))
    covered = {
        line.element_id
        for chunk in (() if doc.chunks is None else doc.chunks.chunks)
        for line in chunk.lines
        if line.role == "PRIMARY"
    }
    missing = tuple(key for key in eligible if key not in covered)
    return _ratio(
        "QR-008",
        doc.asset_id,
        len(eligible),
        len(eligible) - len(missing),
        message="Dòng có chữ của M04 được phủ bởi đoạn",
        failures=missing,
        warn_at=0.95,
        measures={"elements": len(elements), "eligible": len(eligible)},
        empty_proof="NO_TEXT_ELEMENTS",
    )


def qr009_vectors(
    doc: DocumentInputV1, embedding_sets: tuple[EmbeddingSetViewV1, ...]
) -> RuleOutcome:
    if "L2-M07" not in _modules(doc):
        return RuleOutcome(
            "QR-009",
            doc.asset_id,
            "NOT_APPLICABLE",
            "Không áp dụng",
            proof="M07_DISABLED_FOR_UNIT: policy chỉ chia đoạn/vector cho tài liệu",
        )
    chunks = () if doc.chunks is None else doc.chunks.chunks
    chunk_set_id = None if doc.chunks is None else doc.chunks.chunk_set_id
    failures: list[str] = []
    expected = 0
    norms: list[float] = []
    for chunk in chunks:
        expected += 1
        if chunk.token_count < 1 or (chunk.token_count > MAX_CHUNK_TOKENS and not chunk.oversized):
            failures.append(f"{chunk.chunk_id}:TOKENS")
    for embedding in embedding_sets:
        expected += 1
        if chunk_set_id not in embedding.chunk_set_ids:
            failures.append(f"{embedding.kind}:CHUNK_SET_NOT_INDEXED")
            continue
        for chunk in chunks:
            expected += 1
            if embedding.kind == "DENSE":
                vector = chunk.dense
                if vector is None or len(vector) != embedding.dimension:
                    failures.append(f"{chunk.chunk_id}:DENSE_DIMENSION")
                    continue
                if not all(math.isfinite(value) for value in vector):
                    failures.append(f"{chunk.chunk_id}:DENSE_NOT_FINITE")
                    continue
                norm = math.sqrt(sum(value * value for value in vector))
                norms.append(norm)
                if abs(norm - 1.0) > NORM_TOLERANCE:
                    failures.append(f"{chunk.chunk_id}:DENSE_NOT_L2_NORMALIZED")
            else:
                pairs = chunk.lexical
                vocabulary = embedding.vocabulary_size or embedding.dimension
                if not pairs:
                    failures.append(f"{chunk.chunk_id}:LEXICAL_MISSING")
                    continue
                indexes = [index for index, _weight in pairs]
                if len(set(indexes)) != len(indexes) or any(
                    not 0 <= index < vocabulary for index in indexes
                ):
                    failures.append(f"{chunk.chunk_id}:LEXICAL_TERM_INVALID")
                elif any(not math.isfinite(weight) or weight <= 0 for _index, weight in pairs):
                    failures.append(f"{chunk.chunk_id}:LEXICAL_WEIGHT_INVALID")
    measures: dict[str, Any] = {
        "chunks": len(chunks),
        "max_tokens": max((chunk.token_count for chunk in chunks), default=0),
        "indexes": sorted(item.kind for item in embedding_sets),
    }
    if norms:
        measures["dense_norm_min"] = round(min(norms), 6)
        measures["dense_norm_max"] = round(max(norms), 6)
    return _ratio(
        "QR-009",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Đoạn và vector hợp lệ, chỉ mục phủ bộ đoạn",
        failures=tuple(failures),
        measures=measures,
        empty_proof="NO_CHUNKS",
    )


def qr010_lineage(doc: DocumentInputV1, context: RunContextV1) -> RuleOutcome:
    failures: list[str] = []
    expected = 0
    for module in _modules(doc):
        if module == "L2-M05":
            continue
        expected += 1
        if doc.output(module) is None:
            failures.append(f"{module}:LINK_MISSING")
    if doc.entities is not None and doc.entities.resolved:
        expected += 1
        unbound = [
            output_id
            for output_id, checksum in doc.entities.member_outputs.items()
            if context.m04_outputs.get(output_id) != checksum
        ]
        if unbound:
            failures.append(f"L2-M05:MEMBER_OUTPUT_NOT_IN_RUN:{len(unbound)}")
    if doc.chunks is not None:
        expected += 1
        if doc.chunks.asset_id not in {None, doc.asset_id}:
            failures.append("L2-M07:ASSET_MISMATCH")
        accepted = {item.artifact_id for item in _items(doc) if item.disposition == "ACCEPTED"}
        for chunk in doc.chunks.chunks:
            expected += 1
            unknown = [ref for ref in chunk.semantic_dependency_ids if ref not in accepted]
            if unknown:
                failures.append(f"{chunk.chunk_id}:CONTEXT_NOT_ACCEPTED:{len(unknown)}")
    return _ratio(
        "QR-010",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Chuỗi lineage liền mạch",
        failures=tuple(failures),
    )


def _review_counts(doc: DocumentInputV1, reviews: Mapping[str, ReviewStateV1]) -> dict[str, int]:
    counts = Counter[str]()
    for item in _items(doc):
        if item.disposition == "ACCEPTED":
            counts["accepted"] += 1
        elif item.disposition == "REJECTED":
            counts["rejected"] += 1
        elif item.disposition == "REVIEW_REQUIRED":
            review = reviews.get(item.artifact_id)
            if review is not None and review.effect_state == "APPLIED":
                counts["approved" if review.action == "APPROVE" else "rejected_by_review"] += 1
            else:
                counts["pending"] += 1
    return dict(counts)


def processor_counts(doc: DocumentInputV1) -> dict[str, dict[str, int]]:
    """Results by producer (RULE / MODEL / RULE+MODEL) and disposition."""
    counts: dict[str, Counter[str]] = {}
    for item in _items(doc):
        key = "+".join(sorted(set(item.processors))) or "RULE"
        counts.setdefault(key, Counter())[item.disposition] += 1
    return {key: dict(value) for key, value in sorted(counts.items())}


def qr013_confidence(doc: DocumentInputV1, reviews: Mapping[str, ReviewStateV1]) -> RuleOutcome:
    counts = _review_counts(doc, reviews)
    accepted = counts.get("accepted", 0) + counts.get("approved", 0)
    decided = accepted + counts.get("rejected_by_review", 0)
    expected = decided + counts.get("pending", 0)
    measures: dict[str, Any] = {**counts, "by_processor": processor_counts(doc)}
    if expected == 0:
        return RuleOutcome(
            "QR-013",
            doc.asset_id,
            "NOT_APPLICABLE",
            "Không có kết quả M06",
            proof="NO_SEMANTIC_ARTIFACTS",
            measures=measures,
        )
    status = "PASS" if counts.get("pending", 0) == 0 else "WARN"
    return RuleOutcome(
        "QR-013",
        doc.asset_id,
        status,
        "Tỉ lệ kết quả M06 đã chấp nhận",
        expected=expected,
        valid=accepted,
        measures=measures,
    )


def qr014_values(doc: DocumentInputV1) -> RuleOutcome:
    failures: list[str] = []
    expected = 0
    for chunk in () if doc.chunks is None else doc.chunks.chunks:
        for name, value in (
            ("citation_coverage_bp", chunk.citation_coverage_bp),
            ("source_coverage_bp", chunk.source_coverage_bp),
        ):
            if value is None:
                continue
            expected += 1
            if not 0 <= value <= 10_000:
                failures.append(f"{chunk.chunk_id}:{name}")
    for item in _items(doc):
        for name, value in (
            ("decision_score_bp", item.decision_score_bp),
            ("support_coverage_bp", item.support_coverage_bp),
        ):
            if value is None:
                continue
            expected += 1
            if not 0 <= value <= 10_000:
                failures.append(f"{item.artifact_id}:{name}")
    return _ratio(
        "QR-014",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Giá trị trong miền hợp lệ (phần thời gian: không áp dụng cho corpus)",
        failures=tuple(failures),
        warn_at=0.99,
    )


def qr015_review_effects(doc: DocumentInputV1, reviews: Mapping[str, ReviewStateV1]) -> RuleOutcome:
    decided = [
        (item.artifact_id, reviews[item.artifact_id])
        for item in _items(doc)
        if item.artifact_id in reviews
    ]
    failures = tuple(
        f"{artifact_id}:{state.effect_state}"
        for artifact_id, state in decided
        if state.effect_state != "APPLIED"
    )
    return _ratio(
        "QR-015",
        doc.asset_id,
        len(decided),
        len(decided) - len(failures),
        message="Quyết định review đã được owner áp dụng",
        failures=failures,
        empty_proof="NO_REVIEW_DECISIONS_FOR_UNIT",
    )


def cross_source_pending(
    doc: DocumentInputV1, context: RunContextV1
) -> tuple[dict[str, tuple[str, ...]], int]:
    """Results whose M05 dependencies from another run are not published yet.

    Returns ``(artifact id -> pending object ids, external references seen)``.
    """
    external = frozenset() if doc.entities is None else doc.entities.external_ids
    pending: dict[str, tuple[str, ...]] = {}
    seen = 0
    for item in _items(doc):
        if item.disposition not in _PUBLISHABLE:
            continue
        refs = {ref.object_id for ref in m05_references(item) if ref.object_id in external}
        seen += len(refs)
        missing = tuple(sorted(ref for ref in refs if ref not in context.published_m05))
        if missing:
            pending[item.artifact_id] = missing
    return pending, seen


def qr017_cross_source(doc: DocumentInputV1, context: RunContextV1) -> RuleOutcome:
    pending, seen = cross_source_pending(doc, context)
    measures = {
        "external_references": seen,
        "pending_results": len(pending),
        "pending_objects": len({ref for refs in pending.values() for ref in refs}),
    }
    if seen == 0:
        return RuleOutcome(
            "QR-017",
            doc.asset_id,
            "NOT_APPLICABLE",
            "Không có tham chiếu chéo nguồn",
            proof="NO_CROSS_SOURCE_REFERENCES",
            measures=measures,
        )
    # A timing dependency, not a defect: the score is unaffected (score_bp only),
    # the pending results are omitted from the manifest until the source run
    # publishes and M08 is re-run.
    return RuleOutcome(
        "QR-017",
        doc.asset_id,
        "WARN" if pending else "PASS",
        "Đối tượng chéo nguồn đã được phát hành"
        if not pending
        else "Còn kết quả chờ run nguồn phát hành",
        score_bp=10_000,
        failures=tuple(sorted(pending)),
        measures=measures,
    )


def _instant(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _number(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value)


def _minutes_check(item: SemanticItemV1, context: RunContextV1, formula: re.Match[str]) -> bool:
    record = next(
        (
            context.records.get(ref.object_id)
            for ref in item.evidence
            if ref.owner == "L2-M04"
            and ref.kind == "NORMALIZED_OUTPUT"
            and ref.support_role == "PRIMARY"
        ),
        None,
    )
    if record is None:
        return False
    start = _instant(record.values.get(formula["start"].strip()))
    end = _instant(record.values.get(formula["end"].strip()))
    minutes = None
    if start is not None and end is not None and end >= start:
        minutes = int((end - start).total_seconds() // 60)
    return minutes == _number(item.payload_value)


def _count_check(item: SemanticItemV1) -> bool:
    value = _number(item.payload_value)
    if value is None or value < 0:
        return False
    counted = sum(
        1
        for ref in item.evidence
        if ref.owner == "L2-M05"
        and ref.kind == "ENTITY_RELATION"
        and ref.support_role == "CORROBORATING"
    )
    return counted == min(value, COUNT_EVIDENCE_CAP)


def _assessment_check(item: SemanticItemV1, context: RunContextV1) -> bool:
    payload = item.payload_value
    if not isinstance(payload, dict) or "conclusion" not in payload:
        return False
    if payload.get("conclusion") != item.conclusion_code:
        return False
    minutes, threshold = _number(payload.get("minutes")), _number(payload.get("threshold_minutes"))
    facts = [context.semantic_items.get(fact) for fact in item.fact_ids]
    if not facts or any(fact is None for fact in facts):
        return False
    if all(fact is not None and _number(fact.payload_value) != minutes for fact in facts):
        return False
    if minutes is None or threshold is None:
        return item.conclusion_code == "UNKNOWN"
    return item.conclusion_code == ("WITHIN_SLA" if minutes <= threshold else "BREACHED")


def qr018_derived_values(doc: DocumentInputV1, context: RunContextV1) -> RuleOutcome:
    checked = Counter[str]()
    failures: list[str] = []
    unverified = 0
    for item in _items(doc):
        if item.disposition not in _PUBLISHABLE or item.payload_value is None:
            continue
        ok: bool | None = None
        kind = ""
        if item.artifact_kind == "ENRICHMENT_VALUE" and item.derivation_formula:
            formula = item.derivation_formula.strip()
            if (minutes := _MINUTES.match(formula)) is not None:
                ok, kind = _minutes_check(item, context, minutes), "minutes"
            elif _COUNT.match(formula) is not None:
                ok, kind = _count_check(item), "count"
        elif item.artifact_kind == "DERIVED_ASSESSMENT" and isinstance(item.payload_value, dict):
            ok, kind = _assessment_check(item, context), "assessment"
        if ok is None:
            if item.artifact_kind in {"ENRICHMENT_VALUE", "DERIVED_ASSESSMENT"}:
                unverified += 1
            continue
        checked[kind] += 1
        if not ok:
            failures.append(f"{item.artifact_id}:{kind}")
    expected = sum(checked.values())
    return _ratio(
        "QR-018",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Giá trị suy diễn tính lại khớp nguồn",
        failures=tuple(failures),
        measures={**dict(checked), "unverified_formulas": unverified},
        empty_proof="NO_DERIVED_VALUES",
    )


def evaluate_document(
    doc: DocumentInputV1,
    *,
    embedding_sets: tuple[EmbeddingSetViewV1, ...],
    reviews: Mapping[str, ReviewStateV1],
    context: RunContextV1 | None = None,
) -> tuple[RuleOutcome, ...]:
    if context is None:
        context = run_context(
            RunQualityInputV1(
                organization_id="",
                run_id="",
                root_run_id="",
                snapshot_id="",
                snapshot_checksum="",
                policy_id="",
                expected_output_set_checksum="",
                derived_output_set_checksum="",
                documents=(doc,),
            )
        )
    return (
        qr001_schema(doc),
        qr002_binding(doc),
        qr003_evidence(doc, context),
        qr004_support(doc),
        qr005_entities(doc),
        qr006_temporal(doc),
        qr007_pii(doc),
        qr008_coverage(doc),
        qr009_vectors(doc, embedding_sets),
        qr010_lineage(doc, context),
        qr013_confidence(doc, reviews),
        qr014_values(doc),
        qr015_review_effects(doc, reviews),
        qr017_cross_source(doc, context),
        qr018_derived_values(doc, context),
    )


# -- run-level rules -------------------------------------------------------------
def qr002_run_binding(run: RunQualityInputV1) -> RuleOutcome:
    failures: list[str] = []
    if run.derived_output_set_checksum != run.expected_output_set_checksum:
        failures.append("RUN_OUTPUT_SET_MISMATCH")
    failures.extend(f"UNFINISHED:{key}" for key in run.unfinished_steps)
    expected = 1 + len(run.unfinished_steps)
    return _ratio(
        "QR-002",
        "run",
        expected,
        expected - len(failures),
        message="RUN_OUTPUT_SET khớp và mọi bước phía trước đã xong",
        evidence=(f"run_output_set:{run.expected_output_set_checksum}",),
        failures=tuple(failures),
    )


def qr011_unique(run: RunQualityInputV1) -> RuleOutcome:
    """No identity is reused for different content (shared identical objects are fine).

    Step effect keys must be unique per step; an output, chunk or M06 artifact
    id may legitimately be shared (e.g. one M05 relation projected into two
    documents) but never with two different checksums.
    """
    effects = [effect for _node, effect in run.step_effects]
    identities: dict[str, set[str]] = {}

    def see(key: str, checksum: str) -> None:
        identities.setdefault(key, set()).add(checksum)

    for doc in run.documents:
        for item in doc.outputs:
            see(f"output:{item.artifact_kind}:{item.artifact_id}", item.checksum)
        if doc.chunks is not None:
            for chunk in doc.chunks.chunks:
                see(f"chunk:{chunk.chunk_id}", chunk.content_checksum)
        if doc.semantics is not None:
            for semantic in doc.semantics.items:
                see(f"m06:{semantic.artifact_id}", semantic.checksum)
    failures = [f"effect:{key}" for key, count in sorted(Counter(effects).items()) if count > 1] + [
        f"{key}:CONFLICTING_CHECKSUMS" for key, sums in sorted(identities.items()) if len(sums) > 1
    ]
    expected = len(effects) + len(identities)
    shared = sum(
        1 for doc in run.documents if doc.semantics is not None for _item in doc.semantics.items
    ) - sum(1 for key in identities if key.startswith("m06:"))
    return _ratio(
        "QR-011",
        "run",
        expected,
        expected - len(failures),
        message="Không trùng effect; không mã nào trỏ tới hai nội dung khác nhau",
        failures=tuple(failures),
        measures={
            "effects": len(effects),
            "identities": len(identities),
            "shared_semantic_artifacts": shared,
        },
    )


def qr012_completeness(run: RunQualityInputV1) -> RuleOutcome:
    failures: list[str] = []
    documents = [doc for doc in run.documents if doc.unit_kind == "DOCUMENT"]
    for doc in run.documents:
        missing = [module for module in _modules(doc) if doc.output(module) is None]
        if missing:
            failures.append(f"{doc.asset_id}:MISSING:{','.join(missing)}")
            continue
        if doc.unit_kind != "DOCUMENT" or "L2-M07" not in _modules(doc):
            continue
        chunk_set = None if doc.chunks is None else doc.chunks.chunk_set_id
        unindexed = [
            item.kind for item in run.embedding_sets if chunk_set not in item.chunk_set_ids
        ]
        if unindexed:
            failures.append(f"{doc.asset_id}:NOT_INDEXED:{','.join(unindexed)}")
    needs_index = any("L2-M07" in _modules(doc) for doc in documents)
    if needs_index and not run.embedding_sets:
        failures.append("NO_SEALED_EMBEDDING_SET")
    expected = len(run.documents) + (1 if needs_index and not run.embedding_sets else 0)
    return _ratio(
        "QR-012",
        "run",
        expected,
        expected - len(failures),
        message="Mọi đơn vị có đủ output; tài liệu được lập chỉ mục",
        failures=tuple(failures),
        measures={
            "documents": len(documents),
            "record_collections": len(run.documents) - len(documents),
            "other_assets": len(run.other_assets),
            "indexes": {item.kind: item.vector_count for item in run.embedding_sets},
        },
        empty_proof="RUN_HAS_NO_UNITS",
    )


def evaluate_run(run: RunQualityInputV1) -> tuple[RuleOutcome, ...]:
    return (qr002_run_binding(run), qr011_unique(run), qr012_completeness(run))


def qr016_manifest(
    *,
    entries: list[tuple[str, str, str]],
    allowed: Mapping[str, str],
    manifest_checksum: str,
    recomputed_checksum: str,
    head_manifest_id: str | None,
    manifest_id: str,
) -> RuleOutcome:
    """Every manifest entry is an exact evaluated owner output; head names it."""
    failures = [
        f"{group}:{artifact_id}"
        for group, artifact_id, checksum in entries
        if allowed.get(artifact_id) != checksum
    ]
    if manifest_checksum != recomputed_checksum:
        failures.append("MANIFEST_CHECKSUM_UNSTABLE")
    if head_manifest_id != manifest_id:
        failures.append("HEAD_NOT_ADVANCED")
    expected = len(entries) + 2
    return _ratio(
        "QR-016",
        "run",
        expected,
        expected - len(failures),
        message="Manifest chứa đúng tham chiếu đã kiểm định, head trỏ đúng",
        evidence=(f"manifest:{manifest_id}",),
        failures=tuple(failures),
    )


__all__ = [
    "BUNDLE",
    "BUNDLE_ID",
    "DESCRIPTIONS",
    "DOCUMENT_OUTPUTS",
    "RULES",
    "RULE_NAMES",
    "SCOPES",
    "ReviewStateV1",
    "RuleOutcome",
    "RunContextV1",
    "cross_source_pending",
    "evaluate_document",
    "evaluate_run",
    "m05_references",
    "processor_counts",
    "qr016_manifest",
    "run_context",
]
