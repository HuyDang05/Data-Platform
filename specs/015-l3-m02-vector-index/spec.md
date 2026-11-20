# Module Specification: L3-M02 — Vector Index

**Tên tiếng Việt**: Chỉ mục vector và lexical có phiên bản cho Layer 4
**Status**: DRAFT — SPECIFICATION READY, IMPLEMENTATION NOT STARTED
**Owner**: Layer 3 / L3-M02
**Boundary**: Materialize `CHUNK_SETS` và `EMBEDDING_SETS` đã được L2-M08 phát hành; cung cấp write port cho composition Layer 3 và read-only search port cho Layer 4
**Date**: 2026-11-20
**Checkpoint**: L3-CP04
**Source baseline**: repository tại `6f13afd6b293283b91e8ab77986e9b4930bcc1bc`, đối chiếu hai tab Layer 3 của tài liệu thiết kế ngày 2026-11-20

## Purpose and outcomes

L3-M02 sở hữu kho truy xuất chunk, citation, dense embedding và lexical BM25 đã được L2-M07
tạo ra và L2-M08 phát hành. Module bảo toàn nội dung, profile, checksum, version và manifest
membership; nó không chia chunk, tạo embedding, tokenize, tính lại BM25/IDF, chọn model, rerank,
hợp nhất RRF hoặc tạo câu trả lời.

Kết quả quan sát được sau khi module hoàn thành:

- Layer 3 composition có thể materialize theo page/batch, resume an toàn và đối chiếu count/root
  trước khi L3-M04 cho phép receipt `COMPLETED` và chuyển current head.
- Layer 4 có thể gọi lexical hoặc dense top-k độc lập theo tenant, authorization, current scope
  hoặc manifest được pin, cùng các filter asset/document, document type và classification.
- Mỗi hit trả đúng chunk identity, artifact/manifest version, score và citation/evidence pointer;
  lịch sử vẫn truy vết được khi membership không còn current.
- Exact scan là oracle correctness trên corpus nhỏ; đường approximate chỉ được dùng khi parity/recall
  đã được đo và không làm sai baseline đã khóa.

## Repository baseline and truth classification

### Đã có trong Layer 2

- M07 tạo chunk có identity/version, ordered code-point spans, citation map, sensitivity,
  `text_checksum` và `ProtectedPayloadRefV1`; lexical corpus profile pin analyzer, `k1`, `b`,
  document count, average length, vocabulary và document frequency; dense row được canonicalize.
- M07 tạo `EmbeddingSetDescriptorV1` cho `SPARSE_BM25` hoặc `DENSE_FLOAT32_L2` với profile
  fingerprint, dimension, vector count và collection root. Runtime hiện có in-memory evaluation
  search A/B/C; đây không phải L3 vector index.
- Public `ChunkEmbeddingReaderV1` khai báo `resolve_chunk_set`, `read_chunk_page`, `read_chunk`,
  `resolve_citation`, `read_embedding_descriptor`, `open_vector_payload`; facade có tenant/auth
  check và fail khi loader thiếu.
- `open_vector_payload` hiện chỉ trả `VectorPayloadHandleV1` gồm payload reference/checksum/media
  type, không trả bytes hoặc vector. `DocumentChunkV1.text` cũng là protected handle, không phải
  masked text bytes. Public reader chưa có operation cho embedding-set descriptor, lexical shard,
  pinned vocabulary hoặc corpus constants.
- Không tìm thấy composition của `AuthorizedChunkEmbeddingReader` với loader thật hoặc contract
  test thực thi sáu operation nói trên. Vì vậy protocol/facade là code hiện hữu, nhưng khả năng đọc
  exact payload cho L3 chưa được coi là runtime-ready.
- M08 domain và publication có groups `CHUNK_SETS`, `EMBEDDING_SETS`, omissions, lifecycle và
  content checksum. `PublishedManifestReaderV2` hiện có application query, được nối vào
  `compose_m08()` và có contract test cho exact tenant/version/checksum và lifecycle. Discovery
  theo head/cursor vẫn chưa có trong public contract.

### L3-M02 sẽ xây

- Versioned chunk/citation/profile/dense/lexical read model, immutable artifact versions,
  manifest membership, current/historical projections và read-only Layer 4 search port.
- Paged idempotent writer, integrity validation, recovery result, exact scan, dense approximate
  path, lexical scoring từ M07 output và evidence phục vụ L3-CP04.
