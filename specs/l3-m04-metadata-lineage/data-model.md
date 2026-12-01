# Mô hình dữ liệu: L3-M04 — Metadata, Evidence & Lineage Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m04_metadata_lineage`](../../src/data_platform/layer3_storage/m04_metadata_lineage) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Schema `layer3_catalog`: manifest, route, job, checkpoint, receipt, head, lineage, evidence, audit.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer3_catalog.m04_artifact_catalog` | 11 |  |
| `layer3_catalog.m04_audit_events` | 8 |  |
| `layer3_catalog.m04_checkpoints` | 9 |  |
| `layer3_catalog.m04_current_heads` | 9 |  |
| `layer3_catalog.m04_evidence_pointers` | 12 |  |
| `layer3_catalog.m04_inbox` | 10 |  |
| `layer3_catalog.m04_job_references` | 6 |  |
| `layer3_catalog.m04_jobs` | 18 |  |
| `layer3_catalog.m04_lineage_edges` | 13 |  |
| `layer3_catalog.m04_manifest_entries` | 14 |  |
| `layer3_catalog.m04_manifest_groups` | 8 |  |
| `layer3_catalog.m04_manifest_omissions` | 9 |  |
| `layer3_catalog.m04_manifests` | 14 |  |
| `layer3_catalog.m04_memberships` | 9 |  |
| `layer3_catalog.m04_outbox` | 8 |  |
| `layer3_catalog.m04_receipts` | 17 |  |
| `layer3_catalog.m04_reconciliation_cursors` | 9 |  |
| `layer3_catalog.m04_reference_receipts` | 14 |  |
| `layer3_catalog.m04_resync_requests` | 12 |  |
| `layer3_catalog.m04_routes` | 14 |  |
| `layer3_catalog.m04_source_references` | 10 |  |
| `layer3_catalog.m04_store_results` | 7 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer3_catalog.m04_artifact_catalog`** — **organization_id** (String), **catalog_object_id** (String), store_module (String), object_kind (String), public_object_id (String), object_version (Integer), object_checksum (String), manifest_id (String), manifest_version (Integer), state (String), safe_metadata (JSON)  
Ràng buộc duy nhất: (organization_id,store_module,object_kind,public_object_id,object_version)

**`layer3_catalog.m04_audit_events`** — **event_sequence** (BigInteger), organization_id (String), principal_id (String), purpose_code (String), correlation_id (String), event_type (String), safe_metadata (JSON), occurred_at (DateTime)

**`layer3_catalog.m04_checkpoints`** — **job_id** (String), **route_key** (String), page_number (Integer), page_checksum (String), accumulated_count (Integer), accumulated_root (String), lease_revision (BigInteger), fence (BigInteger), recorded_at (DateTime)

**`layer3_catalog.m04_current_heads`** — **organization_id** (String), **scope_key** (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), receipt_id (String), receipt_checksum (String), head_token (Text), advanced_at (DateTime)

**`layer3_catalog.m04_evidence_pointers`** — **row_id** (BigInteger), organization_id (String), evidence_id (String), evidence_version (Integer), evidence_checksum (String), evidence_kind (String), support_role (String), catalog_object_id (String), source_reference_id (String), locator (JSON), state (String), missing_codes (JSON)  
Ràng buộc duy nhất: (organization_id,evidence_id,evidence_version,evidence_checksum)

**`layer3_catalog.m04_inbox`** — **dedupe_id** (String), organization_id (String), original_event_type (String), canonical_event_type (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), state (String), received_at (DateTime), processed_at (DateTime)

**`layer3_catalog.m04_job_references`** — **job_id** (String), **reference_id** (String), organization_id (String), reference_kind (String), declared (Boolean), registered_at (DateTime)

**`layer3_catalog.m04_jobs`** — **job_id** (String), organization_id (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), state (String), attempt (Integer), next_retry_at (DateTime), lease_owner (String), lease_revision (BigInteger), fence (BigInteger), lease_expires_at (DateTime), safe_error_code (String), created_at (DateTime), updated_at (DateTime), phase (String), planned_entry_count (Integer), planned_at (DateTime)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version,manifest_checksum)

**`layer3_catalog.m04_lineage_edges`** — **organization_id** (String), **edge_id** (String), **edge_version** (Integer), edge_checksum (String), from_type (String), from_id (String), to_type (String), to_id (String), edge_kind (String), assertion_class (String), required (Boolean), state (String), missing_reason (String)

**`layer3_catalog.m04_manifest_entries`** — **row_id** (BigInteger), organization_id (String), manifest_id (String), manifest_version (Integer), group_kind (String), artifact_id (String), artifact_version (Integer), artifact_checksum (String), accepted (Boolean), applicable (Boolean), state (String), producer_module (String), source_reference_ids (JSON), evidence_reference_ids (JSON)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version,group_kind,artifact_id,artifact_version)

**`layer3_catalog.m04_manifest_groups`** — **row_id** (BigInteger), organization_id (String), manifest_id (String), manifest_version (Integer), group_kind (String), required (Boolean), applicable (Boolean), applicability_proof (Text)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version,group_kind)

**`layer3_catalog.m04_manifest_omissions`** — **row_id** (BigInteger), organization_id (String), manifest_id (String), manifest_version (Integer), group_kind (String), target_id (String), reason_code (String), omitted_count (Integer), omitted_root (String)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version,group_kind,target_id)

**`layer3_catalog.m04_manifests`** — **row_id** (BigInteger), organization_id (String), scope_key (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), root_run_id (String), generation (Integer), lifecycle (String), completeness (String), quality_report_id (String), lineage_root (String), entry_root (String), registered_at (DateTime)  
Ràng buộc duy nhất: (organization_id,scope_key,manifest_version)(organization_id,manifest_id,manifest_version,manifest_checksum)

**`layer3_catalog.m04_memberships`** — **row_id** (BigInteger), organization_id (String), scope_key (String), catalog_object_id (String), manifest_id (String), manifest_version (Integer), state (String), valid_from (DateTime), ended_at (DateTime)  
Ràng buộc duy nhất: (organization_id,scope_key,catalog_object_id,manifest_id,manifest_version)

**`layer3_catalog.m04_outbox`** — **event_id** (String), organization_id (String), event_type (String), aggregate_id (String), payload (JSON), state (String), available_at (DateTime), published_at (DateTime)

**`layer3_catalog.m04_receipts`** — **receipt_id** (String), job_id (String), organization_id (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), state (String), receipt_checksum (String), required_entry_count (Integer), verified_entry_count (Integer), failed_entry_count (Integer), omissions (JSON), reference_root (String), evidence_root (String), lineage_root (String), started_at (DateTime), finished_at (DateTime)  
Ràng buộc duy nhất: (job_id)

**`layer3_catalog.m04_reconciliation_cursors`** — **organization_id** (String), **cursor_kind** (String), **partition_key** (String), opaque_cursor (Text), watermark (String), lease_revision (BigInteger), fence (BigInteger), last_success_at (DateTime), safe_error_code (String)

**`layer3_catalog.m04_reference_receipts`** — **receipt_id** (String), job_id (String), organization_id (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), reference_root (String), reference_count (Integer), evidence_root (String), declared_lineage_root (String), required_links_complete (Boolean), receipt_checksum (String), state (String), issued_at (DateTime)  
Ràng buộc duy nhất: (job_id)

**`layer3_catalog.m04_resync_requests`** — **resync_id** (String), organization_id (String), idempotency_key (String), principal_id (String), purpose_code (String), reason_code (String), mode (String), selector (JSON), state (String), created_at (DateTime), finished_at (DateTime), safe_error_code (String)  
Ràng buộc duy nhất: (organization_id,idempotency_key)

**`layer3_catalog.m04_routes`** — **route_key** (String), job_id (String), store_module (String), artifact_id (String), artifact_version (Integer), artifact_checksum (String), state (String), group_kind (String), producer_module (String), attempt (Integer), item_count (Integer), item_root (String), safe_error_code (String), updated_at (DateTime)  
Ràng buộc duy nhất: (job_id,store_module,artifact_id,artifact_version)

**`layer3_catalog.m04_source_references`** — **row_id** (BigInteger), organization_id (String), source_reference_id (String), reference_version (Integer), reference_checksum (String), provider (String), source_asset_id (String), availability (JSON), safe_values (JSON), verified_at (DateTime)  
Ràng buộc duy nhất: (organization_id,source_reference_id,reference_version,reference_checksum)

**`layer3_catalog.m04_store_results`** — **row_id** (BigInteger), receipt_id (String), store_module (String), state (String), item_count (Integer), item_root (String), projection_version (BigInteger)  
Ràng buộc duy nhất: (receipt_id,store_module)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `MetadataLineageStatus` | `NOT_CONFIGURED`, `NOT_MIGRATED`, `WAITING_FOR_DEPENDENCY`, `DEGRADED`, `AVAILABLE` |
| `JobState` | `PENDING`, `RUNNING`, `COMPLETED`, `PARTIAL_FAILED`, `FAILED_INTEGRITY`, `FAILED_RETRYABLE`, `SUPERSEDED_BEFORE_SYNC`, `REVOKED` |
| `EntryState` | `PENDING`, `FETCHED`, `VERIFIED`, `INDEXED`, `FAILED_INTEGRITY`, `FAILED_RETRYABLE`, `OMITTED` |
| `RegistrationDecision` | `REGISTERED`, `UNCHANGED`, `CONFLICT` |
| `Capability` | `NOT_CONFIGURED`, `NOT_MIGRATED`, `WAITING_FOR_DEPENDENCY`, `DEGRADED`, `AVAILABLE` |
| `ReceiptState` | `PENDING`, `PARTIAL_FAILED`, `FAILED_INTEGRITY`, `COMPLETED`, `REVOKED` |
| `StoreModule` | `L3-M01`, `L3-M02`, `L3-M03` |
| `RouteState` | `PLANNED`, `QUEUED`, `DISPATCHED`, `VERIFIED`, `FAILED_RETRYABLE`, `FAILED_INTEGRITY` |
| `JobPhase` | `PLANNING`, `ISSUING`, `DISPATCHING`, `WAITING`, `DONE` |
| `JobOutcome` | `WAITING`, `COMPLETED`, `FAILED_INTEGRITY`, `FAILED_RETRYABLE`, `EXHAUSTED` |
| `PublicLifecycle` | `PUBLISHED`, `SUPERSEDED`, `REVOKED` |
| `Availability` | `PRESENT`, `NOT_PROVIDED`, `NOT_APPLICABLE` |
| `GroupKind` | `NORMALIZED_TEXT`, `NORMALIZED_RECORDS`, `ENTITY_RESOLUTION`, `SEMANTIC_ARTIFACTS`, `CHUNK_SETS`, `EMBEDDING_SETS` |
| `StoreModuleV1` | `L3-M01`, `L3-M02`, `L3-M03` |

## 4. Vòng đời và quy tắc chuyển trạng thái

- Capability: `NOT_CONFIGURED`, `NOT_MIGRATED`, `WAITING_FOR_DEPENDENCY`, `DEGRADED`, `AVAILABLE`.

## 5. Quy tắc toàn vẹn

- Writer cũ/stale không thay được head mới.
- Receipt chỉ hoàn tất khi mọi entry và lineage bắt buộc đã xác minh.
- Revoke bỏ quyền current nhưng giữ lịch sử.
