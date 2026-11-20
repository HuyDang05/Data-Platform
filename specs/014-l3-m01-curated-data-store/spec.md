# Module Specification: L3-M01 — Curated Data Store

**Tên tiếng Việt**: Kho dữ liệu tinh chọn có phiên bản cho Layer 4
**Status**: DRAFT — SPECIFICATION READY, IMPLEMENTATION NOT STARTED
**Owner**: Layer 3 / L3-M01
**Boundary**: Materialize các output có cấu trúc đã được L2-M08 phát hành; cung cấp read/write port cho composition Layer 3 và Layer 4
**Date**: 2026-11-20
**Checkpoint**: L3-CP03
**Source baseline**: repository `main` tại `4ffec4c404de9233f8d88182b7d67c831ba16174`, kèm các thay đổi chưa commit đã được kiểm tra trong working tree

## Purpose and outcomes

L3-M01 sở hữu kho truy vấn có cấu trúc cho Customer 360, đơn hàng, ticket/khiếu nại,
tài liệu, mention và semantic fact đã được chấp nhận. Module materialize đúng giá trị mà
Layer 2 đã xử lý và L2-M08 đã phát hành; nó không làm sạch lại, không resolve entity lại,
không suy luận fact mới và không phê duyệt kết quả.

Kết quả quan sát được sau khi module hoàn thành:

- Layer 3 composition có thể ghi theo page/batch, retry an toàn và đối chiếu count/root trước
  khi L3-M04 cấp receipt `COMPLETED`.
- Layer 4 có thể đọc record, entity, member, relation, fact và document element theo tenant,
  authorization context, current head hoặc manifest được pin.
- Bảy field state của M04 round-trip không mất nghĩa; identity, version, manifest membership,
  evidence và source reference có thể kiểm chứng.
- Current view chỉ hiển thị membership của manifest head có materialization receipt `COMPLETED`;
  lịch sử vẫn còn phục vụ audit.

## Repository baseline and truth classification

### Đã có trong Layer 2

- M04 có `NormalizationBatchReaderV2`/`NormalizationBatchPageV2`, page size 1–500, exact
  `batch_id`, `batch_version`, `root_checksum`; output giữ bảy `FieldState` và các reference evidence.
- M04 có `NormalizedRecordV1`, `NormalizedArtifactV1`, document-element identity, reading order,
  hierarchy và citation locator. `NormalizedChunkingElementV2` có thêm structural role,
  section path, text checksum, classification và `source_asset_id` tùy chọn.
- M05 có `EntityResolutionBatchReaderV2`, canonical snapshot, stable `entity_id`, membership,
  member, relation và exact M04 references.
- M06 có `SemanticBatchReaderV1`, view `ACCEPTED_ONLY`, exact artifact reference/body,
  disposition, acceptance basis, confidence, evidence và review receipt.
- M08 domain có manifest groups `NORMALIZED_RECORDS`, `NORMALIZED_TEXT`, `ENTITY_RESOLUTION`,
  `SEMANTIC_ARTIFACTS`, omissions, lifecycle và content checksum.

### L3-M01 sẽ xây

- Curated writer/read model, immutable artifact versions, stable business identity, manifest
  membership, historical/current projections và read-only Layer 4 port.
- Kiểm tra tenant, exact binding, checksum, idempotency, evidence/source-reference presence và
  count/root cho mỗi page/batch.
- Dữ liệu typed + field-state extension cho record; document elements; canonical entities,
  members, relations; accepted semantic facts; classification và audit correlation.

### Thay đổi phụ trợ tối thiểu cần ở public reader Layer 2

- Cho phép consumer Layer 3 phù hợp trong reader M04, M05 và M06 mà không nới lỏng
  tenant/checksum validation hoặc làm thay đổi consumer mặc định hiện có.
- Promote/nối `PublishedManifestReaderV2` và application query vào runtime composition của M08;
  bổ sung cách liệt kê head/published manifests theo cursor nếu L3-M04 cần reconciliation.
- Chốt shape/checksum và source-reference projection của từng reader bằng producer/consumer
  contract tests. L3-M01 không được bù khoảng trống bằng private import hoặc direct SQL.