- Owned persistence namespace `layer3_vector` theo ADR-L3-004/005. PostgreSQL + pgvector,
  dense 1024 chiều/cosine và HNSW là constraint đã chốt; physical DDL, index parameters và query
  algorithm cụ thể thuộc bước plan.

### Thay đổi phụ trợ tối thiểu cần ở public reader Layer 2

- Bổ sung/version contract M07 để L3 đọc exact protected chunk text đã mask và exact dense row
  bytes/vector, không chỉ nhận opaque handle; giữ tenant, artifact/version/checksum/profile-root check.
- Bổ sung/version contract đọc embedding-set descriptor, lexical sparse rows, vocabulary term IDs,
  document frequencies, `k1`, `b`, document count, average length, analyzer/profile/vocabulary root
  và collection root/checksum đủ để tái kiểm chứng, không yêu cầu L3 đọc private store.
- Thêm producer/consumer contract tests cho mọi operation và consumer identity Layer 3; không nới
  lỏng consumer mặc định hoặc validation hiện có.
- Nếu L3-M04 reconciliation cần discovery, bổ sung public M08 list-head/list-published-since theo
  cursor. L3-M02 chỉ nhận route exact từ M04 và không tự chọn `latest`.

Không được bù contract gap bằng import internal M07, direct SQL vào `layer2_processing`, hoặc dùng
demo search M07 như storage API. Repo chưa có package `layer3/vector_index`, dependency pgvector,
migration hay test L3-M02; mọi tên contract/entity dưới đây là đề xuất cho bước plan.

## Actors

- **L3 materialization composition**: nhận exact route/checkpoint từ L3-M04, đọc public M07 và gọi writer.
- **L3-M04 Metadata, Evidence & Lineage Store**: sở hữu manifest registry, omission, checkpoint,
  receipt và current head; là authority duy nhất cho activation/deactivation membership.
- **Layer 4 retrieval planner**: gọi lexical/dense search độc lập, áp policy và hợp nhất bằng RRF
  khi cần; không ghi và không truy cập SQL/index vật lý.
- **Operator/auditor**: chạy resync qua M04, xem evidence parity/latency/integrity; không sửa vector.

## User scenarios and independent acceptance

### US-01 — Materialize published chunks and vectors without semantic drift (P1)

1. **Given** M08 phát hành exact `CHUNK_SETS`/`EMBEDDING_SETS`, **when** composition đọc đúng
   org/artifact/version/checksum/profile/collection root, **then** chunk, citation và vector được
   ghi đủ, đúng mapping và có result count/root đối chiếu được (`AC01`, `AC04`).
2. **Given** dense payload sai một byte, dimension, norm, profile hoặc có NaN/Inf, **when** write,
   **then** fail integrity và không current (`AC01`, `AC07`).
3. **Given** lexical output M07, **when** materialize, **then** term ID/weight/vocabulary/corpus
   constants giữ nguyên; L3 không tính lại IDF theo tenant/filter/manifest (`AC02`).

### US-02 — Search dense and lexical safely and independently (P1)

1. **Given** authorized Layer 4 request có exact visibility selector/profile/filter, **when** search
   A hoặc B, **then** chỉ trả hit cùng tenant/current scope và có score/citation (`AC08`).
2. **Given** corpus 391 chunk và 26 câu khóa, **when** chạy exact oracle rồi approximate path,
   **then** báo rank/score/recall diff theo tolerance đã công bố; path không đạt gate phải fallback
   exact cho corpus này (`AC02`, `AC09`, `AC10`).
3. **Given** Layer 4 cần hybrid, **when** gọi A và B, **then** M02 trả hai result set độc lập;
   RRF `k=60` chỉ xuất hiện ở consumer test/Layer 4 (`AC10`).

### US-03 — Preserve current membership and history (P1)

1. **Given** file manifest v1 `PARTIAL` rồi v2 bỏ/thêm chunk, **when** v2 receipt hoàn tất và M04
   chuyển head, **then** current view đổi atomically, chunk bị bỏ không còn search nhưng historical
   read được khi pin version và có quyền (`AC03`, `AC05`).
2. **Given** worker chết sau một page nhưng trước receipt, **when** resume/resync, **then** không có
   duplicate và không lộ result nửa vời (`AC06`).

