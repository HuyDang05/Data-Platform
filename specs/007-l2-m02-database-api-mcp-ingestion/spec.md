# Module Specification: L2-M02 — Database, API & MCP Ingestion

**Tên tiếng Việt**: Module thu nhận dữ liệu NoSQL  
**Status**: DRAFT  
**Owner**: Layer 2 / L2-M02  
**Boundary**: Published MongoDB asset reading, raw-envelope creation and ingestion resume state  
**Date**: 2026-10-26

> Architecture correction (2026-10-29): canonical name **Database, API & MCP
> Ingestion** / **Module thu nhận dữ liệu Cơ sở dữ liệu, API và MCP**. MongoDB is
> the only executable provider in this wave, not the module boundary.

## Canonical boundary and capability status

L2-M02 owns structured and semi-structured record ingestion from databases,
REST/OpenAPI operations and read-only MCP resources/tools. L2-M01 dispatches the
provider-neutral operation 'INGEST_RECORDS'; L2-M02 selects from this explicit matrix:

| Data kind | Route | Current status |
| --- | --- | --- |
| 'MONGODB_DOCUMENTS' | MongoDB public structured reader | 'IMPLEMENTED' |
| 'POSTGRESQL_ROWS' | PostgreSQL keyset reader | 'PLANNED_NOT_IMPLEMENTED' |
| 'REST_API_ITEMS' | allowlisted REST/OpenAPI reader | 'PLANNED_NOT_IMPLEMENTED' |
| 'MCP_READ_RESULTS' | read-only MCP reader | 'PLANNED_NOT_IMPLEMENTED' |
| 'FILE_BYTES' | explicit M03 route | N/A |

There is no default/else route. Unknown and planned routes fail before credential
resolution, provider I/O, session creation or checkpoint mutation with non-retryable
'L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED'.

- **L2-M02-BR25**: Routing MUST use the explicit matrix; an unknown structured
  family MUST NOT fall through to M03.
- **L2-M02-BR26**: 'RawEnvelopeV1' MUST identify its payload family. The executable
  variant is 'BSON_DOCUMENT'; 'SQL_ROW', 'REST_ITEM', and 'MCP_RESULT' remain
  reserved until their readers and consumer conformance tests exist.
- **L2-M02-BR27**: Capability status and failure reason MUST be safe, versioned
  public metadata suitable for an L5 projection.
- **L2-M02-AC16**: MongoDB via 'INGEST_RECORDS' retains stable lossless BSON output.
- **L2-M02-AC17**: Planned routes fail with the stable not-implemented reason before I/O.
- **L2-M02-AC18**: Active imports use only 'database_api_mcp_ingestion'; no parallel
  'database_api_mcp_ingestion' implementation exists.
- **L2-M02-NFR11**: Capability lookup and routing are deterministic and invoke no LLM.

### Route design requirements

- **L2-M02-BR28 — Relational database route**: A future SQL reader uses deterministic
  keyset pagination over a stable primary/unique key, records snapshot/read-consistency
  mode, never uses an unbounded offset strategy, and emits `SQL_ROW`. PostgreSQL is the
  representative provider design and is `PLANNED_NOT_IMPLEMENTED` in this wave.
- **L2-M02-BR29 — Document database route**: MongoDB uses its published collection,
  stable `_id` cursor/keyset, pinned read policy, typed BSON, canonical checksums and
  schema-drift observations. MongoDB Atlas is the only implemented provider route.
- **L2-M02-BR30 — REST/OpenAPI route**: A future reader permits only allowlisted
  operations; validates method/path/parameters and response schema; applies declared
  cursor/token/link/page pagination, `Retry-After`, rate budgets and bounded responses;
  and emits `REST_ITEM`. It is `PLANNED_NOT_IMPLEMENTED` in this wave.
- **L2-M02-BR31 — MCP route**: A future reader permits only discovered read resources
  or tools declaring `side_effect=false` with a known output schema. Action,
  confirmation-required and unknown-side-effect tools fail closed. It emits
  `MCP_RESULT` and is `PLANNED_NOT_IMPLEMENTED` in this wave.