`quality_review/public/v2/manifests.py`, application query và contract test liên quan hiện là
candidate trong working tree, chưa phải bằng chứng runtime/as-built. Các legacy `Layer3ArtifactPortV1/V2`
và `Layer3PublicationV3` thuộc thiết kế staging/raw cũ; spec này không tái sử dụng chúng làm
contract của Curated Data Store.

## Actors

- **L3 materialization composition**: nhận route từ L3-M04, đọc exact public reader Layer 2,
  ghi page/batch và trả verification result.
- **L3-M04 Metadata, Evidence & Lineage Store**: sở hữu manifest registry, omissions, checkpoints,
  receipts và current head; là authority quyết định manifest nào current.
- **Layer 4 reader**: đọc curated data đã được authorize theo current scope hoặc manifest pin;
  không ghi và không đọc PII thô qua unrestricted projection.
- **Operator/auditor**: khởi động resync thông qua L3-M04 và kiểm tra count/root/evidence;
  không sửa curated business content.

## User scenarios and independent acceptance

### US-01 — Materialize accepted structured outputs without semantic loss (P1)

1. **Given** manifest M08 phát hành exact entry M04/M05/M06, **when** composition đọc đúng
   tenant, identity, version và checksum, **then** L3-M01 ghi đúng record/element/entity/member/
   relation/fact và trả count/root có thể đối chiếu (`L3-M01-AC01`, `AC04`, `AC07`).
2. **Given** M04 có đủ bảy field state, **when** round-trip qua curated write/read port,
   **then** state, value, empty subtype, classification và evidence binding giữ nguyên (`AC01`).
3. **Given** entry bị omit, pending review hoặc semantic artifact không `ACCEPTED`, **when** materialize,
   **then** không có curated business row/current membership cho entry đó (`AC03`, `AC08`).

### US-02 — Preserve stable identity, versions and membership (P1)

1. **Given** hai manifest tham chiếu cùng customer/entity, **when** cả hai được materialize,
   **then** chỉ có một stable identity, các version/membership riêng và không nhân bản entity (`AC02`).
2. **Given** manifest v2 trở thành current sau receipt `COMPLETED`, **when** entry của v1 không còn
   trong v2, **then** entry biến mất khỏi current view nhưng lịch sử vẫn truy vấn được (`AC05`).
3. **Given** entity vẫn thuộc current manifest khác, **when** một membership bị loại,
   **then** identity không bị tombstone toàn cục (`AC05`).

### US-03 — Serve Customer 360 and document evidence safely (P1)

1. **Given** customer có nhiều order và ticket, **when** Layer 4 query entity, members và relations,
   **then** kết quả dùng đúng stable IDs, current scope và evidence pointers (`AC09`).
2. **Given** PDF nhắc customer/order/ticket, **when** query document elements/mentions,
   **then** reading order, heading path, page/locator và link tới entity Mongo còn nguyên mà không
   nhân bản entity (`AC10`).
3. **Given** caller không có scope PII phù hợp, **when** query, **then** raw email/phone không lộ
   qua projection được grant; response vẫn có classification để Layer 4 thực thi policy (`AC11`).

### US-04 — Recover safely from retry, crash and integrity failure (P1)

1. **Given** worker chết sau khi ghi một page nhưng trước receipt, **when** resume từ durable
   checkpoint của L3-M04, **then** page được replay không tạo logical duplicate và data chưa
   hoàn tất không xuất hiện ở current view (`AC06`).
2. **Given** cùng identity/version với checksum khác, sai tenant, thiếu evidence hoặc reference
   không tồn tại, **when** write, **then** fail closed, không overwrite và không cho phép receipt
   `COMPLETED` (`AC07`, `AC08`, `AC12`).

## Scope

### In scope

- Materialize `NORMALIZED_RECORDS`, `NORMALIZED_TEXT`, `ENTITY_RESOLUTION` và accepted
  `SEMANTIC_ARTIFACTS` đã nằm trong manifest M08.
- Curated record theo collection/business key; document element theo thứ tự/citation; stable typed
  entity, member, relation; accepted semantic fact; immutable versions và manifest membership.
- Batch/page write, exact-binding validation, idempotency, conflict detection, result counts/roots,
  historical/current read semantics và cursor pagination.
- Read-only contract cho Layer 4 với tenant, authorization context, scope/current head hoặc
  manifest/version pin, classification và evidence/source pointers.