### US-04 — Fail closed across tenant, reference and authorization boundaries (P1)

1. **Given** sai tenant/checksum/missing chunk/profile mismatch/incomplete embedding set, **when**
   materialize hoặc search, **then** fail closed, không overwrite và không đủ điều kiện receipt (`AC07`).
2. **Given** role không đủ hoặc classification filter loại hit, **when** search, **then** không lộ
   existence, text, PII, vector, secret hay cross-tenant hit (`AC11`).

## Scope

### In scope

- Chỉ materialize `CHUNK_SETS` và `EMBEDDING_SETS` exact, accepted, materializable do M08 phát hành.
- Chunk text đã mask, citation/code-point mapping, document metadata/classification, dense 1024-D
  L2-normalized và lexical BM25 cùng pinned profile/vocabulary/corpus constants.
- Immutable version/history, manifest membership, current projection, batch/page write, integrity,
  idempotency, conflict, checkpoint result và recovery.
- Dense/lexical top-k độc lập; tenant/auth/visibility/profile pin; asset/document, document type,
  classification filter; exact oracle và approximate parity evidence.
- Contract phụ thuộc tối thiểu với M07, M08/M04 và read-only Layer 4.

### Out of scope

- Lưu raw PDF/Mongo, sealed L2 copy, bucket/object store hoặc Raw Data Store cũ.
- Tự chạy M07, chia/rewrite chunk, unmask text, sinh embedding, đổi model, tokenize, tạo vocabulary,
  tính lại BM25/IDF, rerank, RRF hoặc response composition.
- Curated record/entity/fact (M01), graph (M03), manifest receipt/source-reference/lineage registry
  hoặc head authority (M04).
- Business HTTP API, Layer 4 query policy, request-time masking, L5 management data browser.
- SQL/DDL/Cypher, concrete table/index parameters, migration và implementation code trong bước specify.

## Inputs, outputs and ownership

| Flow | Owner/source of truth | L3-M02 behavior | Output/consumer |
| --- | --- | --- | --- |
| Manifest route/membership | M08 content, L3-M04 authority | Accept exact materializable entry; never infer latest; return verification result | L3-M04 receipt/current composition |
| `CHUNK_SETS` | L2-M07 | Preserve masked text, identity/order, metadata, spans/citation and roots | Chunk/citation projection for search hits |
| Lexical `EMBEDDING_SETS` | L2-M07 | Preserve sparse term IDs/weights and pinned vocabulary/corpus profile | Lexical top-k for Layer 4 |
| Dense `EMBEDDING_SETS` | L2-M07 | Preserve 1024-D normalized row, descriptor/profile/checksums | Dense top-k for Layer 4 |
| Checkpoint/receipt/head | L3-M04 | Report committed page/count/root; never issue receipt or select head | Atomic visibility authority |
| Search request | Layer 4 | Enforce tenant/auth/visibility/profile/filter; return independent A or B result | Layer 4 retrieval/RRF/evidence |

## Public contracts

| Contract | Producer | Consumers | Version / maturity | Required behavior and compatibility |
| --- | --- | --- | --- | --- |
| `PublishedManifestReaderV2` | L2-M08 | L3-M04 only | EXISTING v2, runtime-wired read-by-ID | Exact org/id/version/checksum/lifecycle; discovery delta may be additive/versioned |
| `ChunkEmbeddingReaderV1` | L2-M07 | Current L5; future L3 composition | PARTIAL EXISTING v1 | Six protocol methods exist; runtime loader/consumer tests and payload accessibility unproven |
| M07 materialization payload reader | L2-M07 | L3 composition for M02 | REQUIRED VERSIONED DELTA | Exact masked text, dense rows, lexical rows/profile/vocabulary/corpus constants with roots/checksums |
| `VectorWritePortV1` | L3-M02 | L3 composition | PROPOSED v1 | Paged idempotent write, exact binding, count/root, structured failures |
| `VectorSearchPortV1` | L3-M02 | Layer 4 | PROPOSED v1 | Read-only lexical/dense top-k, visibility/profile/filter pin, citation/evidence |
| Vector membership projection | L3-M02 | L3-M04 composition | PROPOSED v1 | Activate/deactivate only under completed receipt/current-head transition |

### `VectorWritePortV1` behavioral DTO

