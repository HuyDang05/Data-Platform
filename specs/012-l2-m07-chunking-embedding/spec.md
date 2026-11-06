# Module Specification: L2-M07 — Chunking & Embedding

**Tên tiếng Việt**: Module chia đoạn theo cấu trúc và tạo embedding  
**Status**: DRAFT — SPECIFICATION READY, IMPLEMENTATION NOT STARTED  
**Owner**: Layer 2 / L2-M07  
**Boundary**: Stable chunks, citation maps, access-aware embedding descriptors và encrypted vector payload references từ exact normalized inputs  
**Date**: 2026-11-06

## Purpose and outcomes

L2-M07 biến text đã được phép sử dụng thành các chunk xác định, có citation/lineage/access metadata
đầy đủ, rồi tạo embedding qua provider port và stage vector payload qua artifact port. Kết quả cho phép
consumer chuẩn bị retrieval về sau mà không phải đoán nguồn, model, tokenizer, profile, ACL hoặc
phiên bản đã tạo vector.

Module hỗ trợ ba `input_mode`: `DOCUMENT_TEXT` là mặc định; `RECORD_TEXT` chỉ hoạt động khi có
versioned field-serialization assignment; `SEMANTIC_TEXT` mặc định tắt và chỉ nhận exact M06 output
đã `ACCEPTED` hoặc successor `HUMAN_REVIEWED`. Chunk content state và embedding state độc lập:
chunk hợp lệ có thể chưa được embedding, bị policy chặn hoặc gặp provider failure.

M07 không sở hữu vector index/search, không dùng vector similarity để xác nhận identity/business
claim, và không quyết định final publication. `READY`/`COMMITTED` của M07 chỉ là intermediate state;
M08 là authority duy nhất cho quality/review/final `PUBLISHED`.

### User scenarios and testing

#### US-01 — Chia tài liệu theo cấu trúc mà không làm mất nghĩa (Priority P1)

1. **Given** SOP có heading, condition và exception, **when** tổng exact prepared input không vượt
   hard max, **then** condition/exception ở cùng context và section path được giữ (`AC01`, `T07-01`).
2. **Given** dependency group vượt hard max, **when** phải tách, **then** chunks có
   `CONDITION_DEPENDENCY`, `dependency_context` và `incomplete_context=true`; không mảnh nào được
   trình bày như policy đầy đủ.
3. **Given** paragraph dài, code/JSON hoặc table row, **when** cần split, **then** chỉ split tại
   supported token-to-character/syntax boundary; indivisible atom được giữ `oversized` thay vì
   truncate (`T07-15`).

#### US-02 — Tái lập và cập nhật tăng dần đúng phiên bản (Priority P1)

1. **Given** cùng exact source, policy, tokenizer và profile, **when** chạy lại, **then** order,
   `chunk_key`, text và input hashes giống nhau; timestamp không tham gia so sánh (`AC02`, `T07-02`).
2. **Given** edit một section/access partition, **when** rechunk, **then** affected partition cùng
   overlap/dependency neighbors được tính lại; phần ngoài tập ảnh hưởng được reuse khi binding còn
   hợp lệ (`AC03`, `T07-03`).
3. **Given** source version mới nhưng content có thể reuse, **when** tạo set mới, **then**
   `chunk_key` có thể giữ còn `artifact_id`/citation binding khóa đúng source version mới; historical
   citation cũ vẫn tồn tại.

#### US-03 — Citation và table context không giả evidence (Priority P1)

1. **Given** table nhiều trang có repeated header, **when** chunk, **then** header là
   `HEADER_CONTEXT`, không duplicate primary fact; mỗi row/cell vẫn có locator riêng (`AC04`, `T07-04`).
2. **Given** output gồm separator, generated label hoặc mask token, **when** resolve citation,
   **then** chỉ source-derived spans là evidence; mask token trỏ protected source span nhưng không
   cấp quyền unmask (`T07-11`).