- Contract cần thiết với L3-M04 cho checkpoint/receipt/current-head coordination; L3-M01 không
  nhận ownership của các aggregate này.

### Out of scope

- Raw Data & Object Store cũ; lưu PDF, Mongo raw record, sealed L2 copy, JSONL/Parquet snapshot,
  bucket/object store hoặc staging/commit API cũ.
- Tự làm sạch, normalize, entity resolution, semantic inference, review/approval hoặc quality decision.
- Vector search (L3-M02), graph persistence/path query (L3-M03), manifest registry/receipt/current-head/
  lineage authority (L3-M04).
- Retrieval composition, response synthesis, request-time masking/serving policy (Layer 4),
  management UI/status/resync ownership (Layer 5).
- HTTP business API trực tiếp, final physical table/column names, SQL/DDL/index syntax và deployment choice.

## Inputs, outputs and ownership

| Flow | Owner/source of truth | L3-M01 behavior | Output/consumer |
| --- | --- | --- | --- |
| Manifest entry + omission | L2-M08, registered by L3-M04 | Accept route only after exact lifecycle/tenant/version/checksum binding; never infer `latest` | Materialization result to L3-M04 |
| `NORMALIZED_RECORDS` | L2-M04 | Preserve typed value, seven field states, collection/business/source identity and evidence | `curated_record` projection for L4 |
| `NORMALIZED_TEXT` | L2-M04 | Preserve document/element identity, order, hierarchy, text and citation locator | `document_element` projection for L4 |
| `ENTITY_RESOLUTION` | L2-M05 | Preserve canonical stable identity, snapshot versions, members and relations | Entity/member/relation projections for L4 and L3-M03 consumers |
| `SEMANTIC_ARTIFACTS` | L2-M06 | Materialize only exact `ACCEPTED` artifact published by M08; retain review basis/evidence | `semantic_fact` projection for L4 and L3-M03 consumers |
| Receipt/checkpoint/current head | L3-M04 | Return counts/roots and expose membership projection; never select head itself | L3-M04 authority and current-view composition |
| Curated query | L3-M01 | Resolve authorized historical/current projection with cursor and provenance | Layer 4 read-only consumer |

## Public contracts

Names below are proposed until plan/contract tests lock the machine-verifiable shape.

| Contract | Producer | Consumers | Version / maturity | Required behavior and compatibility |
| --- | --- | --- | --- | --- |
| `PublishedManifestReaderV2` | L2-M08 | L3-M04 only | CANDIDATE v2, not runtime-wired | Exact org/id/version/content checksum; lifecycle and omissions; additive v2 only |
| M04 exact normalized reader | L2-M04 | L3 composition for M01 | EXISTING v2 + REQUIRED CONSUMER DELTA | Page/batch with exact root; preserve current consumers and validation |
| M05 exact entity reader | L2-M05 | L3 composition for M01/M03 | EXISTING v2 + REQUIRED CONSUMER DELTA | Exact snapshot/member/relation roots; no private model import |
| M06 exact semantic reader | L2-M06 | L3 composition for M01/M03 | EXISTING v1 + REQUIRED CONSUMER DELTA | `ACCEPTED_ONLY`, exact ref/body/checksum and acceptance basis |
| `CuratedWritePortV1` | L3-M01 | L3 materialization composition | PROPOSED v1 | Paged idempotent write; exact binding; counts/root; conflict/error code; no HTTP semantics |
| `CuratedReadPortV1` | L3-M01 | Layer 4; approved internal L3 consumers | PROPOSED v1 | Read-only entity/record/fact/document/member/relation queries; tenant/auth/scope pin; cursor |
| Curated membership projection | L3-M01 | L3-M04 current-head composition | PROPOSED v1 | Activate/deactivate membership only under L3-M04-authorized completed receipt transition |

### `CuratedWritePortV1` behavioral DTO

The request SHALL carry at minimum:

- `organization_id`, `correlation_id`, `manifest_id`, manifest version/scope binding;
- `group_kind`, `artifact_id`, `artifact_version`, expected artifact checksum;
- stable page identity, cursor/page number, page checksum, expected item count and idempotency key;
- typed items with their owner references, evidence/source-reference IDs and classification.

The result SHALL carry at minimum:

- accepted/inserted/unchanged/conflict/rejected counts, deterministic page root and accumulated
  artifact root;