Request SHALL carry organization/correlation/manifest/scope/version binding; group kind; artifact
identity/version/expected checksum; profile and collection roots; page identity/cursor/checksum/count;
idempotency key; and bounded chunk/profile/vector items. Dense rows include chunk ref, descriptor,
row/vector checksum, 1024 values and normalization metadata. Lexical rows include exact term IDs/weights
plus pinned vocabulary/profile/corpus references. Chunk items include masked text, checksum, citation map,
document metadata/classification and source/evidence pointers.

Result SHALL carry inserted/unchanged/rejected/conflict counts, deterministic page/artifact roots,
last committed cursor, retry-safe state and structured error codes. Exact replay returns the prior logical
effect. Same identity/version with different checksum conflicts without overwrite. No partial page/result
becomes current.

### `VectorSearchPortV1` behavioral DTO

Request SHALL carry organization, trusted authorization context, exactly one visibility selector
(M04-resolved current token or explicit authorized manifest/version), mode `LEXICAL` or `DENSE`, exact
profile root, bounded top-k and supported filters. Dense query must bind the compatible query profile;
lexical query must use M07-compatible preprocessing/profile supplied by Layer 4, not build corpus stats.

Response SHALL identify chunk/artifact/manifest/profile, score and rank, current/historical status,
classification and citation/evidence pointer. It SHALL NOT expose raw unrestricted PII, internal SQL/index
details or a hybrid/RRF-composed score.

## Domain invariants and functional requirements

- **L3-M02-BR01 — Dense integrity**: every dense row SHALL match chunk ref, descriptor, row/vector
  checksum, profile root, collection root, 1024 dimensions, finite values and declared L2 normalization.
  Any mismatch fails integrity and prevents current visibility.
- **L3-M02-BR02 — Lexical fidelity**: lexical term IDs/weights, vocabulary mapping and all corpus
  constants SHALL equal M07 output. M02 SHALL NOT tokenize, rebuild vocabulary, recompute IDF/BM25 or
  rescore from a tenant/manifest-filtered corpus.
- **L3-M02-BR03 — Membership-governed search**: only membership authorized by a L3-M04 receipt
  `COMPLETED` and current-head transition is searchable as current. Removed entries remain immutable
  history and require explicit authorized version pin.
- **L3-M02-BR04 — Chunk/citation fidelity**: indexed text SHALL be the M07 masked payload matching
  `text_checksum`; citation segments/code-point spans and source/evidence references SHALL remain bound
  to that exact chunk version. Unmasked/pre-mask payload is rejected.
- **L3-M02-BR05 — Exact immutable materialization**: every write SHALL pin tenant, manifest,
  artifact version/checksum, profile/collection roots and page root. Exact replay is idempotent; same
  identity/version with another checksum is a non-overwriting conflict.
- **L3-M02-BR06 — Bounded recovery and atomic visibility**: page/batch work is bounded and resumes
  from durable M04 checkpoint. Partially written data SHALL NOT enter current search; replay/resync
  converges with zero logical duplicate.
- **L3-M02-BR07 — Authorized filter semantics**: tenant, visibility and authorization are mandatory.
  Asset/document, document type and classification filters SHALL be applied so eligible top-k is not
  silently lost by an invalid post-filter-only plan; insufficient results are reported honestly.
- **L3-M02-BR08 — Independent retrieval modes**: lexical and dense search SHALL be independently
  callable and scored within the pinned profile. M02 SHALL NOT perform RRF, reranking or answer synthesis.
- **L3-M02-BR09 — Evidence and boundary integrity**: each hit SHALL trace manifest → artifact → chunk
  → citation/source pointer. M02 reads L2 only through versioned public contracts and exposes L4 only a
  read port; cross-schema/private-store access is forbidden.
- **L3-M02-BR10 — Approximate-search honesty**: exact scan is the oracle on the 391-chunk fixture.
  Approximate results SHALL NOT be claimed rank-equivalent without measured diff. Default CP04 gate is
  Recall@10 ≥0.99 over the locked 26-query set, no regression of locked R@1/R@5, and score comparison
  within declared codec tolerance; otherwise this corpus SHALL use exact scan until a justified gate passes.

### Cross-layer invariants applied to M02

- `L3-BR-X01/X05/X06/X07`: eligible lifecycle only; omission never materializes; current changes only
  after receipt and atomically by scope; revoked content leaves current visibility.
