# Mô hình dữ liệu: L3-M02 — Vector Index

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m02_vector_index`](../../src/data_platform/layer3_storage/m02_vector_index) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Schema `layer3_vector`; vai `l3_m02_migrator/writer/reader`.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer3_vector.m02_artifact_items` | 9 |  |
| `layer3_vector.m02_artifact_versions` | 16 |  |
| `layer3_vector.m02_audit_events` | 7 |  |
| `layer3_vector.m02_chunk_versions` | 22 |  |
| `layer3_vector.m02_current_scope_projections` | 11 |  |
| `layer3_vector.m02_dense_vectors` | 11 |  |
| `layer3_vector.m02_embedding_profiles` | 21 |  |
| `layer3_vector.m02_lexical_term_weights` | 8 |  |
| `layer3_vector.m02_lexical_vectors` | 11 |  |
| `layer3_vector.m02_manifest_artifacts` | 6 |  |
| `layer3_vector.m02_manifest_bindings` | 8 |  |
| `layer3_vector.m02_memberships` | 12 |  |
| `layer3_vector.m02_page_receipts` | 19 |  |
| `layer3_vector.m02_visibility_commands` | 7 |  |
| `layer3_vector.m02_vocabulary_terms` | 8 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer3_vector.m02_artifact_items`** — **row_id** (Integer), organization_id (String), artifact_id (String), artifact_version (Integer), item_kind (String), item_id (String), item_version (Integer), ordinal (Integer), owner_checksum (String)  
Ràng buộc duy nhất: (organization_id,artifact_id,artifact_version,item_kind,item_id,item_version)

**`layer3_vector.m02_artifact_versions`** — **row_id** (Integer), organization_id (String), artifact_id (String), artifact_version (Integer), artifact_checksum (String), group_kind (String), producer_module (String), collection_root (String), profile_root (String), expected_item_count (Integer), state (String), verified_item_count (Integer), verified_root (String), failure_code (String), created_at (DateTime), verified_at (DateTime)  
Ràng buộc duy nhất: (organization_id,artifact_id,artifact_version)

**`layer3_vector.m02_audit_events`** — **event_sequence** (BigInteger), organization_id (String), event_type (String), correlation_id (String), outcome_code (String), safe_metadata (JSON), occurred_at (DateTime)

**`layer3_vector.m02_chunk_versions`** — **row_id** (Integer), organization_id (String), chunk_id (String), chunk_version (Integer), chunk_checksum (String), chunk_set_id (String), artifact_version (Integer), artifact_checksum (String), ordinal (Integer), asset_id (String), document_id (String), document_type (String), classification (String), text_masked (Text), text_checksum (String), citation_map_id (String), citation_map_version (Integer), citation_checksum (String), citation_map (JSON), evidence_reference_ids (JSON), source_reference_ids (JSON), created_at (DateTime)  
Ràng buộc duy nhất: (organization_id,chunk_id,chunk_version)

**`layer3_vector.m02_current_scope_projections`** — **organization_id** (String), **scope_key** (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), receipt_id (String), receipt_checksum (String), projection_version (BigInteger), activated_at (DateTime), revoked_at (DateTime), correlation_id (String)

**`layer3_vector.m02_dense_vectors`** — **row_id** (Integer), organization_id (String), profile_root (String), chunk_id (String), chunk_version (Integer), artifact_id (String), artifact_version (Integer), row_checksum (String), vector_checksum (String), embedding (Vector1024), created_at (DateTime)  
Ràng buộc duy nhất: (organization_id,profile_root,chunk_id,chunk_version)

**`layer3_vector.m02_embedding_profiles`** — **row_id** (Integer), organization_id (String), profile_root (String), profile_id (String), kind (String), dimension (Integer), model_id (String), model_revision (String), execution_kind (String), tokenizer_root (String), preprocessing_root (String), masking_root (String), analyzer_root (String), vocabulary_root (String), corpus_constants_root (String), k1 (Float), b (Float), document_count (Integer), average_length (Float), profile_checksum (String), created_at (DateTime)  
Ràng buộc duy nhất: (organization_id,profile_root)

**`layer3_vector.m02_lexical_term_weights`** — **row_id** (BigInteger), organization_id (String), profile_root (String), chunk_id (String), chunk_version (Integer), term_id (Integer), weight (Float), pair_ordinal (Integer)  
Ràng buộc duy nhất: (organization_id,profile_root,chunk_id,chunk_version,term_id)

**`layer3_vector.m02_lexical_vectors`** — **row_id** (Integer), organization_id (String), profile_root (String), vocabulary_root (String), chunk_id (String), chunk_version (Integer), artifact_id (String), artifact_version (Integer), vector_checksum (String), nonzero_count (Integer), created_at (DateTime)  
Ràng buộc duy nhất: (organization_id,profile_root,chunk_id,chunk_version)

**`layer3_vector.m02_manifest_artifacts`** — **row_id** (Integer), organization_id (String), manifest_id (String), manifest_version (Integer), artifact_id (String), artifact_version (Integer)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version,artifact_id,artifact_version)

**`layer3_vector.m02_manifest_bindings`** — **row_id** (Integer), organization_id (String), scope_key (String), manifest_id (String), manifest_version (Integer), manifest_checksum (String), registered_at (DateTime), correlation_id (String)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version)

**`layer3_vector.m02_memberships`** — **row_id** (Integer), organization_id (String), manifest_id (String), manifest_version (Integer), item_kind (String), item_id (String), item_version (Integer), artifact_id (String), artifact_version (Integer), state (String), valid_from (DateTime), tombstoned_at (DateTime)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version,item_kind,item_id,item_version)

**`layer3_vector.m02_page_receipts`** — **row_id** (Integer), organization_id (String), manifest_id (String), manifest_version (Integer), group_kind (String), artifact_id (String), artifact_version (Integer), page_key (String), page_number (Integer), owner_page_checksum (String), item_count (Integer), item_root (String), inserted_count (Integer), unchanged_count (Integer), reference_receipt_id (String), reference_receipt_checksum (String), idempotency_key_hash (String), committed_at (DateTime), correlation_id (String)  
Ràng buộc duy nhất: (organization_id,manifest_id,manifest_version,group_kind,artifact_id,artifact_version,page_key)(organization_id,idempotency_key_hash)

**`layer3_vector.m02_visibility_commands`** — **command_id** (String), command_checksum (String), organization_id (String), scope_key (String), status (String), projection_version (BigInteger), applied_at (DateTime)

**`layer3_vector.m02_vocabulary_terms`** — **row_id** (Integer), organization_id (String), profile_root (String), vocabulary_root (String), term_id (Integer), token (String), document_frequency (Integer), term_checksum (String)  
Ràng buộc duy nhất: (organization_id,profile_root,term_id)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `RunStatus` | `COMPLETED`, `PARTIAL`, `FAILED_RETRYABLE`, `FAILED_INTEGRITY` |
| `SearchPathName` | `EXACT`, `HNSW_STRICT_ITERATIVE`, `HNSW_BOUNDED_WITH_EXACT_FALLBACK` |
| `ArtifactState` | `MATERIALIZING`, `VERIFIED`, `FAILED_INTEGRITY` |
| `MembershipState` | `MATERIALIZED`, `CURRENT`, `HISTORICAL`, `REVOKED` |
| `Role` | `writer`, `reader` |
| `DenseMode` | `EXACT`, `HNSW_STRICT_ITERATIVE`, `HNSW_BOUNDED_WITH_EXACT_FALLBACK` |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `GroupKind` | `CHUNK_SETS`, `EMBEDDING_SETS` |
| `SearchPath` | `EXACT`, `HNSW_STRICT_ITERATIVE`, `HNSW_BOUNDED_WITH_EXACT_FALLBACK` |
| `ContentErrorCode` | `L3-M02-FORBIDDEN`, `L3-M02-TENANT-MISMATCH`, `L3-M02-VISIBILITY-MISMATCH`, `L3-M02-QUERY-INVALID`, `L3-M02-NOT-READY`, `L3-M02-RETRYABLE-STORE` |
| `ProfileErrorCode` | `L3-M02-FORBIDDEN`, `L3-M02-TENANT-MISMATCH`, `L3-M02-VISIBILITY-MISMATCH`, `L3-M02-NOT-READY`, `L3-M02-RETRYABLE-STORE` |
| `SearchErrorCode` | `L3-M02-FORBIDDEN`, `L3-M02-TENANT-MISMATCH`, `L3-M02-VISIBILITY-MISMATCH`, `L3-M02-PROFILE-MISMATCH`, `L3-M02-QUERY-INVALID`, `L3-M02-NOT-READY`, `L3-M02-RETRYABLE-STORE` |
| `VisibilityErrorCode` | `L3-M02-VISIBILITY-CONFLICT`, `L3-M02-HEAD-REGRESSION`, `L3-M02-MANIFEST-NOT-VERIFIED`, `L3-M02-RECEIPT-MISMATCH`, `L3-M02-TENANT-MISMATCH`, `L3-M02-RETRYABLE-STORE` |
| `WriteErrorCode` | `L3-M02-INTEGRITY-CONFLICT`, `L3-M02-TENANT-MISMATCH`, `L3-M02-REFERENCE-GAP`, `L3-M02-PROFILE-MISMATCH`, `L3-M02-DIMENSION-MISMATCH`, `L3-M02-NONFINITE-VECTOR`, `L3-M02-INCOMPLETE-SET`, `L3-M02-RETRYABLE-STORE` |

## 4. Quy tắc toàn vẹn

- Không DELETE, không grant bảng gốc cho Layer 4.
- Membership: `HISTORICAL` khi bị thay; revoke tạo tombstone.
- Root được tái lập trước khi `VERIFIED`; lỗi toàn vẹn → `FAILED_INTEGRITY` và manifest không thể xác nhận.