3. **Given** DOCX hoặc upstream chỉ có element-level map, **when** trả citation, **then** thể hiện đúng
   granularity; không dựng `page=1`, bounding box hoặc raw offset giả (`AC10`, `T07-10`).

#### US-04 — Embedding fail closed theo profile, privacy và integrity (Priority P1)

1. **Given** external route nhưng thiếu masking/access attestation hoặc current policy đã revoke,
   **when** dispatch, **then** không có outbound call (`AC05`, `T07-05`).
2. **Given** dimension/fingerprint sai, unknown/duplicate item ID, NaN/Infinity/zero norm hoặc model
   drift, **when** validate response, **then** toàn response mất integrity và không item nào được
   promote (`AC06`, `T07-06/12`).
3. **Given** profile/model artifact chưa pin hoặc chỉ có `TEST_FAKE`, **when** chạy production-like
   gate, **then** preflight fail; không tự download latest/chuyển provider trả phí (`T07-14`).

#### US-05 — Cache, batching và retry không làm sai binding (Priority P1)

1. **Given** authorized cache entry đúng checksum/dimension/profile/access, **when** rerun, **then**
   dùng cache và không gọi provider; entry hỏng bị quarantine rồi thành miss (`AC07`, `T07-07`).
2. **Given** partial response có stable item IDs và item-level transient errors, **when** retry,
   **then** chỉ missing/transient items được gọi lại, successes không duplicate; required set chưa đủ
   không `COMMITTED` (`AC08`, `T07-08`).
3. **Given** hai tenant hoặc ACL khác nhau có cùng text, **when** lookup cache, **then** không chia sẻ
   entry; ACL/masking/profile/input change invalidates key (`T07-13`).

#### US-06 — Skip và quality metrics trung thực (Priority P1)

1. **Given** boilerplate-only/empty content, **when** rule versioned loại, **then**
   `SKIPPED_LOW_VALUE` có reason/audit và không tạo zero vector; short important condition không bị
   loại chỉ vì dưới 200 token (`AC09`, `T07-09`).
2. **Given** denominator rỗng, **when** tính metric, **then** trả `NOT_APPLICABLE` kèm reason, không tự
   ghi 100%.
3. **Given** chunk/embedding set đã durable, **when** downstream đọc, **then** lineage tới M04,
   M03/raw source, policy, tokenizer/model/profile, run/step/checkpoint đều resolve được (`AC10`).

## Scope

### In scope

- Exact sealed M04 normalized document elements/record fields, preserving published order,
  structure, source locators, typed missing states and access policy.
- Optional exact accepted M06 semantic input for `SEMANTIC_TEXT`.
- Versioned chunk/render/masking/dependency/low-value/record-serialization policies.
- Structure-aware packing, safe split, overlap, table linearization, incremental affected-set reuse.
- Stable content identity, exact-version artifact binding, citation/source maps and chunk links.
- Pinned local `REAL_MODEL` embedding baseline, separate deterministic `TEST_FAKE`, controlled
  external-provider route, batching/cache/retry/integrity validation.
- Encrypted vector payload staging, descriptor/shard references, M07 metrics, durable checkpoint,
  idempotency, fencing, audit and outbox.

### Out of scope

- Vector database/index, ANN search, retrieval API, ranking, RAG/chatbot, Recall@k/MRR runtime gate.
- Identity/linkage or truth verification via embedding similarity (M05/M06 responsibilities).
- Final quality decision, review authority, required/optional downgrade or final publication (M08).
- Direct Layer 3 durable schema ownership; vector/body exposure in status/event/Layer 5 preview.
- New source connectors, PostgreSQL source, REST/MCP, OCR/images, Google native Docs, CSV.
- Random record serialization, automatic latest model download, paid-provider fallback, fake model
  as real-quality evidence, or bitwise real-model equality across hardware.

## Public contracts

