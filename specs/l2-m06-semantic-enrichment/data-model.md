# Mô hình dữ liệu: L2-M06 — Semantic Enrichment & Relation Extraction

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m06_semantic_enrichment`](../../src/data_platform/layer2_processing/m06_semantic_enrichment) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Artefact, payload, cache lời gọi mô hình trong `layer2_processing.m06_*`.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer2_processing.m06_artifact_heads` | 8 |  |
| `layer2_processing.m06_artifacts` | 8 |  |
| `layer2_processing.m06_batch_outbox` | 8 |  |
| `layer2_processing.m06_batch_pages` | 8 |  |
| `layer2_processing.m06_batches` | 8 |  |
| `layer2_processing.m06_checkpoints` | 8 |  |
| `layer2_processing.m06_command_inbox` | 8 |  |
| `layer2_processing.m06_conflicts` | 8 |  |
| `layer2_processing.m06_effects` | 8 |  |
| `layer2_processing.m06_evidence_bindings` | 8 |  |
| `layer2_processing.m06_invocations` | 8 |  |
| `layer2_processing.m06_payloads` | 8 |  |
| `layer2_processing.m06_registry` | 8 |  |
| `layer2_processing.m06_review_outbox` | 8 |  |
| `layer2_processing.m06_review_receipts` | 8 |  |
| `layer2_processing.m06_review_requirements` | 8 |  |
| `layer2_processing.m06_sessions` | 8 |  |
| `layer2_processing.m06_status_outbox` | 8 |  |
| `layer2_processing.m06_work_units` | 8 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer2_processing.m06_artifact_heads`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_artifacts`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_batch_outbox`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_batch_pages`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_batches`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_checkpoints`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_command_inbox`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_conflicts`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_effects`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_evidence_bindings`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_invocations`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_payloads`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_registry`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_review_outbox`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_review_receipts`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_review_requirements`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_sessions`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_status_outbox`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m06_work_units`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `ReceiptState` | `APPLIED`, `REJECTED_STALE`, `REJECTED_INVALID`, `REWORK_REQUESTED`, `DUPLICATE_REUSED` |
| `ArtifactKind` | `METADATA`, `ENRICHMENT_VALUE`, `MENTION`, `CLAIM`, `RELATION`, `ASSESSMENT` |
| `CalibrationState` | `CALIBRATED`, `UNCALIBRATED`, `REVIEW_ONLY` |
| `Disposition` | `ACCEPTED`, `REVIEW_REQUIRED`, `REJECTED` |
| `SemanticErrorCode` | `UNSUPPORTED_SEMANTIC_SCHEMA`, `INVALID_TAXONOMY`, `INVALID_EVIDENCE`, `INSUFFICIENT_SUPPORT`, `INTEGRITY_MISMATCH`, `ORGANIZATION_MISMATCH`, `REFERENCE_REVOKED`, `CONFLICTING_POLICY`, `BOUNDED_WORK_EXCEEDED`, `BUDGET_EXCEEDED`, `STALE_FENCE`, `STALE_REVIEW_OUTCOME`, `UNCERTAIN_PROVIDER_EFFECT`, `BLOCKED_CONFIGURATION`, `INVALID_TRANSITION` |
| `SessionState` | `NEW`, `RUNNING`, `WAITING_REVIEW`, `SEALED`, `FAILED`, `CANCELLED` |
| `WorkState` | `PENDING`, `RUNNING`, `VALIDATED`, `COMMITTED`, `WAITING_REVIEW`, `FAILED_RETRYABLE`, `FAILED_TERMINAL`, `CANCELLED` |
| `SubjectKind` | `CANONICAL_ENTITY`, `DOCUMENT`, `DOCUMENT_MENTION`, `RECORD` |
| `ValueState` | `VALID`, `MISSING`, `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED`, `CONFLICT` |
| `ExecutionMode` | `RULE_ONLY`, `SINGLE_AGENT`, `MULTI_AGENT` |
| `TruthValue` | `TRUE`, `FALSE`, `UNKNOWN` |
| `ConditionOperator` | `ATOM`, `AND`, `OR`, `NOT` |
| `ClaimPolarity` | `POSITIVE`, `NEGATIVE`, `UNKNOWN` |
| `ClaimModality` | `FACT`, `ALLEGATION`, `INFERENCE`, `REQUIREMENT`, `PERMISSION`, `PROHIBITION`, `UNKNOWN` |
| `SemanticRelationType` | `PLACED`, `RAISED_BY`, `CONCERNS_ORDER`, `MENTIONS`, `MENTIONS_POLICY`, `ASSESSED_UNDER` |
| `SemanticExecutionMode` | `RULE_ONLY`, `SINGLE_AGENT`, `MULTI_AGENT_BOUNDED` |
| `SemanticSubjectKind` | `CANONICAL_ENTITY`, `DOCUMENT`, `DOCUMENT_MENTION`, `RECORD` |
| `SemanticValueState` | `VALID`, `MISSING`, `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED`, `CONFLICT` |
| `SemanticArtifactKind` | `SEMANTIC_METADATA`, `ENRICHMENT_VALUE`, `ENTITY_MENTION`, `SEMANTIC_CLAIM`, `RELATIONSHIP_CLAIM`, `DERIVED_ASSESSMENT` |

## 4. Quy tắc toàn vẹn

- Phiên bản kết quả bất biến; chỉ head thay đổi.
- Mỗi outcome review có đúng một biên nhận idempotent.
- Không có kết quả không bằng chứng.