- `L3-BR-X02/X04`: tenant and exact identity/version/checksum are pinned; replay is idempotent and
  checksum conflict never overwrites.
- `L3-BR-X03/X08`: processed content is preserved and every result is traceable to source lineage.
- `L3-BR-X09/X11`: no cross-layer private DB access and no copy of raw source/sealed L2 data.
- `L3-BR-X10`: missing L3 capability reports not configured/degraded and never blocks L2 publication.

## Acceptance criteria

- **L3-M02-AC01 — Dense integrity and complete mapping**: **Given** a descriptor/vector with one-byte,
  dimension, finite-value, norm, profile or checksum mismatch, **when** indexing, **then** result is
  `FAILED_INTEGRITY` and never current; **given** valid locked fixture, **then** all 391 chunk-vector
  mappings reconcile by count/root/checksum.
- **L3-M02-AC02 — Locked lexical/dense parity**: **Given** the unchanged 26 queries, preprocessing,
  profiles and ground truth from M07, **when** A lexical and B dense run and consumer test performs C
  RRF `k=60`, **then** top-k/score diff is reported within the declared tolerance and baseline remains
  A R@1≈0.85, B R@1≈0.62, C R@1≈0.85, C R@5=1.00; mismatch is not PASS.
- **L3-M02-AC03 — Current removal and historical read**: **Given** file v1→v2 removes a chunk,
  **when** v2 becomes current after completed receipt, **then** current top-k cannot return the removed
  chunk while an authorized v1 pin can still retrieve/trace it.
- **L3-M02-AC04 — Chunk and citation round trip**: **Given** published M07 chunk/citation fixtures,
  **when** materialized then read through M02, **then** masked text checksum, chunk identity/order,
  citation segments/code-point positions, element/source pointer and classification match exactly.
- **L3-M02-AC05 — Manifest membership transition**: **Given** v1 `PARTIAL` then v2 adds/removes entries,
  **when** both fully materialize, **then** only M04-authorized completed head is current, membership diff
  is exact and omissions/unpublished outputs never appear.
- **L3-M02-AC06 — Crash-safe replay**: **Given** worker crash after a committed page but before receipt,
  **when** resume/resync uses the same exact manifest, **then** it continues from committed checkpoint,
  final roots/counts match uninterrupted execution, duplicate count is zero and partial search count is zero.
- **L3-M02-AC07 — Fail-closed reference conflicts**: **Given** wrong tenant/checksum, missing chunk,
  profile/descriptor mismatch, incomplete set or same identity/version with different checksum, **when**
  writing, **then** prior immutable data is unchanged and receipt cannot complete.
- **L3-M02-AC08 — Authorized filtered top-k**: **Given** current data with mixed assets, document types
  and classifications, **when** an authorized filtered query runs, **then** every hit matches tenant,
  visibility and filters, and available eligible top-k is not lost due to unsafe filter ordering.
- **L3-M02-AC09 — Exact oracle and HNSW parity**: **Given** the 391-chunk fixture, **when** exact and
  approximate dense paths run the same 26 queries, **then** report per-query rank/score diff, Recall@10,
  cold/warm latency and configuration; a failed gate selects exact rather than silently accepting drift.
- **L3-M02-AC10 — Independent A/B and consumer-owned RRF**: **Given** Layer 4 requests A and B,
  **when** both complete, **then** M02 returns separate result sets; only consumer test/Layer 4 computes C,
  and M02 contains no RRF-composed persisted or response score.
- **L3-M02-AC11 — Tenant, role, classification and leakage negatives**: **Given** cross-tenant,
  insufficient-role, forbidden historical and restricted-classification cases, **when** read/write/search
  executes, **then** access is denied without existence leakage and logs/metrics contain no PII/vector/secret.
- **L3-M02-AC12 — CP04 performance evidence**: **Given** exact locked commit/manifest/profile/hardware,
  **when** top-10 benchmark runs a declared number of cold and warm repetitions, **then** p95 is compared
  with ≤300 ms PoC target and query plan/extension/index configuration is recorded; failure is reported,
  never hidden by changing queries, ground truth or baseline.

## Logical data, identity, version and membership

Physical names are proposed; plan owns DDL and concrete index parameters.

