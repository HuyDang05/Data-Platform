# Mô hình dữ liệu: L2-M04 — Data Cleaning & Normalization

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m04_cleaning_normalization`](../../src/data_platform/layer2_processing/m04_cleaning_normalization) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Metadata, chính sách và lineage trong `layer2_processing`; nội dung chuẩn hóa ở object store (`m04_batch_pages` giữ con trỏ).

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer2_processing.m04_batch_pages` | 8 |  |
| `layer2_processing.m04_batch_receipts` | 8 |  |
| `layer2_processing.m04_canonical_schemas` | 8 |  |
| `layer2_processing.m04_checkpoints` | 8 |  |
| `layer2_processing.m04_command_inbox` | 8 |  |
| `layer2_processing.m04_content_staging` | 8 |  |
| `layer2_processing.m04_duplicate_groups` | 8 |  |
| `layer2_processing.m04_duplicate_members` | 8 |  |
| `layer2_processing.m04_field_index` | 8 |  |
| `layer2_processing.m04_input_receipts` | 8 |  |
| `layer2_processing.m04_lineage_edges` | 8 |  |
| `layer2_processing.m04_outputs` | 12 |  |
| `layer2_processing.m04_policy_assignments` | 8 |  |
| `layer2_processing.m04_policy_history` | 8 |  |
| `layer2_processing.m04_policy_versions` | 8 |  |
| `layer2_processing.m04_rejected_records` | 8 |  |
| `layer2_processing.m04_schema_baseline_candidates` | 8 |  |
| `layer2_processing.m04_schema_baselines` | 8 |  |
| `layer2_processing.m04_sessions` | 9 |  |
| `layer2_processing.m04_status_outbox` | 8 |  |
| `layer2_processing.m04_transformation_events` | 8 |  |
| `layer2_processing.m04_unit_receipts` | 8 |  |
| `layer2_processing.m04_validation_observations` | 12 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer2_processing.m04_batch_pages`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_batch_receipts`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_canonical_schemas`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_checkpoints`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_command_inbox`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_content_staging`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_duplicate_groups`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_duplicate_members`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_field_index`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_input_receipts`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_lineage_edges`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_outputs`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary), lineage_key (String), policy_binding_digest (String), output_id (String), output_version (BigInteger)

**`layer2_processing.m04_policy_assignments`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_policy_history`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_policy_versions`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_rejected_records`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_schema_baseline_candidates`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_schema_baselines`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_sessions`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary), semantic_effect_key (String)

**`layer2_processing.m04_status_outbox`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_transformation_events`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_unit_receipts`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m04_validation_observations`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary), run_id (String), source_id (String), asset_id (String), severity (String)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `SessionState` | `RECEIVED`, `RESOLVING_INPUT`, `NORMALIZING`, `REVIEW_REQUIRED`, `SEALING`, `RETRY_WAIT`, `SUCCEEDED`, `FAILED`, `QUARANTINED` |
| `PolicyKind` | `NORMALIZATION`, `MAPPING` |
| `CheckpointKind` | `RECORD`, `DOCUMENT`, `TERMINAL` |
| `InputKind` | `RAW_ENVELOPE_BATCH`, `RAW_ENVELOPE_COLLECTION`, `DOCUMENT_EXTRACTION_BATCH` |
| `OutputKind` | `NORMALIZED_RECORD`, `NORMALIZED_ARTIFACT` |
| `Completeness` | `COMPLETE`, `REVIEW_REQUIRED` |
| `ObservationCode` | `FIELD_ADDED`, `FIELD_REMOVED`, `TYPE_CHANGED`, `MIXED_SHAPE`, `UNMAPPED_FIELD`, `UNMAPPED_ENUM`, `LOCALE_AMBIGUOUS`, `TIMEZONE_MISSING`, `CURRENCY_AMBIGUOUS`, `UNIT_UNKNOWN`, `INVALID_FORMAT`, `DUPLICATE_CANDIDATE`, `REQUIRED_FIELD_MISSING`, `NULL_NOT_ALLOWED`, `PHONE_REGION_MISSING`, `UNIT_INCOMPATIBLE`, `REDACTED_FIELD`, `BOUND_EXCEEDED`, `CANONICAL_CONSTRAINT_VIOLATION`, `POLICY_MISMATCH` |
| `ObservationSeverity` | `INFO`, `WARNING`, `ERROR` |
| `DocumentElementKind` | `TEXT_BLOCK`, `HEADING`, `PARAGRAPH`, `TABLE`, `TABLE_ROW`, `CELL` |
| `UnicodeMode` | `PRESERVE`, `NFC`, `NFKC` |
| `WhitespaceMode` | `PRESERVE`, `TRIM_EDGES`, `COLLAPSE_INTERNAL`, `TRIM_AND_COLLAPSE` |
| `CaseMode` | `PRESERVE`, `LOWER`, `UPPER`, `CASEFOLD` |
| `UnknownFieldAction` | `OBSERVE_AND_REVIEW`, `REJECT`, `IGNORE` |
| `InvalidValueAction` | `OBSERVE`, `REJECT_RECORD`, `FAIL_BATCH` |
| `FieldState` | `VALID`, `MISSING`, `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED` |
| `EmptySubtype` | `ZERO_LENGTH`, `WHITESPACE_ONLY`, `EMPTY_COLLECTION`, `EMPTY_OBJECT` |
| `ValueKind` | `TEXT`, `BOOLEAN`, `INTEGER`, `DECIMAL`, `DATE`, `LOCAL_TIME`, `LOCAL_DATETIME`, `OFFSET_DATETIME`, `INSTANT`, `DURATION`, `EMAIL`, `PHONE`, `CUSTOMER_CODE`, `MONEY`, `QUANTITY`, `ENUM`, `ARRAY`, `OBJECT` |
| `EvidenceSupportRole` | `PRIMARY`, `CORROBORATING`, `CONTRADICTING`, `CONTEXT` |
| `SourceFieldAvailabilityV1` | `PRESENT`, `NOT_PROVIDED`, `NOT_APPLICABLE` |
| `ChunkingStructuralRole` | `DOCUMENT_ROOT`, `HEADING`, `PARAGRAPH`, `LIST_ITEM`, `TABLE_ROW`, `CODE_BLOCK`, `JSON_BLOCK`, `RECORD_FIELD` |
| `ChunkingSourceGranularity` | `FIELD`, `ELEMENT`, `SPAN`, `CELL` |

## 4. Quy tắc toàn vẹn

- Batch đã niêm phong không đổi.
- Mỗi đầu ra có tham chiếu bằng chứng.
- Assignment chính sách xác định phiên bản dùng cho một run.