- last committed page/cursor and retry-safe status;
- structured integrity/tenant/reference errors without raw PII or payload leakage.

Repeated exact requests return the prior logical effect. Same semantic identity/version with a different
checksum returns an integrity conflict and leaves the prior value unchanged.

### `CuratedReadPortV1` behavioral DTO

Every request SHALL carry `organization_id`, trusted authorization context and exactly one visibility
selector: L3-M04-resolved current scope/head token or an explicit authorized manifest/version pin.
Collection queries SHALL use bounded limit/cursor and filters appropriate to business key, entity,
source asset, fact key or document identity. No method resolves an unspecified `latest` Layer 2 artifact.

Every response item SHALL expose:

- stable identity plus materialized artifact identity/version/checksum and manifest membership;
- evidence and source-reference pointers sufficient for L4/L3-M04 lineage resolution;
- classification/sensitivity needed for Layer 4 authorization and masking;
- current/historical status without leaking raw PII through an unrestricted projection.

## Domain invariants and functional requirements

### Module requirements

- **L3-M01-BR01 — Field-state fidelity**: L3-M01 SHALL preserve `VALID`, `MISSING`,
  `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED`, normalized value where allowed,
  empty subtype, classification and evidence. It SHALL NOT coerce all non-values to null or impute values.
- **L3-M01-BR02 — Stable typed identity**: customer, order, ticket_complaint, document and
  document_mention SHALL retain the stable M05 identity across runs. Entity versions and manifest
  memberships SHALL be separate from the stable identity; member/relation IDs remain owner-issued.
- **L3-M01-BR03 — Accepted facts only**: semantic facts SHALL originate only from exact M06
  artifacts whose disposition is `ACCEPTED` and whose entry was published by M08. Human `APPROVE`
  appears only through the published successor version; `REJECTED`, `REVIEW_REQUIRED`, omissions and
  unpublished candidates SHALL NOT become curated facts.
- **L3-M01-BR04 — Exact immutable materialization**: every write SHALL pin organization, manifest,
  artifact identity/version/checksum and page root. Same identity/version/checksum is idempotent;
  same identity/version with another checksum is a conflict and SHALL NOT overwrite.
- **L3-M01-BR05 — Membership-governed current view**: L3-M01 SHALL keep immutable history and
  membership required by L3-M04. Only a head selected by L3-M04 with receipt `COMPLETED` may be visible
  as current. Removing one membership SHALL NOT tombstone an identity still referenced by another
  current manifest.
- **L3-M01-BR06 — Bounded resumable writes**: materialization SHALL use bounded page/batch writes,
  durable page identity and deterministic count/root so crash/retry/resync creates zero logical duplicates.
  A partially materialized artifact SHALL NOT enter the current view.
- **L3-M01-BR07 — Authorized read boundary**: every read SHALL enforce tenant plus trusted
  authorization context and current-scope/head or manifest pin. PII-bearing values may be stored with
  classification, but unrestricted Layer 4 readers SHALL receive only safe projections; request-time
  masking remains Layer 4 ownership.
- **L3-M01-BR08 — Evidence/reference integrity**: every materialized row SHALL retain artifact and
  manifest binding, source asset where applicable, evidence/source-reference pointers and audit
  correlation. Missing, cross-tenant, unresolved or checksum-mismatched required references SHALL fail
  closed and block a successful page/artifact result.

### Cross-layer invariants applied to M01

- `L3-BR-X01/X06`: process only eligible published/superseded-for-audit content; revoked data leaves
  current visibility; omissions and rejected/pending values never materialize.
- `L3-BR-X02/X04`: pin tenant/scope/artifact/version/checksum; idempotency key is bound to the exact
  manifest group and artifact; checksum conflict never overwrites.
- `L3-BR-X03/X11`: preserve L2 content semantics and do not copy source PDF/raw Mongo/sealed source.
- `L3-BR-X05/X07`: receipt completion precedes current transition; membership changes atomically at
  scope level; business completeness `PARTIAL` can still have L3 receipt `COMPLETED`.
- `L3-BR-X08/X09`: every served result retains lineage pointers; dependencies use public contracts,
  never another module's schema or private repository.
- `L3-BR-X10`: L3 missing/not configured never prevents L2 publication.

## Acceptance criteria