- **L2-M02-BR32 — Shared ingestion controls**: Every implemented route must enforce
  adapter key/version/checksum, scope allowlist, workload-identity SecretLease,
  evidence-before-transformation, occurred/observed time separation, bounded
  backpressure, item quarantine, retry/revoke handling and durable checkpoint/resume.

## Purpose and outcomes

L2-M02 nhận versioned step command từ L2-M01, đọc đúng collection MongoDB đã được review và
publish thông qua public asset-read boundary của Layer 1, rồi tạo các `RawEnvelopeV1` có thể truy
ngược và resume an toàn. Trong MVP, MongoDB Atlas là provider adapter chạy thật duy nhất.

Module bảo toàn ý nghĩa và giá trị của document tại thời điểm quan sát; nó chỉ đóng gói identity,
checksum, cursor và provenance phục vụ bước xử lý sau. L2-M02 không làm sạch, chuẩn hóa, hợp nhất
entity, suy luận semantic hoặc quyết định quality.

## User scenarios and testing

### US-01 — Đọc đúng published MongoDB asset (Priority P1)

Một workflow worker nhận command M02 cho một asset `MONGODB_DOCUMENTS`. Worker xác minh toàn bộ
binding và chỉ mở đúng database/collection đã publish bằng capability chuyên biệt.

**Acceptance scenarios**

1. **Given** command, reference và asset hợp lệ, **when** M02 mở read, **then** request gửi qua
   public Layer 1 reader chứa đúng organization/source/config/manifest/reference/adapter/asset và
   chỉ collection đã publish được đọc.
2. **Given** organization, source, config, manifest, reference, adapter pin hoặc asset sai,
   **when** read được yêu cầu, **then** request fail closed trước khi document được trả về.
3. **Given** reference thiếu `READ_PUBLISHED_ASSET`, hết hạn hoặc revoked, **when** mở hoặc resume
   read, **then** zero document được phát và status trả reason code an toàn.

### US-02 — Tạo raw envelopes không làm đổi document (Priority P1)

Data engineer cần mỗi MongoDB document được đóng gói với identity và provenance đầy đủ nhưng chưa
bị biến đổi bởi các bước normalization phía sau.

**Acceptance scenarios**

1. **Given** document chứa `_id`, nested object, array và BSON values được hỗ trợ, **when** envelope
   được tạo, **then** lossless round-trip tái tạo đúng kiểu và giá trị của document nguồn.
2. **Given** cùng document, binding và observation được xử lý lại, **when** canonical checksum được
   tính, **then** record identity và checksum không đổi.
3. **Given** raw envelope được ghi nhận hoặc chuyển giao, **when** audit/log/error được kiểm tra,
   **then** raw document không xuất hiện trong log hoặc error surface.

### US-03 — Pagination và resume không tạo effect trùng (Priority P1)

Worker có thể crash hoặc mất acknowledgement giữa các batch. Run được resume từ checkpoint đã
commit mà không nhân đôi downstream effect.

**Acceptance scenarios**

1. **Given** batch đã được commit cùng checkpoint, **when** command hoặc batch bị giao lại,
   **then** prior batch receipt được trả và zero raw-envelope effect mới được tạo.
2. **Given** crash trước khi checkpoint commit, **when** retry bắt đầu từ cursor trước đó, **then**
   record có thể được đọc lại nhưng dedupe identity ngăn downstream effect trùng.
3. **Given** crash sau khi output commit nhưng trước acknowledgement, **when** retry xảy ra,
   **then** output receipt và checkpoint tương ứng được tái sử dụng nguyên vẹn.
4. **Given** stale cursor, cursor thuộc asset/manifest/policy khác hoặc reference bị revoke giữa hai
   batch, **when** resume, **then** M02 fail closed và không tự bỏ qua dữ liệu.

### US-04 — Ghi nhận schema drift mà không sửa nghĩa (Priority P2)

Data steward cần biết shape nguồn thay đổi nhưng M02 không được tự biến đổi dữ liệu để che drift.

**Acceptance scenarios**

1. **Given** field mới, field biến mất, type thay đổi hoặc documents có shape khác nhau trong cùng
   batch, **when** ingest, **then** documents vẫn được bảo toàn và drift observation được gắn với
   batch/asset/manifest.
2. **Given** drift không vi phạm safety hoặc payload limits, **when** batch hoàn tất, **then** batch
   có thể thành công với drift evidence; không field nào được rename, default hoặc coerced.
