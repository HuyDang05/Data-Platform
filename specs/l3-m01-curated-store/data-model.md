# Mô hình dữ liệu: L3-M01 — Curated Data Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m01_curated_store`](../../src/data_platform/layer3_storage/m01_curated_store) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Schema `layer3_curated` với bảng định danh, phiên bản, membership, quan hệ, sự thật và biên nhận.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer3_curated.m01_artifact_versions` | 16 |  |
| `layer3_curated.m01_audit_events` | 7 |  |
| `layer3_curated.m01_curated_objects` | 9 |  |
| `layer3_curated.m01_current_scope_projections` | 10 |  |
| `layer3_curated.m01_document_element_versions` | 15 |  |
| `layer3_curated.m01_document_identities` | 5 |  |
| `layer3_curated.m01_entity_identities` | 5 |  |
| `layer3_curated.m01_entity_member_versions` | 8 |  |
| `layer3_curated.m01_entity_relation_versions` | 12 |  |
| `layer3_curated.m01_entity_versions` | 10 |  |
| `layer3_curated.m01_fact_identities` | 5 |  |
| `layer3_curated.m01_manifest_bindings` | 11 |  |
| `layer3_curated.m01_member_output_refs` | 6 |  |
| `layer3_curated.m01_memberships` | 12 |  |
| `layer3_curated.m01_page_receipts` | 19 |  |
| `layer3_curated.m01_record_identities` | 5 |  |
| `layer3_curated.m01_record_lookup_keys` | 6 |  |
| `layer3_curated.m01_record_versions` | 12 |  |
| `layer3_curated.m01_reference_bindings` | 11 |  |
| `layer3_curated.m01_semantic_fact_versions` | 8 |  |
| `layer3_curated.m01_visibility_commands` | 7 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer3_curated.m01_artifact_versions`** — **row_id** (Integer), organization_id (String), artifact_id (String), artifact_version (Integer), artifact_checksum (String), group_kind (String), producer_module (String), contract_name (String), contract_version (String), expected_item_count (Integer), expected_root (String), state (String), verified_item_count (Integer), verified_root (String), created_at (DateTime), verified_at (DateTime)  
Ràng buộc duy nhất: (organization_id,artifact_id,artifact_version)

**`layer3_curated.m01_audit_events`** — **event_sequence** (BigInteger), organization_id (String), event_type (String), correlation_id (String), outcome_code (String), safe_metadata (JSON), occurred_at (DateTime)

**`layer3_curated.m01_curated_objects`** — **row_id** (Integer), organization_id (String), object_kind (String), object_identity (String), object_version (Integer), artifact_id (String), artifact_version (Integer), artifact_checksum (String), body (JSON)  
Ràng buộc duy nhất: (organization_id,object_kind,object_identity,object_version)

**`layer3_curated.m01_current_scope_projections`** — **organization_id** (String), **scope_key** (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), receipt_id (String), receipt_checksum (String), projection_version (BigInteger), activated_at (DateTime), correlation_id (String)

**`layer3_curated.m01_document_element_versions`** — **row_id** (Integer), organization_id (String), document_id (String), element_id (String), version (Integer), reading_order (Integer), parent_element_id (String), role (String), text (Text), text_checksum (String), citation_locator (JSON), source_asset_id (String), artifact_id (String), artifact_version (Integer), checksum (String)  
Ràng buộc duy nhất: (organization_id,document_id,version,element_id)(organization_id,document_id,version,reading_order)

**`layer3_curated.m01_document_identities`** — **organization_id** (String), **document_id** (String), kind (String), source_asset_id (String), created_at (DateTime)

**`layer3_curated.m01_entity_identities`** — **organization_id** (String), **entity_id** (String), kind (String), source_asset_id (String), created_at (DateTime)

**`layer3_curated.m01_entity_member_versions`** — **row_id** (Integer), organization_id (String), member_id (String), version (Integer), artifact_id (String), artifact_version (Integer), checksum (String), body (JSON)  
Ràng buộc duy nhất: (organization_id,member_id,version)

**`layer3_curated.m01_entity_relation_versions`** — **row_id** (Integer), organization_id (String), relation_id (String), version (Integer), subject_id (String), predicate (String), object_id (String), confidence_bp (Integer), evidence_root (String), artifact_id (String), artifact_version (Integer), checksum (String)  
Ràng buộc duy nhất: (organization_id,relation_id,version)

**`layer3_curated.m01_entity_versions`** — **row_id** (Integer), organization_id (String), entity_id (String), version (Integer), snapshot_id (String), predecessor_snapshot_id (String), attributes (JSON), artifact_id (String), artifact_version (Integer), checksum (String)  
Ràng buộc duy nhất: (organization_id,entity_id,version)

**`layer3_curated.m01_fact_identities`** — **organization_id** (String), **fact_id** (String), kind (String), source_asset_id (String), created_at (DateTime)

**`layer3_curated.m01_manifest_bindings`** — **row_id** (Integer), organization_id (String), scope_key (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), lifecycle (String), completeness (String), route_reference (String), registered_at (DateTime), correlation_id (String)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version)

**`layer3_curated.m01_member_output_refs`** — **row_id** (Integer), organization_id (String), member_version_id (String), entity_id (String), entity_type (String), output_checksum (String)  
Ràng buộc duy nhất: (organization_id,member_version_id,entity_id)

**`layer3_curated.m01_memberships`** — **row_id** (Integer), organization_id (String), manifest_id (String), manifest_version (Integer), object_kind (String), object_identity (String), object_version (Integer), artifact_id (String), artifact_version (Integer), state (String), valid_from (DateTime), tombstoned_at (DateTime)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version,object_kind,object_identity,object_version)

**`layer3_curated.m01_page_receipts`** — **row_id** (Integer), organization_id (String) → organization_id, manifest_id (String), manifest_version (Integer), group_kind (String), artifact_id (String) → artifact_id, artifact_version (Integer) → artifact_version, page_key (String), page_number (Integer), page_checksum (String), item_count (Integer), item_root (String), inserted_count (Integer), unchanged_count (Integer), validation_receipt_id (String), validation_receipt_checksum (String), idempotency_key_hash (String), committed_at (DateTime), correlation_id (String)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version,group_kind,artifact_id,artifact_version,page_key)

**`layer3_curated.m01_record_identities`** — **organization_id** (String), **record_key** (String), kind (String), source_asset_id (String), created_at (DateTime)

**`layer3_curated.m01_record_lookup_keys`** — **row_id** (Integer), organization_id (String), output_checksum (String), field_path (String), key_kind (String), key_value (String)  
Ràng buộc duy nhất: (organization_id,output_checksum,field_path,key_kind,key_value)

**`layer3_curated.m01_record_versions`** — **row_id** (Integer), organization_id (String), record_key (String), version (Integer), collection (String), business_key (String), source_record_reference (String), artifact_id (String), artifact_version (Integer), fields (JSON), checksum (String), created_at (DateTime)  
Ràng buộc duy nhất: (organization_id,record_key,version)

**`layer3_curated.m01_reference_bindings`** — **row_id** (Integer), organization_id (String), object_kind (String), object_identity (String), object_version (Integer), reference_kind (String), reference_id (String), reference_checksum (String), validation_receipt_id (String), validation_receipt_checksum (String), validated_at (DateTime)  
Ràng buộc duy nhất: (organization_id,object_kind,object_identity,object_version,reference_kind,reference_id)

**`layer3_curated.m01_semantic_fact_versions`** — **row_id** (Integer), organization_id (String), fact_id (String), version (Integer), artifact_id (String), artifact_version (Integer), checksum (String), body (JSON)  
Ràng buộc duy nhất: (organization_id,fact_id,version)

**`layer3_curated.m01_visibility_commands`** — **command_id** (String), command_checksum (String), organization_id (String), scope_key (String), status (String), projection_version (BigInteger), applied_at (DateTime)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `RunStatus` | `COMPLETED`, `PARTIAL`, `FAILED_RETRYABLE`, `FAILED_INTEGRITY` |
| `ArtifactState` | `MATERIALIZING`, `VERIFIED`, `FAILED_INTEGRITY` |
| `FieldState` | `VALID`, `MISSING`, `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED` |
| `EmptySubtype` | `ZERO_LENGTH`, `WHITESPACE_ONLY`, `EMPTY_COLLECTION`, `EMPTY_OBJECT` |
| `ValueKind` | `TEXT`, `BOOLEAN`, `INTEGER`, `DECIMAL`, `DATE`, `LOCAL_TIME`, `LOCAL_DATETIME`, `OFFSET_DATETIME`, `INSTANT`, `DURATION`, `EMAIL`, `PHONE`, `CUSTOMER_CODE`, `MONEY`, `QUANTITY`, `ENUM`, `ARRAY`, `OBJECT` |
| `KeyKind` | `NAME`, `CODE`, `EMAIL`, `PHONE` |
| `MembershipState` | `MATERIALIZED`, `CURRENT`, `HISTORICAL`, `REVOKED` |

## 4. Quy tắc toàn vẹn

- Cùng identity/version khác checksum không được ghi đè.
- Current projection đổi bằng CAS theo projection version.
- Lịch sử được giữ.