| Logical entity | Identity/version | Required content |
| --- | --- | --- |
| `chunk` | organization + owner chunk ID/version + artifact version | asset/document ID, masked text/checksum, order, document type, classification, citation ref/map, source/evidence pointers |
| `embedding_profile` | organization + profile ID/root + version | kind, model/revision, tokenizer/preprocessing/linearization/masking roots, dimension, normalization, vocabulary root, corpus constants |
| `dense_vector` | organization + chunk ref + profile root + artifact version | 1024 finite values, descriptor/row/vector checksum, collection root, membership |
| `lexical_vector` | organization + chunk ref + profile root + artifact version | exact M07 term IDs/weights, vector checksum, vocabulary/corpus binding, membership |
| `vocabulary` | organization + profile/vocabulary root + term ID | token/owner representation, document frequency and pinned constants sufficient for verification/scoring |
| vector membership | exact manifest + artifact/chunk/profile version | scope, current/history status, activation/deactivation authority and verification root |

Artifact/profile versions are immutable. Current membership and historical retention are separate.
Deleting a membership from current never rewrites the vector or citation history.

## State, failure and recovery model

1. **Registered**: M04 routes an exact materializable entry; no M02 current effect.
2. **In progress**: one or more pages committed and checkpointed; data is non-current.
3. **Materialized/verified**: all rows/counts/roots/checksums reconcile; explicit historical pin may be
   permitted, but this state does not select current.
4. **Current eligible**: M04 receipt is `COMPLETED` and monotonic head transition activates membership.
5. **Historical/superseded**: immutable data remains traceable but excluded from current search.
6. **Revoked/removed membership**: current visibility removed; retention/audit follows M04 policy.
7. **Conflict/failed integrity**: no overwrite/current visibility; safe diagnostic supports reconciliation.

Retries are bounded and reuse exact bindings/idempotency key. Permission/integrity/profile conflicts are
non-retryable until their cause changes. Capability/network/transient failures may retry from the last
committed checkpoint. Current transition is never inferred from partial M02 writes.

## Security and privacy requirements

- Trusted composition supplies organization/auth context; caller-supplied IDs alone are not authority.
- Writer and reader roles are distinct. `layer4_reader` receives only granted view/port access, never
  writer privileges, unrestricted tables, physical indexes or cross-schema Layer 2 access.
- Only the M07 post-mask payload may be indexed. Citation/evidence may point to protected source but
  responses/logs do not include pre-mask text, secrets or raw source copies.
- Tenant, membership, cursor, manifest/profile and every reference are fail-closed and tenant-bound.
- Negative tests cover cross-tenant IDs/cursors, wrong role, forbidden history/classification, corrupt
  payload/checksum, missing refs and PII/secret/vector leakage in response/error/log/metric.

## Non-functional requirements

- **L3-M02-NFR01 — Bounded work**: write/read uses pages of 100–500 items where owner contract allows;
  memory remains bounded and checkpoint is durable after each committed page.
- **L3-M02-NFR02 — Replay correctness**: any supported resync count yields zero logical duplicates and
  identical final counts/roots for deterministic fixtures.
- **L3-M02-NFR03 — Integrity/lineage**: 100% published M02 entries verify checksum/root and 100% current
  hits resolve manifest/artifact/chunk/citation/source pointer; omissions are counted separately.
- **L3-M02-NFR04 — Query latency**: top-10 p95 target ≤300 ms on 391 chunks; cold/warm, repetitions,
  plan, versions, configuration and hardware are reported. This is a target, not an achieved claim.
- **L3-M02-NFR05 — Retrieval correctness**: exact oracle preserves locked 26-query A/B/C evaluation;
  approximate path satisfies BR10 or exact scan is used for the small corpus.
- **L3-M02-NFR06 — Security**: cross-tenant/role/classification and secret/PII leakage negative tests
  pass 100%; unsafe exposure count is zero.
- **L3-M02-NFR07 — Recoverability**: crash after any page boundary converges to uninterrupted roots/counts
  without partial current visibility.

Cross-layer `L3-NFR-01…06` remain applicable, especially file materialization target ≤10 minutes,
zero duplicate, top-10 p95, 100% checksum/lineage, bounded page memory and automated security gates.

## Dependencies and assumptions

- CP00–CP03 are entry gates. PostgreSQL/pgvector capability evidence, M07 materialization payload
  contract and M04 registry/checkpoint/receipt/current authority must exist before CP04 can pass.