3. **Given** BSON value không thuộc allowlist hoặc payload vượt giới hạn, **when** đọc batch,
   **then** partial output không được commit và failure được phân loại ổn định.

## Scope

### In scope

- Consume versioned `ProcessingStepCommandV1` dành cho `L2-M02/INGEST_RECORDS`.
- Validate organization/source/config/manifest/reference/asset/adapter binding và fencing context.
- Dùng Layer 1 public `PublishedAssetReaderV1.read_structured_batch` với
  `AssetReadRequestV1`; không truy cập Layer 1 internals hoặc tables.
- MongoDB Atlas database/collection đã publish; deterministic order, bounded pagination, cursor,
  observation time và provider provenance.
- Tạo versioned `RawEnvelopeV1`, batch receipt/reference, ingestion checkpoint và drift evidence.
- Idempotent command/batch/record handling, resume, reference revalidation và partial-batch safety.
- Versioned status trả M01 bằng reference/checkpoint/evidence; không đưa raw document vào M01 event
  hoặc status.

### Out of scope

- PostgreSQL, REST/OpenAPI, MCP, DynamoDB, Cassandra hoặc connector/provider NoSQL khác trong MVP
  acceptance criteria.
- Google Drive, file bytes, PDF/DOCX/TXT extraction; L2-M03 sở hữu đường dữ liệu này.
- Cleaning, normalization, type coercion, field rename/default, PII remediation hoặc schema repair.
- Entity resolution, record linkage, semantic/relation extraction, LLM, chunking hoặc embedding.
- Quality/review/publication decision; L2-M08 sở hữu quyết định này.
- Query trực tiếp Layer 1 tables, import Layer 1 domain/repository/ORM/runtime hoặc tự resolve secret.
- Ghi trực tiếp catalog/search/vector hoặc storage lâu dài của Layer 3.
- API/UI quản trị, connector provisioning, deployment topology và full load/chaos hardening.

## Public contracts

| Contract | Producer | Consumers | Version | Compatibility |
| --- | --- | --- | --- | --- |
| `ProcessingStepCommandV1` (`INGEST_RECORDS`) | L2-M01 | L2-M02 | DRAFT v1 | Unsupported major fails closed; additive minor only when registered |
| `AssetReadRequestV1` | L2-M02 infrastructure adapter | L1 public asset reader | v1 baseline | Exact binding required; no private Layer 1 DTO |
| `StructuredBatchV1` | L1 public asset reader | L2-M02 | v1 baseline | Records/cursor/checkpoint/provenance validated before acceptance |
| `RawEnvelopeV1` | L2-M02 | L2-M04 through M02 public output boundary | DRAFT v1 | Immutable once committed; breaking raw-value semantics require new major |
| `RawEnvelopeBatchReferenceV1` | L2-M02 | L2-M01 status and L2-M04 | DRAFT v1 | Reference/checksum only; no raw document in orchestration message |
| `ProcessingStepStatusV1` | L2-M02 | L2-M01 | DRAFT v1 | Checkpoint/output/evidence references only; safe reason codes |

### RawEnvelopeV1 required fields

Mỗi envelope MUST chứa contract schema/version; organization/run/step identity; source/config/
manifest/reference/asset/adapter binding; stable record identity; raw document ở typed lossless
representation; canonical record checksum; source batch identity; source cursor/checkpoint;
`source_observed_at`; `ingested_at`; và provenance đủ để truy ngược provider asset/version.

`RawEnvelopeV1` MUST NOT chứa raw credential, connection string hoặc resolved secret. M01 command,
status, broker log và audit surface chỉ được mang `RawEnvelopeBatchReferenceV1`, checksum,
checkpoint và safe metadata; không được mang raw documents.

## Domain invariants

- **L2-M02-BR01**: Input command MUST là registered `ProcessingStepCommandV1` có target
  `L2-M02`, operation `INGEST_RECORDS`, supported major, current fencing token và immutable
  workflow context. Command loại khác MUST fail closed.
- **L2-M02-BR02**: Command source handoff, read reference và published asset MUST khớp tuyệt đối
  organization, source, config version, manifest identity/version, reference, adapter pin và asset.
