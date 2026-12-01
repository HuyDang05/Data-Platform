# Mô hình dữ liệu: L2-M03 — Document Content Extraction

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m03_document_extraction`](../../src/data_platform/layer2_processing/m03_document_extraction) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Metadata `layer2_processing.m03_*` (migration `l2m03_0001`); nội dung ở object store.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer2_processing.m03_command_inbox` | 7 |  |
| `layer2_processing.m03_content_staging` | 7 |  |
| `layer2_processing.m03_document_versions` | 10 |  |
| `layer2_processing.m03_element_index` | 8 |  |
| `layer2_processing.m03_extraction_checkpoints` | 15 |  |
| `layer2_processing.m03_extraction_sessions` | 10 |  |
| `layer2_processing.m03_raw_file_receipts` | 8 |  |
| `layer2_processing.m03_sealed_roots` | 6 |  |
| `layer2_processing.m03_status_outbox` | 8 |  |
| `layer2_processing.m03_unit_receipts` | 9 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer2_processing.m03_command_inbox`** — **organization_id** (String), **command_id** (UUID), command_digest (String), semantic_effect_key (String), session_id (UUID), delivery_count (Integer), accepted_at (DateTime)

**`layer2_processing.m03_content_staging`** — **organization_id** (String), **content_key** (String), kind (String), checksum (String), size_bytes (BigInteger), linked (Boolean), cleanup_eligible_at (DateTime)

**`layer2_processing.m03_document_versions`** — **organization_id** (String), **document_version_id** (String), session_id (UUID), raw_file_sha256 (String), parser_policy_digest (String), output_checksum (String), root_checksum (String), element_count (Integer), completeness (String), sealed_at (DateTime)

**`layer2_processing.m03_element_index`** — **organization_id** (String), **document_version_id** (String), **reading_order** (BigInteger), element_id (String), unit_id (String), content_offset (BigInteger), content_length (BigInteger), element_checksum (String)

**`layer2_processing.m03_extraction_checkpoints`** — **organization_id** (String), **checkpoint_reference_id** (UUID), session_id (UUID), sequence (BigInteger), prior_checkpoint_reference_id (UUID), source_binding_digest (String), raw_file_identity_digest (String), parser_policy_digest (String), phase (String), position_kind (String), position_primary (BigInteger), position_secondary (BigInteger), unit_batch_id (String), checksum (String), committed_at (DateTime)

**`layer2_processing.m03_extraction_sessions`** — **organization_id** (String), **session_id** (UUID), semantic_effect_key (String), state (String), revision (BigInteger), fencing_token (BigInteger), attempt (Integer), max_attempts (Integer), deadline_at (DateTime), checkpoint_reference_id (UUID)

**`layer2_processing.m03_raw_file_receipts`** — **organization_id** (String), **session_id** (UUID), immutable_binding_digest (String), expected_size (BigInteger), next_offset (BigInteger), range_chain_checksum (String), sealed_sha256 (String), content_key (String)

**`layer2_processing.m03_sealed_roots`** — **organization_id** (String), **root_checksum** (String), document_version_id (String), content_key (String), canonical_size_bytes (BigInteger), sealed (Boolean)

**`layer2_processing.m03_status_outbox`** — **organization_id** (String), **status_id** (UUID), command_id (UUID), payload (LargeBinary), payload_digest (String), state (String), attempts (Integer), next_attempt_at (DateTime)

**`layer2_processing.m03_unit_receipts`** — **organization_id** (String), **unit_id** (String), session_id (UUID), sequence (BigInteger), first_reading_order (BigInteger), last_reading_order (BigInteger), element_count (Integer), checksum (String), content_key (String)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `Phase` | `MATERIALIZING`, `PARSING`, `TERMINAL` |
| `PositionKind` | `RAW_BYTES`, `PDF`, `DOCX`, `TXT`, `EOF` |
| `ElementKind` | `TEXT_BLOCK`, `PARAGRAPH`, `HEADING`, `TABLE`, `CELL` |
| `DocumentFormat` | `PDF`, `DOCX`, `TXT` |
| `SessionState` | `ACCEPTED`, `MATERIALIZING`, `PARSING`, `SEALING`, `SUCCEEDED`, `RETRYABLE_FAILED`, `NON_RETRYABLE_FAILED`, `REFERENCE_REVOKED` |
| `CapabilityStatus` | `IMPLEMENTED`, `PLANNED_NOT_IMPLEMENTED`, `UNSUPPORTED` |

## 4. Quy tắc toàn vẹn

- Tài liệu đã niêm phong không đổi.
- Mỗi phần tử có trích dẫn tới file gốc.
- Checksum file được xác minh trước khi parse.