- **L3-M01-AC01 — Seven-state round trip**: **Given** M04 samples covering all seven states,
  nested values and `EMPTY` subtypes, **when** write then read through public ports, **then** each
  state/value/classification/evidence binding equals the published input; no missing state becomes null.
- **L3-M01-AC02 — Stable entity and multiple memberships**: **Given** two manifests referencing the
  same M05 `entity_id`, **when** both materialize, **then** one stable business identity has the expected
  versions and two memberships, with no per-manifest entity clone.
- **L3-M01-AC03 — Review successor and rejection**: **Given** v1 `PARTIAL`, one approved successor and
  one rejected semantic candidate, **when** M08 publishes v2, **then** only the accepted successor fact
  appears with review basis/evidence; rejected/pending/omitted facts do not exist in curated output.
- **L3-M01-AC04 — Customer 360 relationships**: **Given** Quang Huy customer, orders and tickets,
  **when** entity/member/relation materialization completes, **then** business IDs, stable entity IDs,
  relation IDs, subject/predicate/object, confidence and evidence match the M05 artifact exactly.
- **L3-M01-AC05 — Current transition and historical retention**: **Given** completed current v1 and
  v2 that removes an entry, **when** L3-M04 authorizes v2 after its receipt completes, **then** the entry
  disappears from current reads, remains in authorized historical reads, and a still-shared entity is not
  globally tombstoned.
- **L3-M01-AC06 — Crash-safe replay**: **Given** a worker crash after a committed page and before
  receipt, **when** the same manifest resumes/resyncs, **then** counts and roots converge, logical duplicate
  count is zero, and no partial artifact becomes current.
- **L3-M01-AC07 — Checksum/tenant conflict**: **Given** wrong tenant, wrong artifact/page checksum or
  same identity/version with different checksum, **when** writing, **then** the request fails closed,
  existing data is unchanged and the result cannot support receipt `COMPLETED`.
- **L3-M01-AC08 — Broken provenance**: **Given** missing evidence/source reference or a reference to
  another tenant/nonexistent target, **when** materializing, **then** the page/artifact is rejected or
  quarantined with a safe error and is absent from current view.
- **L3-M01-AC09 — Authorized paged reads**: **Given** a trusted L4 request with tenant, allowed scope,
  filter and cursor, **when** reading entities/records/facts/relations, **then** only authorized current or
  explicitly pinned historical membership is returned in stable cursor order with provenance pointers.
- **L3-M01-AC10 — Document citation fidelity**: **Given** 120 PDFs with cross-source mentions,
  **when** document elements and mentions are read, **then** document/element IDs, reading order,
  hierarchy/heading path, page/span locator, text checksum and links to Mongo entities remain traceable;
  the referenced entity is not duplicated.
- **L3-M01-AC11 — Negative permission and PII projection**: **Given** cross-tenant, insufficient-role
  and no-PII-scope requests, **when** reading, **then** all are denied or safely projected as policy
  requires, and raw email/phone never appears in logs/errors/unrestricted rows.
- **L3-M01-AC12 — Receipt evidence**: **Given** a complete materialization attempt, **when** L3-M04
  compares results, **then** per-group item counts, deterministic roots, omissions and failure counts
  reconcile exactly before receipt may become `COMPLETED`.

## Data, identity, version and membership

Names are logical/proposed; the plan owns physical schema and migration decisions.

| Logical entity | Identity and version | Required business/provenance content |
| --- | --- | --- |
| `curated_record` | collection + business key/source record ref; immutable artifact version; manifest membership | event time, queryable typed core values where justified, full field map `{state,value,classification,...}`, evidence |
| `document_element` | document ID + stable element ID + artifact version | reading order, text/text checksum, role/kind, hierarchy/heading path, page/line/span/citation locator, source asset |
| canonical entity | `(organization_id, entity_id)` stable; snapshot/entity version separate | type `customer/order/ticket_complaint/document/document_mention`, typed business identifiers, attributes/classification |
| `entity_member` | owner-issued member/membership identity and version | entity ID, exact normalized record/element reference, confidence/decision/evidence |
| `entity_relation` | owner-issued `relation_id` and version | subject, predicate/type, object, confidence, evidence, membership |
| `semantic_fact` | fact artifact/logical ID + version and semantic key | value/value state, subject IDs, RULE/MODEL processor basis, confidence, `ACCEPTED`, review basis, evidence |
| curated membership | exact manifest + artifact row/version | scope, activation/history status, valid-from/tombstone-equivalent; current authority remains L3-M04 |