- **L2-M02-BR03**: Reference MUST có capability `READ_PUBLISHED_ASSET` và ACTIVE tại mỗi lần mở
  read hoặc resume. `READ_METADATA` MUST NOT được coi là quyền đọc business document.
- **L2-M02-BR04**: Asset MUST là eligible `MONGODB_DOCUMENTS` và exact provider database/
  collection MUST nằm trong published scope. M02 MUST NOT mở database/collection khác từ free-form
  command, cursor, filter hoặc runtime default.
- **L2-M02-BR05**: Adapter key, version và checksum MUST khớp published adapter pin. Credential
  MUST được resolve bên trong Layer 1/infrastructure boundary qua opaque reference hoặc workload
  identity; raw secret MUST NOT đi qua M02 domain, command, envelope, response hoặc log.
- **L2-M02-BR06**: M02 MUST gọi Layer 1 chỉ qua versioned public asset-read contract/port. Import
  Layer 1 domain, repository, ORM, management runtime hoặc query Layer 1 table là forbidden.
- **L2-M02-BR07**: Read MUST dùng total deterministic ordering. MVP ordering key là `_id` theo
  provider ordering semantics; cursor MUST chứa đủ opaque state để không phụ thuộc process memory.
- **L2-M02-BR08**: Batch MUST bị giới hạn đồng thời bởi maximum record count và maximum serialized
  bytes trong versioned ingestion policy. Reader MUST không âm thầm vượt bound hoặc cắt một record.
- **L2-M02-BR09**: Projection và filter chỉ được lấy từ versioned allowlist gắn với published asset
  và policy snapshot. Chúng MUST không mở rộng scope, thay đổi record meaning hoặc loại `_id` và
  các field cần cho identity/checksum.
- **L2-M02-BR10**: Cursor/checkpoint MUST bind với organization, manifest/version, reference,
  asset, adapter pin, ordering rule và ingestion-policy version. Binding mismatch hoặc stale cursor
  MUST fail closed; cursor không được tự sửa hoặc bỏ qua.
- **L2-M02-BR11**: Mỗi accepted batch MUST có stable batch identity, source observation time,
  ingestion time, canonical checksum và complete provenance. Ingestion time không thay thế source
  observation time.
- **L2-M02-BR12**: `_id` MUST được giữ nguyên bằng typed representation và tham gia stable record
  identity. Thiếu hoặc không thể canonicalize `_id` MUST không được thay bằng sequence cục bộ.
- **L2-M02-BR13**: Supported BSON values MUST round-trip losslessly về type và value. M02 MUST
  không stringify, round, flatten, normalize timezone hoặc coerce number/date/object identifier.
- **L2-M02-BR14**: BSON value ngoài registered MVP allowlist MUST tạo `UNSUPPORTED_BSON` outcome;
  module MUST không đoán conversion và không commit partial batch.
- **L2-M02-BR15**: Raw document trong `RawEnvelopeV1` MUST tương đương lossless với source
  document. Metadata do M02 thêm MUST nằm ngoài raw-document field và không được ghi đè source key.
- **L2-M02-BR16**: Canonical checksum MUST được tính từ contract major, exact source binding,
  typed canonical raw document và source observation identity; object field order không làm đổi
  checksum nhưng BSON type/value khác MUST làm đổi checksum.
- **L2-M02-BR17**: Record identity MUST ổn định cho cùng organization/manifest/asset/provider `_id`
  và provider version/observation policy. Hai records khác nhau MUST không dùng chung identity.
- **L2-M02-BR18**: Command, batch và record dedupe MUST được ghi durable. Duplicate delivery trả
  prior receipt/reference; nó MUST không tạo duplicate output hoặc downstream effect.
- **L2-M02-BR19**: Checkpoint chỉ được advance atomically sau khi toàn batch output và receipt đã
  commit. Crash trước commit cho phép reread với cùng identities; crash sau commit MUST reuse prior
  output/checkpoint khi acknowledgement bị mất.
- **L2-M02-BR20**: Manifest/published scope thay đổi trong khi run đang xử lý MUST không mutate
  command snapshot. M02 tiếp tục exact published binding đã nhận nếu reference còn hợp lệ; ambiguity,
  provider-version conflict hoặc unavailable snapshot semantics MUST quarantine thay vì trộn scope.