- M08 publishes desired accepted entries and omissions. Business `PARTIAL` can still receive L3 receipt
  `COMPLETED` for every actually published entry.
- M07 remains owner of chunking, masking, model/profile choice, dense normalization and lexical BM25.
- L3-M04 supplies exact route, source/lineage resolution and current token; M02 does not select head.
- Layer 4 supplies compatible query preprocessing/profile, trusted auth and owns RRF/serving policy.
- The 391 chunks, approximately 3,693 vocabulary terms and 26-query results are locked acceptance
  fixtures/baselines, not hard-coded production limits or permission to alter ground truth.

## Measurable success criteria

- **SC-01**: 391/391 expected chunks and each expected A/B vector reconcile by identity, count,
  checksum, profile and citation; unexplained mismatch count is zero.
- **SC-02**: Corrupt dimension/value/profile/checksum/reference cases admitted to current equal zero.
- **SC-03**: Lexical term/weight/vocabulary/corpus-constant differences from M07 equal zero.
- **SC-04**: Replaying/resuming the same manifest yields zero logical duplicates and identical roots/counts.
- **SC-05**: After v1→v2, 100% removed membership is absent from current and 100% authorized retained
  history remains traceable.
- **SC-06**: Locked 26-query A/B results and consumer C evaluation meet AC02; baseline changes without
  approved fixture/profile/ground-truth version are rejected.
- **SC-07**: Approximate path meets Recall@10 gate or exact scan is selected; no unreported rank drift.
- **SC-08**: All tenant/role/classification/leakage negatives pass and cross-tenant hit count is zero.
- **SC-09**: CP04 evidence reports actual top-10 p95 against 300 ms plus cold/warm/configuration context;
  unmet target is recorded quantitatively.

## 26-query evaluation matrix

| Dimension | Locked input | Required comparison | Pass evidence |
| --- | --- | --- | --- |
| Fixture identity | 26 query IDs + unchanged ground truth | Hash/version before execution | Exact fixture/profile/manifest IDs recorded |
| A lexical | M07 query preprocessing + lexical profile/vocabulary | top-k IDs, ranks, scores/tolerance, R@1/R@5 | A R@1≈0.85; complete per-query diff |
| B dense | Same pinned dense query profile | exact cosine oracle vs selected path, top-k, score diff, R@1/R@5 | B R@1≈0.62; Recall@10 gate/diff |
| C hybrid consumer | A and B result sets only | Layer 4/test-consumer RRF `k=60` | C R@1≈0.85, R@5=1.00; no M02-owned C score |
| Filters/security | Tenant/current + asset/type/classification cases | eligible top-k and denied cases | No invalid/missing eligible hit due to unsafe filter order |
| Performance | Same 26 queries, declared repeats | cold/warm top-10 latency distribution | p95, run count, plan/config/hardware recorded |

Score tolerance defaults to absolute `1e-5` for float codec/rounding comparison unless CP04 evidence
derives and records a stricter or representation-specific bound. A score within tolerance does not excuse
a rank inversion when the oracle score gap exceeds that tolerance.

## Requirement-to-acceptance-to-test traceability

| Requirement | Acceptance | Minimum test/evidence | Checkpoint |
| --- | --- | --- | --- |
| BR01 | AC01, AC07 | Dense dimension/NaN/Inf/norm/profile/byte corruption; 391 mapping/root | L3-CP04 |
| BR02 | AC02 | Lexical row/vocabulary/corpus constants equality; locked A evaluation | L3-CP04 |
| BR03 | AC03, AC05 | v1 PARTIAL→v2 membership/current/history/omission | L3-CP04 |
| BR04 | AC04, AC11 | Masked text/citation code-point round trip; pre-mask rejection/leak scan | L3-CP04 |
| BR05 | AC06, AC07 | Exact replay, same version/different checksum, wrong tenant | L3-CP04 |
| BR06 | AC05, AC06 | Crash after page/before receipt; partial search=0; duplicate=0 | L3-CP04 |
| BR07 | AC08, AC11 | Filter matrix, cross-tenant/role/history/classification negatives | L3-CP04 |
| BR08 | AC10 | Independent A/B contract; Layer 4/test-consumer owns RRF | L3-CP04 |
| BR09 | AC04, AC07, AC11 | Lineage pointers, missing/cross-tenant ref, architecture boundary tests | L3-CP04 |
| BR10 | AC09, AC12 | Exact vs HNSW per-query diff, Recall@10, fallback and p95 | L3-CP04 |
| L3-BR-X01…X11 | AC03–AC11 | Lifecycle/current/replay/no-raw/no-direct-schema suite | L3-CP04 |
| L3-NFR-01…06 + M02 NFR01…07 | AC06, AC09, AC11, AC12 | Bounded benchmark, restart equality, latency, lineage/security | L3-CP04 |

