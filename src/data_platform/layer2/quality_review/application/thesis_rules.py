"""Thesis rule bundle ``thesis-m08-rules-v1``: deterministic QR-001..QR-016.

Every rule is a pure function of the exact producer outputs a run handed to
M08 (:mod:`public.v1.thesis`) and returns :class:`RuleOutcome` values carrying
the status, the counted denominator, measures and the exact evidence it read.
Nothing here performs I/O, reads a clock or calls a model, so re-evaluating
the same inputs reproduces the same results and checksums.

Rules that the current corpus cannot exercise are NOT_APPLICABLE with an
explicit proof instead of being silently skipped.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Any

from data_platform.layer2.quality_review.domain.quality_rules import RULE_IDS
from data_platform.layer2.quality_review.domain.results import RuleResult, RuleStatus
from data_platform.layer2.quality_review.domain.rules import (
    Dimension,
    QualityRule,
    RuleBundle,
    WaiverPolicy,
)
from data_platform.layer2.quality_review.public.v1.thesis import (
    DocumentInputV1,
    EmbeddingSetViewV1,
    RunQualityInputV1,
)

BUNDLE_ID = "thesis-m08-rules-v1"
MAX_CHUNK_TOKENS = 700
NORM_TOLERANCE = 1e-3
#: Required per-document producer outputs (documents-only thesis policy).
DOCUMENT_OUTPUTS = {
    "L2-M03": "DOCUMENT_EXTRACTION_BATCH",
    "L2-M04": "NORMALIZATION_BATCH",
    "L2-M05": "ENTITY_RESOLUTION_BATCH",
    "L2-M06": "SEMANTIC_BATCH",
    "L2-M07": "CHUNK_SET",
}
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w-])(?:\+?84|0)\d(?:[ .-]?\d){8,9}(?![\w-])")
_WORD = re.compile(r"\w", re.UNICODE)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")

#: (rule id, dimension, blocking, waiver, weight, scope, description)
_DEFINITIONS: tuple[tuple[str, Dimension, bool, WaiverPolicy, int, str, str], ...] = (
    (
        "QR-001",
        Dimension.VALIDITY_SCHEMA,
        True,
        WaiverPolicy.NEVER,
        1,
        "DOCUMENT",
        "Đủ output M03-M07 đúng loại, đọc được qua reader công khai, đoạn có văn bản và checksum",
    ),
    (
        "QR-002",
        Dimension.CONSISTENCY_REFERENTIAL,
        True,
        WaiverPolicy.NEVER,
        1,
        "DOCUMENT+RUN",
        "Checksum đầu vào khớp tham chiếu M01; bộ đoạn là bộ hiện hành; RUN_OUTPUT_SET khớp",
    ),
    (
        "QR-003",
        Dimension.EVIDENCE_SUPPORT,
        True,
        WaiverPolicy.NEVER,
        2,
        "DOCUMENT",
        "Trích dẫn của M07 và bằng chứng M04 của M06 trỏ đúng dòng nguồn",
    ),
    (
        "QR-004",
        Dimension.EVIDENCE_SUPPORT,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "DOCUMENT",
        "Kết quả M06 đã chấp nhận có bằng chứng PRIMARY và phủ đủ 100%",
    ),
    (
        "QR-005",
        Dimension.CONSISTENCY_REFERENTIAL,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "DOCUMENT",
        "Bằng chứng M06 trỏ tới đối tượng M05 tồn tại với đúng checksum",
    ),
    (
        "QR-006",
        Dimension.TIMELINESS,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "DOCUMENT",
        "Chính sách hiệu lực theo thời gian",
    ),
    (
        "QR-007",
        Dimension.POLICY_CONFIDENCE,
        True,
        WaiverPolicy.NEVER,
        1,
        "DOCUMENT",
        "Không lộ email / số điện thoại chưa che trong văn bản đoạn",
    ),
    (
        "QR-008",
        Dimension.COMPLETENESS,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "DOCUMENT",
        "Mọi dòng M04 có chữ đều nằm trong ít nhất một đoạn",
    ),
    (
        "QR-009",
        Dimension.VALIDITY_SCHEMA,
        True,
        WaiverPolicy.NEVER,
        1,
        "DOCUMENT",
        "Đoạn ≤700 token; vector dense đúng chiều, hữu hạn, chuẩn L2; vector BM25 hợp lệ; "
        "chỉ mục phủ bộ đoạn",
    ),
    (
        "QR-010",
        Dimension.LINEAGE,
        True,
        WaiverPolicy.NEVER,
        1,
        "DOCUMENT",
        "Chuỗi nguồn -> M03 -> M04 -> M06 -> M07 liền mạch, ngữ cảnh đoạn chỉ từ M06 ACCEPTED",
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
        "Mọi tài liệu có đủ output và nằm trong mọi chỉ mục hiện hành",
    ),
    (
        "QR-013",
        Dimension.POLICY_CONFIDENCE,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "DOCUMENT",
        "Tỉ lệ kết quả M06 đã chấp nhận (sau review)",
    ),
    (
        "QR-014",
        Dimension.TIMELINESS,
        False,
        WaiverPolicy.AUTHORIZED_REVIEW,
        1,
        "DOCUMENT",
        "Giá trị trong miền hợp lệ (token, điểm tin cậy, độ phủ)",
    ),
    (
        "QR-015",
        Dimension.POLICY_CONFIDENCE,
        True,
        WaiverPolicy.NEVER,
        1,
        "DOCUMENT",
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
)


def _checksum(material: Any) -> str:
    import json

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
        return RULE_IDS[self.rule_id]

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


# -- per-document rules ------------------------------------------------------------
def qr001_schema(doc: DocumentInputV1) -> RuleOutcome:
    failures: list[str] = []
    expected = 0
    for module, kind in DOCUMENT_OUTPUTS.items():
        expected += 1
        output = doc.output(module)
        if output is None or output.artifact_kind != kind or output.state != "SUCCEEDED":
            failures.append(f"{module}:OUTPUT_MISSING")
    views = {
        "L2-M04": doc.normalized,
        "L2-M05": doc.entities,
        "L2-M06": doc.semantics,
        "L2-M07": doc.chunks,
    }
    for module, view in views.items():
        expected += 1
        if view is None or not view.resolved:
            failures.append(f"{module}:UNREADABLE:{getattr(view, 'error', None) or 'MISSING'}")
    chunks = () if doc.chunks is None else doc.chunks.chunks
    expected += 1
    if doc.chunks is not None and len(chunks) != len(doc.chunks.chunk_ids):
        failures.append("L2-M07:CHUNKS_MISSING")
    for chunk in chunks:
        expected += 1
        if not chunk.text.strip() or not _HEX64.match(chunk.content_checksum):
            failures.append(f"chunk:{chunk.chunk_id}:INVALID_CONTENT")
    return _ratio(
        "QR-001",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Output và nội dung đoạn hợp lệ",
        evidence=tuple(f"{item.module}:{item.artifact_id}" for item in doc.outputs),
        failures=tuple(failures),
        measures={"chunks": len(chunks)},
    )


def qr002_binding(doc: DocumentInputV1) -> RuleOutcome:
    checks: list[tuple[str, bool]] = []
    m04, m05, m06, m07 = (doc.output(module) for module in ("L2-M04", "L2-M05", "L2-M06", "L2-M07"))
    if doc.normalized is not None and m04 is not None:
        checks.append(("M04_ROOT", doc.normalized.checksum == m04.checksum))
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


def qr003_evidence(doc: DocumentInputV1) -> RuleOutcome:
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
    cited = 0
    for item in () if doc.semantics is None else doc.semantics.items:
        for evidence in item.evidence:
            if evidence.owner != "L2-M04" or evidence.kind != "NORMALIZED_DOCUMENT_ELEMENT":
                continue
            expected += 1
            cited += 1
            if evidence.object_id not in elements:
                failures.append(f"m06:{item.artifact_id}:evidence:{evidence.object_id}")
    return _ratio(
        "QR-003",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Trích dẫn trỏ đúng dòng nguồn M04",
        failures=tuple(failures),
        measures={"chunk_lines": lines, "m06_evidence": cited},
    )


def qr004_support(doc: DocumentInputV1) -> RuleOutcome:
    accepted = [
        item
        for item in (() if doc.semantics is None else doc.semantics.items)
        if item.disposition == "ACCEPTED"
    ]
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
    expected = 0
    failures: list[str] = []
    for item in () if doc.semantics is None else doc.semantics.items:
        if item.disposition not in {"ACCEPTED", "REVIEW_REQUIRED"}:
            continue
        for evidence in item.evidence:
            if evidence.owner != "L2-M05":
                continue
            expected += 1
            if objects.get(evidence.object_id) != evidence.checksum:
                failures.append(f"{item.artifact_id}:{evidence.kind}:{evidence.object_id}")
    measures: dict[str, Any] = {}
    if doc.entities is not None:
        measures = {
            "members": doc.entities.member_count,
            "snapshots": doc.entities.snapshot_count,
            "relations": doc.entities.relation_count,
            "m05_review_requirements": doc.entities.review_requirement_count,
        }
    return _ratio(
        "QR-005",
        doc.asset_id,
        expected,
        expected - len(failures),
        message="Tham chiếu thực thể M05 tồn tại",
        failures=tuple(failures),
        warn_at=0.9,
        measures=measures,
        empty_proof="NO_M05_EVIDENCE_IN_SEMANTICS",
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


def qr007_pii(doc: DocumentInputV1) -> RuleOutcome:
    chunks = () if doc.chunks is None else doc.chunks.chunks
    failures: list[str] = []
    found = Counter[str]()
    for chunk in chunks:
        emails = len(_EMAIL.findall(chunk.text))
        phones = len(_PHONE.findall(chunk.text))
        found["EMAIL"] += emails
        found["PHONE"] += phones
        if emails or phones:
            failures.append(chunk.chunk_id)
    return _ratio(
        "QR-007",
        doc.asset_id,
        len(chunks),
        len(chunks) - len(failures),
        message="Văn bản đoạn không lộ email/số điện thoại",
        failures=tuple(failures),
        measures={"unmasked_email": found["EMAIL"], "unmasked_phone": found["PHONE"]},
        empty_proof="NO_CHUNKS",
    )


def qr008_coverage(doc: DocumentInputV1) -> RuleOutcome:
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


def qr010_lineage(doc: DocumentInputV1) -> RuleOutcome:
    failures: list[str] = []
    expected = 0
    for module in ("L2-M03", "L2-M04", "L2-M06", "L2-M07"):
        expected += 1
        if doc.output(module) is None:
            failures.append(f"{module}:LINK_MISSING")
    if doc.chunks is not None:
        expected += 1
        if doc.chunks.asset_id not in {None, doc.asset_id}:
            failures.append("L2-M07:ASSET_MISMATCH")
        accepted = {
            item.artifact_id
            for item in (() if doc.semantics is None else doc.semantics.items)
            if item.disposition == "ACCEPTED"
        }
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
    for item in () if doc.semantics is None else doc.semantics.items:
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


def qr013_confidence(doc: DocumentInputV1, reviews: Mapping[str, ReviewStateV1]) -> RuleOutcome:
    counts = _review_counts(doc, reviews)
    accepted = counts.get("accepted", 0) + counts.get("approved", 0)
    decided = accepted + counts.get("rejected_by_review", 0)
    expected = decided + counts.get("pending", 0)
    if expected == 0:
        return RuleOutcome(
            "QR-013",
            doc.asset_id,
            "NOT_APPLICABLE",
            "Không có kết quả M06",
            proof="NO_SEMANTIC_ARTIFACTS",
            measures=counts,
        )
    status = "PASS" if counts.get("pending", 0) == 0 else "WARN"
    return RuleOutcome(
        "QR-013",
        doc.asset_id,
        status,
        "Tỉ lệ kết quả M06 đã chấp nhận",
        expected=expected,
        valid=accepted,
        measures=counts,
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
    for item in () if doc.semantics is None else doc.semantics.items:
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
        for item in (() if doc.semantics is None else doc.semantics.items)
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
        empty_proof="NO_REVIEW_DECISIONS_FOR_DOCUMENT",
    )


DocumentRule = Callable[..., RuleOutcome]


def evaluate_document(
    doc: DocumentInputV1,
    *,
    embedding_sets: tuple[EmbeddingSetViewV1, ...],
    reviews: Mapping[str, ReviewStateV1],
) -> tuple[RuleOutcome, ...]:
    return (
        qr001_schema(doc),
        qr002_binding(doc),
        qr003_evidence(doc),
        qr004_support(doc),
        qr005_entities(doc),
        qr006_temporal(doc),
        qr007_pii(doc),
        qr008_coverage(doc),
        qr009_vectors(doc, embedding_sets),
        qr010_lineage(doc),
        qr013_confidence(doc, reviews),
        qr014_values(doc),
        qr015_review_effects(doc, reviews),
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
    for doc in run.documents:
        missing = [module for module in DOCUMENT_OUTPUTS if doc.output(module) is None]
        if missing:
            failures.append(f"{doc.asset_id}:MISSING:{','.join(missing)}")
            continue
        chunk_set = None if doc.chunks is None else doc.chunks.chunk_set_id
        unindexed = [
            item.kind for item in run.embedding_sets if chunk_set not in item.chunk_set_ids
        ]
        if unindexed:
            failures.append(f"{doc.asset_id}:NOT_INDEXED:{','.join(unindexed)}")
    if not run.embedding_sets:
        failures.append("NO_SEALED_EMBEDDING_SET")
    expected = len(run.documents) + (0 if run.embedding_sets else 1)
    return _ratio(
        "QR-012",
        "run",
        expected,
        expected - len(failures),
        message="Mọi tài liệu có đủ output và được lập chỉ mục",
        failures=tuple(failures),
        measures={
            "documents": len(run.documents),
            "other_assets": len(run.other_assets),
            "indexes": {item.kind: item.vector_count for item in run.embedding_sets},
        },
        empty_proof="RUN_HAS_NO_DOCUMENTS",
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
    "SCOPES",
    "ReviewStateV1",
    "RuleOutcome",
    "evaluate_document",
    "evaluate_run",
    "qr016_manifest",
]
