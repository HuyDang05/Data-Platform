# Mô hình dữ liệu: L2-M07 — Chunking & Embedding

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m07_chunking_embedding`](../../src/data_platform/layer2_processing/m07_chunking_embedding) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Chunk, loại trừ, liên kết, tập embedding, con trỏ current trong `layer2_processing.m07_*`.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer2_processing.m07_cache_entries` | 9 |  |
| `layer2_processing.m07_checkpoints` | 9 |  |
| `layer2_processing.m07_chunk_sets` | 9 |  |
| `layer2_processing.m07_chunks` | 9 |  |
| `layer2_processing.m07_citations` | 9 |  |
| `layer2_processing.m07_command_inbox` | 9 |  |
| `layer2_processing.m07_descriptors` | 9 |  |
| `layer2_processing.m07_effects` | 9 |  |
| `layer2_processing.m07_embedding_jobs` | 9 |  |
| `layer2_processing.m07_exclusions` | 9 |  |
| `layer2_processing.m07_links` | 9 |  |
| `layer2_processing.m07_outbox` | 9 |  |
| `layer2_processing.m07_sessions` | 9 |  |
| `layer2_processing.m07_vector_shards` | 9 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer2_processing.m07_cache_entries`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_checkpoints`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_chunk_sets`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_chunks`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_citations`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_command_inbox`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_descriptors`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_effects`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_embedding_jobs`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_exclusions`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_links`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_outbox`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_sessions`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m07_vector_shards`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `ContentState` | `GENERATED`, `VALIDATED`, `SKIPPED_LOW_VALUE`, `FAILED` |
| `EmbeddingState` | `NOT_REQUESTED`, `QUEUED`, `EMBEDDED`, `NOT_EMBEDDED_POLICY`, `FAILED` |
| `LinkKind` | `NEXT`, `PREVIOUS`, `SAME_SECTION`, `CONDITION_DEPENDENCY`, `TABLE_CONTINUATION` |
| `CitationKind` | `SOURCE`, `GENERATED_SEPARATOR`, `GENERATED_LABEL`, `MASK_TOKEN` |
| `ItemResultState` | `VECTOR`, `TRANSIENT_FAILURE`, `PERMANENT_FAILURE` |
| `M07ErrorCode` | `PROFILE_MISSING`, `CAPABILITY_UNAVAILABLE`, `DIMENSION_MISMATCH`, `PROFILE_FINGERPRINT_MISMATCH`, `CACHE_CORRUPT`, `OVERSIZE_MODEL_LIMIT`, `TOKEN_BUDGET_CONFLICT`, `EVIDENCE_UNRESOLVABLE`, `RESOURCE_LIMIT`, `ACCESS_DENIED`, `STALE_INPUT`, `RESPONSE_INTEGRITY_FAILURE`, `INVALID_TRANSITION`, `VECTOR_INVALID` |
| `ExecutionKind` | `REAL_MODEL`, `DEVELOPMENT_LOCAL`, `TEST_FAKE`, `LEXICAL` |
| `SessionState` | `NEW`, `RUNNING`, `CANCELLING`, `COMPLETED`, `FAILED`, `CANCELLED` |
| `SetState` | `DRAFT`, `READY`, `COMMITTED`, `SUPERSEDED` |
| `SpanRole` | `PRIMARY`, `OVERLAP`, `HEADER_CONTEXT`, `DEPENDENCY_CONTEXT` |
| `PartitionKind` | `DOCUMENT`, `RECORD`, `SECTION`, `ACCESS` |
| `UnitKind` | `HEADING`, `LIST_ITEM`, `PARAGRAPH`, `TABLE_HEADER`, `TABLE_ROW`, `CODE`, `JSON`, `CONDITION`, `EXCEPTION` |
| `CitationSegmentKind` | `SOURCE`, `GENERATED_SEPARATOR`, `GENERATED_LABEL`, `MASK_TOKEN` |
| `ChunkLinkKind` | `NEXT`, `PREVIOUS`, `SAME_SECTION`, `CONDITION_DEPENDENCY`, `TABLE_CONTINUATION` |
| `InputMode` | `DOCUMENT_TEXT`, `RECORD_TEXT`, `SEMANTIC_TEXT` |
| `Sensitivity` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `ErrorCode` | `L2-EMBEDDING-PROFILE-MISSING`, `CAPABILITY_UNAVAILABLE`, `L2-EMBEDDING-DIMENSION-MISMATCH`, `PROFILE_FINGERPRINT_MISMATCH`, `CACHE_CORRUPT`, `OVERSIZE_MODEL_LIMIT`, `TOKEN_BUDGET_CONFLICT`, `EVIDENCE_UNRESOLVABLE`, `RESOURCE_LIMIT`, `ACCESS_DENIED`, `STALE_INPUT`, `RESPONSE_INTEGRITY_FAILURE` |
| `EmbeddingResultState` | `EMBEDDED`, `SKIPPED`, `FAILED` |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `Operation` | `READ_CHUNK_PAGE`, `OPEN_MASKED_TEXT`, `RESOLVE_EMBEDDING_SET`, `READ_EMBEDDING_PAGE`, `OPEN_DENSE_PAYLOAD`, `READ_LEXICAL_PROFILE` |
| `MaterializationErrorCode` | `L2-M07-MATERIALIZATION-FORBIDDEN`, `L2-M07-MATERIALIZATION-NOT-FOUND`, `L2-M07-MATERIALIZATION-TENANT-MISMATCH`, `L2-M07-MATERIALIZATION-BINDING-MISMATCH`, `L2-M07-MATERIALIZATION-ROOT-MISMATCH`, `L2-M07-MATERIALIZATION-CURSOR-INVALID`, `L2-M07-MATERIALIZATION-UNAVAILABLE` |
| `QueryPreparationErrorCode` | `L2-M07-QUERY-TENANT-MISMATCH`, `L2-M07-QUERY-PROFILE-NOT-FOUND`, `L2-M07-QUERY-PROFILE-MISMATCH`, `L2-M07-QUERY-ANALYZER-MISMATCH`, `L2-M07-QUERY-DENSE-NOT-READY`, `L2-M07-QUERY-INVALID` |

## 4. Quy tắc toàn vẹn

- Chunk set bất biến, phiên bản artifact luôn 1.
- Root được tính lại trước khi trả; hỏng một dòng là `L2-M07-MATERIALIZATION-ROOT-MISMATCH`.
- Văn bản nguồn theo dòng (chưa che) không rời M07.