| Contract | Producer | Consumers | Version / maturity | Compatibility |
| --- | --- | --- | --- | --- |
| `ProcessingStepCommandV2` / role-bound input bundle | M01 | M07 | REQUIRED DELTA v2 | V1 unchanged; capability-gated |
| `NormalizationBatchReferenceV2` / exact pages | M04 | M07 | EXISTING CANDIDATE v2 | Exact root/count/checksum; V1 retained |
| `EvidenceSliceV1` / evidence resolver | M03/M04 | M07 | EXISTING CANDIDATE v1 | Unicode code-point/locator granularity |
| Semantic batch accepted-only reader | M06 | M07 | EXISTING DRAFT v1 | Required only for `SEMANTIC_TEXT` |
| `ChunkPolicyV1`, `EmbeddingProfileV1` | M07 policy/profile authority | M07/M08 | PROPOSED v1 | Immutable version/checksum roots |
| `ChunkSpanV1`, `DocumentChunkV1`, `ChunkCitationMapV1`, `ChunkLinkV1` | M07 | M08/L5/later retrieval | PROPOSED v1 | Immutable artifacts, exact refs |
| `ChunkSetManifestV1` | M07 | M08/M01/L5 | PROPOSED v1 | Paginated ordered refs; intermediate only |
| `EmbeddingDescriptorV1`, `EmbeddingResultV1` | M07 | M08/L5/later Layer 3 | PROPOSED v1 | Vector by authorized ref only |
| `VectorPayloadV1` / shard sidecar | M07 | artifact port / future Layer 3 | PROPOSED v1 | Binary payload, checksum/row binding |
| Chunk/embedding readers and citation resolver | M07 | M08/L5/later retrieval | PROPOSED v1 | Access check on every method |
| `ReviewRequirementV1` / owner outcome receipt | M07/M08 | M08/M07 | EXISTING CANDIDATE v1 | Exact target/generation/fence |
| Artifact staging V2 / final publication V3 | publication seam / M08 | M07 / M01/L5 | EXISTING + REQUIRED DELTA | Staging is not final publish |

Specification does not promote any proposed contract to `PUBLISHED`. Baseline status is in
[baseline-analysis.md](baseline-analysis.md).

## Domain invariants

### Requirements nguồn D1

- **L2-M07-BR01**: `ChunkPolicyV1` MUST pin tokenizer/revision/digest, target/min/max, overlap,
  structure, language, masking/access and context limits; policy change creates a new set version.
- **L2-M07-BR02**: Packing MUST respect document/record/section/access and heading/list/table/code/
  condition boundaries; it MUST NOT mix tenants, customers or ACL partitions to reach min tokens.
- **L2-M07-BR03**: `chunk_key` is reusable content identity; chunk `artifact_id` is exact-version
  binding. Reuse MUST NOT imply source-version identity or promise only one changed chunk.
- **L2-M07-BR04**: Every source-derived rendered segment MUST resolve through normalized span to
  immutable source locator/checksum at the truthful available granularity.
- **L2-M07-BR05**: Overlap MUST stay within section/access partition, be ≤64 tokens, carry
  `OVERLAP` role, never displace primary content and never split an indivisible atom.
- **L2-M07-BR06**: Output ACL MUST be the intersection of source policies, deny accumulates and
  sensitivity never decreases; mixed sensitivity splits or receives the strictest level.
- **L2-M07-BR07**: External embedding MUST receive only authorized minimal masked text; blocked or
  semantically unusable masking yields review/policy skip, never silent unmasked dispatch.
- **L2-M07-BR08**: Descriptor MUST bind exact provider/model/revision or digest/tokenizer/profile,
  input hash, dimension/metric/normalization/dtype, vector checksum and provenance.
- **L2-M07-BR09**: Batch/cache/retry MUST preserve item identity and exactly-once business effect;
  cache hits require checksum/dimension/profile/access validation.
- **L2-M07-BR10**: Empty/low-value content MUST carry versioned reason/audit and MUST NOT produce a
  zero vector; short important content is retained with `under_min_reason`.
- **L2-M07-BR11**: Table headers are context, rows/cells keep locators, code/JSON preserve syntax;
  similar headers alone MUST NOT merge tables.