Every materialized object SHALL be attributable to `organization_id`, `artifact_id`, artifact version,
artifact checksum, `manifest_id`, source asset where applicable, evidence/source reference and temporal
membership. Artifact versions are immutable. Entity identity is not recreated per manifest.

## State and visibility model

1. **Unmaterialized**: manifest entry registered/routed by L3-M04, no successful M01 artifact result.
2. **In progress**: one or more exact pages committed; never visible as current.
3. **Materialized/verified**: all pages reconcile by count/root; historical read is possible only under
   authorized explicit pin; this state alone does not choose current head.
4. **Current eligible**: L3-M04 receipt is `COMPLETED` and its CAS-selected head activates membership.
5. **Historical/superseded**: immutable rows retained, inactive from current view.
6. **Revoked/tombstoned membership**: removed from current visibility; audit/history handling follows
   authorized retention and revocation policy without deleting still-shared business identity.
7. **Conflict/failed integrity**: no overwrite, no current visibility, safe diagnostics for reconciliation.

## Exceptions and recovery

| Condition | Required outcome | Recovery authority |
| --- | --- | --- |
| Duplicate exact page/manifest | Return prior logical result; zero duplicate effect | Composition retries; L3-M04 reconciles |
| Identity/version checksum conflict | Fail closed; preserve prior immutable value; record safe conflict | Operator resolves upstream contract/data; no blind retry |
| Tenant/scope mismatch | Deny without existence/PII leakage; no write/read effect | Caller corrects binding/auth context |
| Missing evidence/source reference | Reject/quarantine affected page/artifact; block success root | L2 owner/L3-M04 repairs contract/reference and resyncs |
| Worker crash after page commit | Resume from durable committed cursor/page; partial data remains non-current | L3-M04 checkpoint/lease plus idempotent writer |
| Manifest v2 completes before/after v1 | Only L3-M04 monotonic head CAS decides current; late v1 cannot replace v2 | L3-M04 |
| Revoked current manifest | Remove its current visibility and reconcile alternate valid membership if any | L3-M04 lifecycle/reconciliation |
| L3 capability unavailable | Report not configured/degraded; do not make L2 publication fail | Platform/operator; later resync |

Retries SHALL be bounded and use the same exact bindings/idempotency key. Integrity and permission
failures are non-retryable until their cause changes. Logs/events/errors SHALL contain identifiers,
codes, counts and correlation IDs, not raw document bodies, PII, credentials or secrets.

## Security and privacy requirements

- Trusted composition supplies organization and service authorization; caller-controlled headers alone
  are not authority. Tenant isolation applies to every identity, reference, membership and cursor.
- Writer and reader roles are distinct. Only the M01 writer may mutate owned state; Layer 4 receives
  read-only safe projections and no direct grant to unrestricted PII-bearing values.
- Email/phone normalized by M04 may be retained only with classification and exact provenance.
  L3-M01 exposes classification; Layer 4 owns request-time masking and serving policy.
- Negative tests SHALL cover cross-tenant identifiers/cursors/references, insufficient role, forbidden
  historical scope, raw PII column/projection access and secret/raw-payload leakage.
- Every mutation and sensitive read decision SHALL be attributable by correlation/audit reference.
  Audit authority resides in durable module records/L3-M04 lineage, not application logs alone.

## Non-functional requirements

- **L3-M01-NFR01 — Bounded work**: reads/writes are paged (target range 100–500 items) and bulk;
  no per-row N+1 reader/write behavior on the Quang Huy fixtures.
- **L3-M01-NFR02 — Replay correctness**: resync of the same manifest produces zero logical duplicates
  and the same counts/roots in 100% of deterministic runs.
- **L3-M01-NFR03 — Integrity and lineage**: 100% of materialized entries match the pinned artifact/
  page checksum and 100% of current objects have a resolvable manifest/evidence/source-reference path;
  omissions are counted separately.
