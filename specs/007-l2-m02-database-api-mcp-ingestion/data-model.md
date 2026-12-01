# Mô hình dữ liệu: L2-M02 — Database, API & MCP Ingestion

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2/database_api_mcp_ingestion`](../../src/data_platform/layer2/database_api_mcp_ingestion) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Metadata trong `layer2_processing.m02_*` (migration `l2m02_0001`); nội dung ở object store.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer2_processing.m02_batch_receipts` | 19 |  |
| `layer2_processing.m02_collection_pages` | 7 |  |
| `layer2_processing.m02_collection_roots` | 15 |  |
| `layer2_processing.m02_command_inbox` | 7 |  |
| `layer2_processing.m02_content_staging` | 7 |  |
| `layer2_processing.m02_ingestion_checkpoints` | 12 |  |
| `layer2_processing.m02_ingestion_sessions` | 29 |  |
| `layer2_processing.m02_raw_envelope_index` | 8 |  |
| `layer2_processing.m02_read_observations` | 10 |  |
| `layer2_processing.m02_schema_drift_observations` | 11 |  |
| `layer2_processing.m02_status_outbox` | 9 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer2_processing.m02_batch_receipts`** — **organization_id** (String), **batch_reference_id** (UUID), session_id (UUID), sequence (BigInteger), semantic_batch_key (String), batch_id (String), input_cursor_digest (String), next_cursor_digest (String), content_key (String), content_checksum (String), format_version (String), record_count (Integer), raw_bson_bytes (BigInteger), canonical_bytes (BigInteger), source_observed_from (DateTime), source_observed_to (DateTime), ingested_at (DateTime), state (String), committed_at (DateTime)  
Ràng buộc duy nhất: (organization_id,semantic_batch_key)(organization_id,session_id,sequence)

**`layer2_processing.m02_collection_pages`** — **organization_id** (String), **root_reference_id** (UUID), **sequence** (BigInteger), batch_reference_id (UUID), batch_checksum (String), record_count (Integer), canonical_size_bytes (BigInteger)  
Ràng buộc duy nhất: (organization_id,root_reference_id,batch_reference_id)

**`layer2_processing.m02_collection_roots`** — **organization_id** (String), **root_reference_id** (UUID), session_id (UUID), root_checksum (String), page_count (BigInteger), total_record_count (BigInteger), total_canonical_size_bytes (BigInteger), first_page_sequence (BigInteger), last_page_sequence (BigInteger), source_observed_from (DateTime), source_observed_to (DateTime), terminal_checkpoint_reference_id (UUID), format_version (String), state (String), sealed_at (DateTime)  
Ràng buộc duy nhất: (organization_id,session_id)

**`layer2_processing.m02_command_inbox`** — **organization_id** (String), **command_id** (UUID), command_digest (String), semantic_effect_key (String), session_id (UUID), delivery_count (Integer), accepted_at (DateTime)

**`layer2_processing.m02_content_staging`** — **organization_id** (String), **content_key** (String), checksum (String), staged_at (DateTime), linked_batch_reference_id (UUID), cleanup_eligible_at (DateTime), attempt_count (Integer)

**`layer2_processing.m02_ingestion_checkpoints`** — **organization_id** (String), **checkpoint_reference_id** (UUID), session_id (UUID), sequence (BigInteger), prior_checkpoint_reference_id (UUID), opaque_cursor (Text), cursor_digest (String), binding_digest (String), batch_reference_id (UUID), is_terminal (Boolean), checksum (String), committed_at (DateTime)

**`layer2_processing.m02_ingestion_sessions`** — **organization_id** (String), **session_id** (UUID), run_id (UUID), step_run_id (UUID), snapshot_id (UUID), command_id (UUID), semantic_effect_key (String), source_binding_digest (String), source_id (UUID), config_version_id (UUID), manifest_id (UUID), manifest_version (BigInteger), reference_id (UUID), asset_id (String), adapter_key (String), adapter_version (String), adapter_checksum (String), provider_asset_id (String), provider_version (String), data_kind (String), read_policy_version (String), ordering_version (String), bson_format_version (String), state (String), current_fencing_token (BigInteger), current_checkpoint_sequence (BigInteger), revision (BigInteger), deadline_at (DateTime), terminal_at (DateTime)  
Ràng buộc duy nhất: (organization_id,semantic_effect_key,source_binding_digest)

**`layer2_processing.m02_raw_envelope_index`** — **organization_id** (String), **batch_reference_id** (UUID), **ordinal** (Integer), record_id (String), record_checksum (String), typed_id_checksum (String), content_offset (BigInteger), content_length (BigInteger)

**`layer2_processing.m02_read_observations`** — **organization_id** (String), **batch_reference_id** (UUID), provider_version (String), published_scope_digest (String), observation_mode (String), observation_boundary (String), source_observed_at (DateTime), record_count (Integer), raw_bson_bytes (BigInteger), read_policy_version (String)

**`layer2_processing.m02_schema_drift_observations`** — **organization_id** (String), **batch_reference_id** (UUID), **ordinal** (Integer), drift_class (String), field_path (String), field_path_hash (String), prior_type_signature (String), current_type_signature (String), affected_record_count (Integer), first_ordinal (Integer), last_ordinal (Integer)

**`layer2_processing.m02_status_outbox`** — **organization_id** (String), **status_id** (UUID), command_id (UUID), session_id (UUID), payload (LargeBinary), payload_digest (String), state (String), attempts (Integer), next_attempt_at (DateTime)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `FailureClass` | `RETRYABLE`, `NON_RETRYABLE`, `QUARANTINED`, `REFERENCE_INACTIVE` |
| `IngestionRoute` | `MONGODB`, `POSTGRESQL`, `REST_OPENAPI`, `MCP_READ_ONLY` |
| `CapabilityStatus` | `IMPLEMENTED`, `PLANNED_NOT_IMPLEMENTED`, `UNSUPPORTED` |
| `BsonTag` | `DOCUMENT`, `ARRAY`, `NULL`, `BOOLEAN`, `STRING`, `INT32`, `INT64`, `DOUBLE`, `DECIMAL128`, `DATE_TIME`, `OBJECT_ID`, `BINARY`, `TIMESTAMP`, `REGEX`, `MIN_KEY`, `MAX_KEY` |

## 4. Quy tắc toàn vẹn

- Batch đã commit không bị ghi lại.
- Thứ tự sequence liên tục khi niêm phong.
- Tham chiếu chỉ đọc được sau khi niêm phong.