- **L2-M02-BR21**: Reference MUST được revalidated tại mỗi batch boundary. Revocation/expiry giữa
  batches MUST chặn read tiếp theo, giữ last committed checkpoint và trả reference-revoked status.
- **L2-M02-BR22**: Field added, removed, type-changed và mixed-shape documents MUST tạo versioned
  drift observations gắn batch/asset/manifest. Drift observation MUST không sửa raw document hoặc
  tự tuyên bố schema mới là canonical.
- **L2-M02-BR23**: Network timeout/source unavailable MAY retry trong M01 budget với cùng cursor và
  effect key. Permission denied, invalid cursor, payload limit, unsupported BSON và unsafe partial
  batch MUST follow stable non-retryable/quarantine policy.
- **L2-M02-BR24**: M02 MUST xuất immutable raw-envelope batch reference qua public M02 boundary và
  status reference tới M01. M02 MUST NOT ghi trực tiếp Layer 3 storage hoặc coi local artifact sink
  là production Layer 3.

## MongoDB read and resume model

### Batch lifecycle

1. Validate command version, workflow/fencing context and complete source binding.
2. Construct an exact `AssetReadRequestV1` from the command's canonical handoff.
3. Revalidate reference status/capability and open the published MongoDB collection.
4. Read one bounded, deterministically ordered `StructuredBatchV1`.
5. Validate batch provenance, cursor/checkpoint, count/byte limits and BSON allowlist.
6. Create immutable raw envelopes and drift observations; calculate identities/checksums.
7. Atomically commit output receipt plus the checkpoint that follows that exact output.
8. Return a reference-only `ProcessingStepStatusV1`; continue only while reference and budget
   remain valid.

### Checkpoint rules

- A checkpoint is immutable and belongs to exactly one organization/run/step/manifest/asset/
  policy/ordering binding.
- `next_cursor` is never trusted without checkpoint binding and batch receipt history.
- No checkpoint may point beyond the last durably committed raw-envelope batch.
- Resume from terminal checkpoint returns the prior terminal outcome without opening the source.
- A changed manifest creates a different workflow command/run; it is not adopted by an active
  M02 step.

## Schema drift model

Drift detection compares observed field presence and BSON type signatures at the batch/asset
boundary. Required observation classes are `FIELD_ADDED`, `FIELD_REMOVED`, `TYPE_CHANGED` and
`MIXED_SHAPE`. Evidence records field path, prior/current type signature where applicable,
affected record count, batch identity and observation time without copying raw field values.

Drift alone is informational unless versioned policy declares a safety limit. M02 does not rename,
default, coerce, discard or merge fields; L2-M04 owns normalization decisions.

## Use cases and ports

### Use cases

- Consume and validate an M02 step command.
- Open a published MongoDB structured read through the Layer 1 public reader.
- Read and validate one bounded deterministic batch.
- Create raw envelopes, batch reference, drift evidence and a safe step status.
- Resume from a committed checkpoint and return prior outcomes on duplicate delivery.
- Stop safely on reference revocation, stale cursor, provider failure or unsupported data.

### Required ports

- Public Layer 1 published-asset structured reader port.
- M02-owned command inbox and semantic dedupe port.
- M02-owned raw-envelope output and immutable batch-receipt port.
- Ingestion checkpoint/read-observation persistence port.
- Drift evidence port containing field/type metadata only.
- Clock, policy, checksum and bounded retry coordination ports.
- Reference-only step status publisher port to M01.

M02 domain MUST have no MongoDB SDK, transport framework, Layer 1 internal or Layer 3 storage
dependency. The MongoDB Atlas client belongs only to an infrastructure adapter behind the reader
boundary.

## Data ownership

- **IngestionCommandReceipt**: command identity/digest, organization/run/step binding, accepted
  fence and immutable first outcome.
- **IngestionCheckpoint**: manifest/asset/policy/order binding, prior/next cursor identity, batch
  identity, output receipt and commit time.
- **ReadObservation**: source observation time, provider version, exact published scope and safe
  read metrics.
- **RawEnvelopeV1**: source binding, stable record identity, typed raw document, checksum, cursor
  and provenance.
- **RawEnvelopeBatchReceipt/Reference**: immutable batch identity, record count, checksum,
  checkpoint and retrievable M02-owned reference.