- **L3-M01-NFR04 — PoC throughput**: M01 participates in the Layer 3 target of materializing the
  Quang Huy Mongo manifest (21,170 references) within 15 minutes and the file manifest
  (1,390 references) within 10 minutes after readers are ready. Actual queue/network/store time,
  median and p95 SHALL be measured and reported; targets are not claims of achieved performance.
- **L3-M01-NFR05 — Queryability**: planned query paths SHALL support tenant + collection/business key,
  entity/version, source asset, manifest and current membership without unbounded scans. Physical index
  design and measured plans are plan/implementation evidence, not fixed by this spec.
- **L3-M01-NFR06 — Security**: automated tenant, restricted-role, PII and secret-redaction negative
  tests pass 100%; unsafe payload exposure count is zero.
- **L3-M01-NFR07 — Recoverability**: after a page-level crash, restart resumes from the last committed
  checkpoint and produces the same final roots/counts as uninterrupted execution.

## Dependencies and assumptions

- L3-CP00–CP02 are entry gates; L3-M04 manifest registry, exact route, durable checkpoint, receipt and
  current-head/CAS semantics exist before CP03 can pass.
- L2-M04/M05/M06 retain ownership and publish exact immutable outputs through versioned public readers.
  The required Layer 3 consumer authorization is additive and fail-closed.
- M08 publishes only accepted desired entries and explicit omissions. A `PARTIAL` business manifest can
  be fully materialized and receive L3 receipt `COMPLETED` for every actually published entry.
- L3-M04 supplies authoritative source-reference/lineage resolution. M01 stores required pointers and
  does not copy the source or sealed L2 payload.
- Layer 4 supplies trusted authorization context and owns request-time masking. L3-M01 does not expose
  a direct business HTTP API.
- Quang Huy data volumes are acceptance fixtures, not hard-coded limits or production capacity claims.

## Measurable success criteria

- **SC-01**: All seven M04 field states round-trip with 100% state/value/evidence fidelity across the
  agreed fixture set; unintended state-to-null conversion count is zero.
- **SC-02**: For two manifests sharing an entity, stable-identity duplication count is zero and both
  memberships/expected versions are independently auditable.
- **SC-03**: Rejected, review-pending and omitted semantic facts visible in curated current/history
  serving projections equal zero; every visible fact has `ACCEPTED` disposition and evidence.
- **SC-04**: Replaying/resuming the same manifest any supported number of times yields zero logical
  duplicates and identical final counts/roots.
- **SC-05**: After current v1→v2 transition, 100% removed entries disappear from current reads while
  remaining authorized historical entries stay traceable; shared entities are not globally tombstoned.
- **SC-06**: 100% of current records/entities/facts/elements resolve to exact manifest/artifact and
  evidence/source pointers, with broken-reference current count equal to zero.
- **SC-07**: All negative authorization cases pass and no raw PII/secret/document body appears in
  unrestricted responses, errors, events or logs.
- **SC-08**: CP03 evidence reports actual throughput, query plans and resource profile against the
  stated Quang Huy fixtures; unmet PoC targets are reported quantitatively rather than marked passed.

## Requirement-to-acceptance-to-test traceability

| Requirement | Acceptance criteria | Minimum test scenario/evidence | Checkpoint |
| --- | --- | --- | --- |
| L3-M01-BR01 | AC01 | Seven-state M04 contract fixture, nested/empty/classified values, round-trip equality | L3-CP03 |
| L3-M01-BR02 | AC02, AC04, AC10 | Customer with many orders/tickets; PDF mention to Mongo entity; two manifests/one identity | L3-CP03 |
| L3-M01-BR03 | AC03 | File v1 PARTIAL → review → v2; APPROVE successor included, REJECT/pending omitted | L3-CP03 |
| L3-M01-BR04 | AC06, AC07 | Exact replay, wrong checksum, same version/different checksum, wrong tenant | L3-CP03 |
| L3-M01-BR05 | AC02, AC05, AC12 | Two memberships; v1→v2 omission/tombstone; completed receipt before current | L3-CP03 |
| L3-M01-BR06 | AC06, AC12 | Crash after page write/before receipt; resume; counts/root and duplicate=0 | L3-CP03 |
| L3-M01-BR07 | AC09, AC11 | Current/pinned cursor reads; cross-tenant/role/PII negative matrix | L3-CP03 |
| L3-M01-BR08 | AC08, AC10, AC12 | Missing/cross-tenant evidence; nonexistent source ref; document locator trace | L3-CP03 |
| L3-BR-X01…X11 as applicable | AC03, AC05–AC12 | Published/omitted/revoked/current/replay/no-direct-schema architecture suite | L3-CP03 |
| L3-M01-NFR01…07 | AC06, AC09–AC12 | Bulk/page benchmark, no-N+1 plan, restart equality, permissions and lineage coverage | L3-CP03 |