- **L2-M07-BR12**: New source/policy/profile versions create immutable successor sets; historical
  citations remain available according to retention.
- **L2-M07-BR13**: M07 MUST report preparation/validity metrics but MUST NOT use Recall@k/MRR or
  vector similarity as runtime business acceptance.

### Cross-cutting invariants bổ sung

- **M07-INV-01**: `DOCUMENT_TEXT` default; `RECORD_TEXT` requires versioned allowlisted order;
  `SEMANTIC_TEXT` requires exact accepted M06 dependency and is disabled otherwise.
- **M07-INV-02**: Token count uses exact prepared embedding input including prefixes, special tokens,
  context and masking; `characters/4` is forbidden.
- **M07-INV-03**: Baseline is min=200, target=500, hard max=700, overlap≤64. Oversized indivisible
  content is never truncated and over-model-limit becomes `OVERSIZE_MODEL_LIMIT`.
- **M07-INV-04**: Offsets are Unicode code points; no byte/UTF-16 confusion, fake page/box/raw span,
  or evidence assigned to generated label/separator.
- **M07-INV-05**: `content_state` and `embedding_state` are separate; every skipped/failed item has
  reason and counts; missing provider item is never replaced by zero vector.
- **M07-INV-06**: Cache key binds organization, access partition, masking root, exact input hash and
  full profile root; cross-tenant cache by text hash is forbidden.
- **M07-INV-07**: Whole response integrity fails on wrong dimension/fingerprint or unknown/duplicate
  IDs; valid item-level transient partials may stage successes and retry only missing items.
- **M07-INV-08**: Vectors are finite, norm>1e-12, exact dimension, `COSINE`, `L2`, `FLOAT32_LE`;
  checksum is over canonical float32 bytes with verified row/shard mapping.
- **M07-INV-09**: Real model output need not be bitwise equal across hardware; provenance and
  profile-defined tolerance are mandatory. Deterministic preprocessing/chunk hashes match 100%.
- **M07-INV-10**: `READY` and `COMMITTED` are intermediate; required incomplete embedding cannot
  commit and M07 cannot downgrade required groups. Only M08 publishes.
- **M07-INV-11**: Durable checkpoint/idempotency/fence/CAS/audit/outbox are authority; process memory,
  queue and cache are not.
- **M07-INV-12**: Events/status expose refs/checksums/state only—no document body, vector, secret or
  PII—and breaking public shapes require a new major version.

## State transitions

| Aggregate | From | Trigger / guard | To | Durable effect |
| --- | --- | --- | --- | --- |
| Session | NEW | Exact org/input/policy/profile/fence valid | RUNNING | effect identity/checkpoint |
| Chunk | GENERATED | citation/ACL/hash/token validation passes | VALIDATED | immutable chunk/citation refs |
| Chunk | GENERATED | versioned low-value rule | SKIPPED_LOW_VALUE | reason/audit, no vector |
| Chunk | GENERATED/VALIDATED | integrity or unresolvable evidence | FAILED | stable fatal code |
| Embedding item | NOT_REQUESTED | eligible + profile/capability/access | QUEUED | stable item/request key |
| Embedding item | QUEUED | valid cache/provider vector | EMBEDDED | descriptor/vector ref/checksum |
| Embedding item | QUEUED | policy/masking/oversize block | NOT_EMBEDDED_POLICY | reason/profile ref |
| Embedding item | QUEUED | terminal provider/integrity failure | FAILED | error/retryability/invocation ref |
| Set | DRAFT | all chunks terminal and citations valid | READY | counts/coverage/root |
| Set | READY | all required embeddings terminal-success and staged receipt valid | COMMITTED | intermediate manifest/outbox |
| Set | READY/COMMITTED | exact successor created | SUPERSEDED | immutable supersession map |

Forbidden transitions include fake/zero-vector completion, retry against latest profile, stale
review mutation, cross-tenant/access cache reuse, response-position remapping without trustworthy
cardinality, `COMMITTED→PUBLISHED` inside M07, and in-place modification of a prior set.