- **SchemaDriftObservation**: drift class, field/type signatures, counts and evidence binding;
  never copied raw values.

Only L2-M02 may write this state in its own `layer2_processing` M02 migration namespace. M01 and
M04 consume public contracts/references and MUST NOT query M02 tables. Retention MUST preserve
dedupe, checkpoint and checksum evidence long enough for the configured replay/audit window.

## Security and failure model

| Failure | Classification | Required outcome |
| --- | --- | --- |
| Network timeout / transient Atlas unavailability | Retryable | Same cursor/effect key, bounded backoff within M01 budget |
| Permission denied | Non-retryable / security | Stop, safe reason code, no credential/provider detail |
| Cursor invalid or binding mismatch | Quarantined | Keep last committed checkpoint; no cursor reset |
| Source unavailable beyond deadline | Non-retryable | Stable failed status; no unbounded retry |
| Record or batch exceeds policy limit | Non-retryable | Commit no partial batch; safe size-limit evidence |
| Unsupported BSON | Quarantined | Preserve prior checkpoint; no coercion or partial output |
| Partial provider batch/stream interruption | Retryable | Discard uncommitted partial output and retry same cursor |
| Reference expired/revoked | Reference inactive | Stop before next read and return reference-revoked status |

- **L2-M02-NFR01**: Every command, read, checkpoint, output and status MUST be organization-bound;
  foreign-tenant identity reuse fails closed without disclosure.
- **L2-M02-NFR02**: Raw documents MUST never appear in application logs, audit events, metrics,
  exception messages or M01 command/status payloads.
- **L2-M02-NFR03**: Raw credentials, Atlas URIs and resolved secrets MUST remain inside approved
  infrastructure credential resolution and MUST not enter domain values or persisted envelopes.
- **L2-M02-NFR04**: Command, record, batch and checkpoint operations MUST be idempotent across
  redelivery, crash and lost acknowledgement.
- **L2-M02-NFR05**: Checkpoint/output commit MUST be atomic or recoverably ordered so no checkpoint
  can advance without its exact durable output receipt.
- **L2-M02-NFR06**: Batch count and serialized size MUST obey versioned hard bounds; memory use MUST
  remain bounded independently of collection size.
- **L2-M02-NFR07**: Under the agreed local/Atlas acceptance workload, at least 99% of valid batches
  up to the configured bound MUST reach durable output or a safe classified outcome within 30
  seconds, excluding provider outage beyond the configured timeout.
- **L2-M02-NFR08**: All state-changing evidence MUST retain contract/policy version, actor/module,
  timestamp, correlation/causation, run/step/fence and source binding.
- **L2-M02-NFR09**: Domain and application invariants MUST be testable without MongoDB Atlas;
  provider acceptance additionally requires a live Atlas environment and published collection.
- **L2-M02-NFR10**: Contract drift checks MUST cover M01 command/status, Layer 1 reader/batch and
  M02 raw-envelope/reference schemas; DRAFT/local evidence MUST not be called production readiness.

## Acceptance criteria

- **L2-M02-AC01**: A valid M01 MongoDB command reads exactly the database/collection named by its
  published asset; attempts to substitute another collection produce zero records and outputs.
- **L2-M02-AC02**: Wrong organization/source/config/manifest/reference/asset/adapter bindings and
  missing `READ_PUBLISHED_ASSET` each fail closed before provider data is returned.
- **L2-M02-AC03**: Expired or revoked reference at open/resume/between-batch boundaries produces
  zero subsequent reads and preserves the last committed checkpoint.
- **L2-M02-AC04**: Golden documents containing `_id`, nested objects, arrays and every supported
  BSON type round-trip through `RawEnvelopeV1` with identical type/value semantics.
- **L2-M02-AC05**: Reordering object fields does not change canonical checksum; changing any BSON
  type/value or source binding does change checksum.
- **L2-M02-AC06**: Every envelope resolves to exactly one organization/run/step/source/config/
  manifest/reference/asset/provider-version/batch/cursor provenance chain.
- **L2-M02-AC07**: Delivering the same command or batch 100 times creates one batch output receipt,
  one checkpoint advance and zero duplicate downstream effects.