## Acceptance checkpoints

1. **Contract checkpoint**: producer/consumer tests lock M08 route plus M04/M05/M06 exact reader
   shapes, consumer authorization, checksum and error semantics; no legacy raw-store contract is reused.
2. **Domain/application checkpoint**: BR01–BR08 and AC01–AC12 pass with deterministic Quang Huy
   fixtures, including stable identity, seven states, accepted-only facts and membership transitions.
3. **Adapter/surface checkpoint**: owned persistence/read projections, write/read ports, restricted roles,
   bounded batch/cursor behavior and count/root reconciliation have measured evidence; exact physical
   design remains governed by plan/migrations.
4. **L3-CP03 verification checkpoint**: CP00–CP02 entry gates are evidenced; duplicate count is zero;
   v1/v2 tombstone/current behavior, REJECT exclusion, negative permissions, lineage pointers,
   query-plan/no-N+1 evidence and actual performance measurements are recorded against an exact commit.

Passing this specification review does not imply that L3-CP03 or any implementation checkpoint has passed.

## Clarification backlog for `$speckit-clarify`

These are contract-verification tasks, not permission to invent missing behavior. None changes the ADR
decisions or module boundary stated above.

| Topic to verify | Source/contract already inspected | Open fact and impact if unresolved |
| --- | --- | --- |
| M08 manifest runtime and discovery | `quality_review/public/v2/manifests.py`; `application/queries/read_layer3_manifest.py`; contract test; M08 composition/runtime search | Candidate read-by-ID exists only in working-tree changes; runtime wiring, list-head/list-since and final checksum semantics must be proven before CP01/CP02 |
| M04 normalized record/text reader | `cleaning_normalization/public/v2/reader.py`, `outputs.py`; v1 output/value contracts | Additive L3 consumer ID and exact mapping from manifest artifact ID/checksum to batch ID/version/root; confirm document heading/page locator/source asset availability |
| M05 entity reader | `entity_resolution/public/v2/reader.py`, `entities.py`, `members.py` | Additive L3 consumer ID; confirm artifact-to-batch binding, entity-type coverage for document/document_mention and relation evidence/reference shape |
| M06 semantic reader | `semantic_enrichment/public/v1/batches.py`, `reader.py`, `artifacts.py` | Additive L3 consumer ID; confirm exact manifest entry→batch/artifact mapping, payload checksum/value access, processor RULE/MODEL and review-basis projection |
| Source-reference delivery | M04 evidence references, M05 exact refs, M06 evidence, M08 `source_reference_ids` candidate | Decide which public owner resolves each source reference and which immutable fields M01 stores versus L3-M04 owns; unresolved design blocks AC08/AC10/SC-06 |
| Layer 4 authorization token/head selection | Layer 3 design read-port requirements; no Layer 3 package exists | Lock trusted authorization context and L3-M04-resolved current/head token without granting M01 authority to select a head |
| PII-safe projection | M04 field evidence/classification-related contracts; Layer 3 design | Confirm classification source for record fields/entities and consumer role matrix; unresolved design blocks AC11 and restricted-role acceptance |

## ADR alignment

- ADR-L3-001: L3-M01 is one of exactly four Layer 3 modules; no Raw/Object Store fifth module.
- ADR-L3-002: pull published manifest and issue independent L3 receipt; M08 does not wait for L3.
- ADR-L3-003: store processed outputs/pointers only; do not copy PDF/raw Mongo/sealed L2 data.
- ADR-L3-004: physical store/schema/role decision is deferred to plan while ownership remains isolated.
- ADR-L3-005/006: vector and graph decisions belong to M02/M03, not M01.
- ADR-L3-007: catalog/receipt/current authority belongs to L3-M04.
- ADR-L3-008: event/resync/reconciliation rely on idempotent page/materialization behavior.
- ADR-L3-009: L5 receives status/resync only; L3-M01 exposes no management data browser.