Crash/retry resumes from the last committed partition/batch checkpoint with the same input/profile/
item/effect keys. Cancel stops new dispatch, preserves committed evidence and closes pending work
without deleting history. Policy/model changes require replay/new generation, not retry mutation.

## Use cases and ports

- Use cases: `PlanChunkSet`, `BuildNextPartition`, `ValidateCitationMap`, `PrepareEmbeddingInput`,
  `EmbedPendingBatch`, `ReconcileEmbeddingBatch`, `SealEmbeddingSet`, `ApplyChunkReviewOutcome`,
  `ReadChunkLineage`.
- Input ports: exact M04 normalization/evidence readers; accepted-only M06 semantic reader;
  policy/profile/access resolvers; M01 command/snapshot/fence.
- Capability ports: `TokenizerPort`, structure/segmenter boundary, `EmbeddingProviderPort`,
  `EmbeddingCachePort`, authorized content reader, quota/current-access checker.
- Output ports: vector/artifact staging writer, chunk/embedding readers, citation resolver,
  review intake/outcome, checkpoint/repository, audit/outbox, clock/ID.
- Adapters MUST NOT leak provider SDK/ORM into domain/application or import another module's private
  package. Workers invoke application use cases only.

## Data ownership

M07 owns chunk sessions/sets/chunks/citation maps/links, embedding profile registrations/jobs/
descriptors/cache metadata/vector shard references, checkpoints, inbox and outbox. It may stage
encrypted chunk/vector payload through the shared artifact boundary but does not own Layer 3 vector
index/catalog/search schema.

Only M07 may mutate M07 state. M07 never writes M01 workflow, M03/M04 evidence, M06 semantic, M08
review/final-publication or Layer 3 durable owner state. Retention MUST preserve any payload/ref
reachable from active/superseded manifest, citation, review, audit or publication history; cleanup
requires dry-run/audit and cannot orphan required lineage.

## Security and failure model

- Validate organization, exact roots/checksums, access snapshot and current revocation at every
  reader/cache/provider/vector/citation boundary; scope mismatch fails closed without existence leak.
- Adapter resolves secrets/workload identity. Secret, body, unmasked restricted PII and vector never
  enter DTO event/status/log/error; Layer 5 preview is safe metadata only.
- External route is off by default and requires endpoint/identity allowlist, policy permission,
  minimum masked context and attestation before network dispatch.
- Retry only bounded transient transport/provider item errors. Integrity, ACL, stale binding,
  unsupported version, missing pinned profile and evidence failures are non-retryable until corrected.
- Whole response integrity failure is quarantined; valid partial response stages successes and keeps
  required set incomplete. Business exactly-once does not claim provider billing exactly-once.
- Stable outcomes include `L2-EMBEDDING-PROFILE-MISSING`, `CAPABILITY_UNAVAILABLE`,
  `L2-EMBEDDING-DIMENSION-MISMATCH`, `PROFILE_FINGERPRINT_MISMATCH`, `CACHE_CORRUPT`,
  `OVERSIZE_MODEL_LIMIT`, `TOKEN_BUDGET_CONFLICT`, `EVIDENCE_UNRESOLVABLE`, `RESOURCE_LIMIT`,
  `ACCESS_DENIED` and `STALE_INPUT` with retryable flag/incident ref where appropriate.

## Non-functional requirements and success criteria

All `L2-NFR-01..24` are classified in [traceability.md](traceability.md). M07 success requires:

- 100% eligible primary source intervals covered at least once or explicitly excluded by a
  versioned audited reason; citation coverage for source-derived spans = 10000 bp; orphan=0.
- Deterministic same-input preprocessing/chunk order/keys/text/input hashes match 100%; duplicate
  logical effects and duplicate vector artifacts under retry = 0.
- 100% embedded descriptors match exact profile/dimension/dtype/metric/normalization and verified
  vector/row/shard checksums; NaN/Infinity/zero-norm accepted count = 0.