## Acceptance checkpoints

1. **Contract checkpoint**: M08 exact route and M07 exact masked-text/dense/lexical/profile payload
   contracts have producer/consumer tests; opaque-handle and vocabulary gaps are resolved without private access.
2. **Domain/application checkpoint**: BR01–BR10 and AC01–AC11 pass on deterministic fixtures, including
   integrity, membership, recovery, filters and independent A/B semantics.
3. **Adapter/surface checkpoint**: owned persistence, restricted roles, write/search ports, exact oracle,
   selected approximate/fallback path and count/root reconciliation have evidence; plan owns physical DDL.
4. **L3-CP04 verification checkpoint**: CP00–CP03 entry gates are evidenced; 391 chunks and 26-query
   A/B/C matrix pass or produce quantified blocker; p95/security/lineage/replay evidence names exact commit,
   manifest/profile, extension/configuration and hardware.

Passing specification review does not imply implementation, benchmark, PostgreSQL capability or CP04 PASS.

## OPEN QUESTIONS for `$speckit-clarify`

These are verification tasks for facts not proven by current code/docs. They do not reopen module/ADR scope.

| Open fact | Source/contract inspected | Test/probe required to close |
| --- | --- | --- |
| How L3 obtains exact dense bytes/row rather than a handle | M07 `public/v1/reader.py`, `vectors.py`, `embeddings.py`; shard staging test | Add producer/consumer test that opens pinned payload, validates media type/length/row offset and reproduces row/vector checksums |
| How L3 obtains masked chunk bytes | `DocumentChunkV1.text: ProtectedPayloadRefV1`, reader facade | Contract test reads exact post-mask payload, proves `text_checksum`, rejects pre-mask/wrong-tenant handle |
| Exact public shape for BM25 rows, vocabulary and corpus constants | M07 `domain/lexical.py`, `BuildEmbeddingSets`; no public lexical reader | Versioned contract fixture proves term IDs/weights, terms/DF, k1/b, doc count/avg length and vocabulary/profile roots |
| Authoritative checksum/root semantics of embedding set/shards/rows | `EmbeddingSetDescriptorV1`, dense/lexical build code, M08 entry uses collection root as checksum | Contract test recomputes set root from ordered row checksums and distinguishes artifact checksum, collection root, matrix/row/vector checksum |
| Actual pgvector extension version and `sparsevec`/nonzero limits in target Supabase | Architecture/Layer 3 ADR only; no repo dependency/migration/probe | CP00 probe records extension version, creates representative dense/sparse values and selects sparsevec or term-weight fallback |
| HNSW parity/configuration needed on locked corpus | Layer 3 design, no M02 implementation/benchmark | CP04 exact-vs-HNSW 26-query test records per-query rank/score, Recall@10, filter behavior, cold/warm p95 and fallback decision |
| M08 head/published-since discovery for M04 reconciliation | Runtime-wired read-by-ID v2 and contract test; no discovery method | Add cursor/list contract test or document exact event/resync mechanism before CP02/CP04 integration |

## ADR alignment

- ADR-L3-001: M02 is Vector Index among exactly four modules; old five-module numbering is rejected.
- ADR-L3-002: pull published manifest + independent L3 receipt; M08 never waits for L3.
- ADR-L3-003: store processed chunk/vector output and pointers only, never raw PDF/Mongo/sealed copy.
- ADR-L3-004: shared Supabase project with owned `layer3_vector` schema/role; ownership remains isolated.
- ADR-L3-005: pgvector dense 1024/HNSW cosine plus original M07 lexical BM25; exact physical design is plan work.
- ADR-L3-007: manifest/receipt/current/source-lineage authority remains L3-M04.
- ADR-L3-008: event/resync/reconciliation requires idempotent pages and quantified recovery.
- ADR-L3-009: L5 gets status/resync only; M02 exposes no business HTTP/data browser.