- **L2-M02-AC08**: Crash injection before output commit, after output commit, after checkpoint commit
  and before acknowledgement recovers with no lost committed batch and no duplicate effect.
- **L2-M02-AC09**: Stale, foreign-asset, foreign-manifest and foreign-policy cursors fail closed;
  M02 never silently restarts from collection beginning.
- **L2-M02-AC10**: A new manifest published during an active run does not alter that run's asset,
  adapter, ordering, filter, projection or checkpoint binding.
- **L2-M02-AC11**: Field-added, field-removed, type-changed and mixed-shape fixtures produce the
  correct drift observations while raw documents remain unchanged.
- **L2-M02-AC12**: Network timeout, permission denied, invalid cursor, source unavailable, payload
  limit, unsupported BSON and partial batch each follow the specified retry/failure path.
- **L2-M02-AC13**: Contract, persistence, broker, audit and log canaries prove zero raw document,
  credential or Atlas URI leakage outside approved M02 raw-output storage.
- **L2-M02-AC14**: Architecture tests prove M02 domain imports no MongoDB SDK/framework and M02
  imports Layer 1 only from public versioned contracts/ports.
- **L2-M02-AC15**: Architecture and integration evidence prove M02 does not write Layer 3 storage;
  M01 receives only versioned checkpoint/output/evidence references.

## Success criteria

- 100% invalid binding, scope, capability and inactive-reference cases return zero raw envelopes.
- 100% supported golden documents pass lossless type/value round-trip and provenance verification.
- A 100-redelivery/crash matrix produces exactly one durable batch effect and one monotonic
  checkpoint advance per semantic batch.
- Every committed raw envelope is traceable to its manifest, published asset, provider version,
  source batch and cursor/checkpoint without querying Layer 1 private state.
- Schema drift fixtures report all four required drift classes with zero automatic data mutation.
- All contract, domain, organization-isolation, payload/secret-exclusion, architecture and CP-L2-01
  tests pass without skip/xfail being counted as evidence.

## Dependencies and assumptions

- CP-L2-00 supplies the canonical Layer 1 manifest/reference/asset and public asset-read v1
  contracts. This spec does not promote Layer 1 live acceptance.
- L2-M01 supplies a versioned `INGEST_RECORDS` command, immutable workflow context, fencing token,
  deadline/budget and consumes reference-only status. M02 never reads M01 tables.
- The Layer 1 reader revalidates current reference state and published scope on every read call;
  if the v1 boundary cannot prove mid-run revocation, the owner contract must be amended rather
  than M02 querying Layer 1 internals.
- MongoDB Atlas is the only live provider in MVP. Local deterministic fixtures may support domain
  testing but do not substitute for live Atlas acceptance.
- MVP uses deterministic `_id` ordering and a registered BSON allowlist. Exact supported BSON
  matrix and count/byte defaults are fixed during planning without weakening lossless round-trip,
  bounded-memory or fail-closed rules.
- Raw-envelope output is owned and retrieved through an M02 public boundary. Layer 3 development
  sink and production Layer 3 storage are not M02 persistence substitutes.

## Acceptance checkpoints

1. **Contract checkpoint**: M01 command/status, Layer 1 request/batch and M02 raw-envelope/reference
   schemas share fixtures and pass drift/prohibited-payload checks.
2. **Domain/application checkpoint**: Binding, BSON preservation, identity/checksum, drift,
   checkpoint and idempotency invariants pass with deterministic fixtures and no provider SDK.
3. **Adapter checkpoint**: A published MongoDB Atlas collection proves exact-scope, bounded ordered
   pagination, reference revalidation, resume and classified provider failures.
4. **CP-L2-01 integration checkpoint**: M01 dispatches M02; M02 returns only checkpoint/output/
   evidence references; duplicate/crash/revoke scenarios create zero duplicate downstream effects.

No checkpoint may be marked PASS from this DRAFT specification. Evidence must record exact commit,
environment, Atlas fixture/scope, commands, results and remaining external acceptance.

## Clarifications

No blocking clarification remains. Planning MUST freeze the exact BSON allowlist, canonical typed
encoding and batch count/byte defaults while preserving all invariants above. Adding another
provider or changing raw-value semantics requires an explicit spec amendment and compatibility
decision.