- Tenant/ACL/masking cache isolation negative tests pass 100%; outbound unmasked/revoked requests = 0;
  secrets/body/vector in messages/log/errors = 0.
- Required embedding set with missing/failed item is never `COMMITTED`; M07 final-publication events = 0.
- Resume from committed checkpoint ≤5 minutes with committed RPO=0; bounded memory keeps no more
  than two reader pages and one embedding batch per work unit.
- Report min/p50/p95/max tokens, under-min/oversize, primary coverage, intentional overlap vs
  unexpected duplicate, eligibility, skip/failure, cache rate, provider latency/usage and peak RSS.
  Empty denominator is `NOT_APPLICABLE`; no ingestion or retrieval-quality number is fabricated.
- Real-model smoke evidence pins profile/artifact/runtime/device and records evaluation tolerance;
  `TEST_FAKE` evidence cannot satisfy the real-model or final integration gate.

## Acceptance checkpoints

1. **Contract checkpoint**: strict v1 proposals/examples reject unknown fields/unsupported major;
   M04→M07, optional accepted M06→M07, M07→M08/artifact-port and citation readers are explicit;
   V1 predecessor contracts remain compatible.
2. **Deterministic chunk/citation checkpoint**: `T07-01..04`, `T07-09..11`, `T07-15` verify
   structure, identity, incremental binding, tables, low-value, lineage, Unicode and oversize without
   source loss or ACL broadening.
3. **Embedding checkpoint**: `T07-05..08`, `T07-12..14` verify privacy, cache, partial retry,
   integrity, tenant isolation, pinned `REAL_MODEL` and fake rejection; no final publish claim.
4. **M08 integration checkpoint**: required/optional policy, review/rework, staging receipts,
   crash/recovery and final publication are verified end-to-end by M08. Only this future gate may
   contribute to CP-L2-04/05 status.

These are future implementation gates. This SPECIFY turn executes no acceptance test and promotes
no checkpoint.

## Dependencies, assumptions and deferred work

### Required dependency deltas

- **M04 owner**: exact V2 reader plus durable evidence/source-map lookup preserving hierarchy,
  ordered elements, locator and truthful granularity for M07.
- **M01 owner**: V2 role-bound command/snapshot/generation/fence/status, profile-aware DAG and
  document-text M04→M07 versus semantic M06→M07 dependency.
- **M06 owner**: accepted-only semantic batch/page/disposition reader; non-accepted candidates never
  reach `SEMANTIC_TEXT` as facts.
- **M08 owner**: review intake/outcome and final consumer contracts defining required/optional group,
  rework invalidation, final manifest/receipt and publication completion.
- **Publication seam**: encrypted artifact/vector staging remains replaceable; real Layer 3 consumer
  and long-term vector storage stay outside M07.

### Assumptions and configuration prerequisites

- MVP inputs are MongoDB documents and Google Drive PDF text-layer/DOCX/TXT already normalized by
  public M02/M03→M04 boundaries.
- Operator supplies immutable local model/tokenizer artifacts/digests, dimension, limits, runtime/
  device settings, access/masking policies and any approved external endpoint/identity. Missing
  values fail preflight and do not block planning.
- `RECORD_TEXT` assignments and `SEMANTIC_TEXT` enablement are explicit versioned configuration,
  never inferred from data. Default remains `DOCUMENT_TEXT`.

### Explicitly deferred

- OCR/image/native Google Docs and connector expansion.
- Vector index/search/retrieval/RAG and Layer 4 Recall@k/MRR evaluation.
- Production provider matrix, GPU/model-serving platform, full load/chaos/SLO and real Layer 3
  vector service. These need named later owners/evidence and cannot be claimed by the MVP fake path.

## Clarifications

No unresolved clarification remains. Runtime model/secret/profile values are fail-closed operator
configuration, not unresolved business semantics. The specification is ready for PLAN subject to
the recorded dependency deltas; no implementation or production-readiness claim is made.
