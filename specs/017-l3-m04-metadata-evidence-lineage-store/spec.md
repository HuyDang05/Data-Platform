# Module Specification: L3-M04 — Metadata, Evidence & Lineage Store

**Tên tiếng Việt**: Kho siêu dữ liệu, bằng chứng và truy vết của Layer 3
**Status**: DRAFT — SPECIFICATION READY, IMPLEMENTATION NOT STARTED
**Owner**: Layer 3 / L3-M04
**Boundary**: Manifest/entry/omission registry, checkpoint, receipt, current head, catalog pointer,
source reference, evidence, lineage, reconciliation và resync
**Date**: 2026-11-20
**Checkpoints**: L3-CP02 (foundation) và L3-CP06 (lineage/E2E)
**Source baseline**: `main` tại commit `46515535f97e282c22305f8c515850cb2c900a04`
(2026-11-20), clean tracked tree; `.claude/settings.local.json` không được theo dõi và ngoài phạm vi.

## Purpose and outcomes

L3-M04 là authority của Layer 3 cho việc manifest L2-M08 nào đã được nhận, entry nào đã được
materialize/kiểm chứng, receipt nào đủ điều kiện hoàn tất và manifest nào là current theo
`organization_id + scope_key`. Module giữ catalog pointer, source reference, evidence và lineage để
Layer 4 truy vết và Layer 5 xem status/kích hoạt resync mà không đọc bảng nội bộ hay business payload.

Kết quả cần quan sát được:

- Event, reconciliation và manual resync dùng cùng intake/idempotency path; exact replay tạo một
  logical job, checksum conflict không overwrite.
- Worker tiếp tục sau crash từ durable checkpoint; lease/fencing ngăn worker cũ ghi đè worker mới;
  replay tạo zero logical duplicate ở registry và các store áp dụng.
- Receipt chỉ `COMPLETED` khi mọi required published entry đã được M01/M02/M03 áp dụng và verify,
  kèm evidence/lineage bắt buộc. M08 `completeness=PARTIAL` hợp lệ vẫn có thể hoàn tất.
- Current head chỉ tiến bằng monotonic CAS; version hoàn tất muộn không đẩy head lùi; current
  membership đổi đúng scope trong khi history vẫn audit được.
- Current objects truy vết được tới manifest/artifact/source theo mức bằng chứng producer thực sự
  công bố; mắt xích thiếu được báo minh bạch, không suy đoán.
- Layer 2 vẫn publish khi Layer 3 chưa cấu hình hoặc một store tạm thời không khả dụng.

## Repository baseline and truth classification

### Đã có trong code tại baseline

- M08 domain `ArtifactManifest` có identity, tenant, root run, generation, scope, groups, omissions,
  quality/lineage/completeness, lifecycle và canonical `content_checksum`.
- `quality_review/public/v2/manifests.py` đã có `PublishedManifestV2`, request/reader V2 và
  `materializable_entries()`. `ReadLayer3Manifest` project trực tiếp domain manifest sang V2, kiểm tra
  tenant/id/version/checksum và lifecycle.
- `compose_m08()` đưa reader vào `M08Composition.manifest_reader`; contract test chứng minh đọc từ UoW.
  Vì vậy kết luận cũ “V2 chưa tồn tại/chưa nối composition” không còn đúng tại commit hiện tại.
- M08 có durable manifest/head/outbox primitives và phát reference event
  `layer2.m08.manifest.published.v1`; public event envelope lại khai báo
  `layer2.artifact-manifest.{published,superseded,revoked}.v1`. Chưa có relay L3; hai naming family
  cần compatibility decision, không được coi mặc nhiên là một contract.
- Domain group names hiện thực là `NORMALIZED_TEXT`, `NORMALIZED_RECORDS`, `ENTITY_RESOLUTION`,
  `SEMANTIC_ARTIFACTS`, `CHUNK_SETS`, `EMBEDDING_SETS`.
- M01, M02, M03 đã có DRAFT public contracts và runtime skeleton nhưng vẫn chờ M04; composition báo
  `WAITING_FOR_L3_M04` khi thiếu reference/checkpoint/receipt/head authority.
- `layer3/materialization.py` đã route exact work cho M01/M02/M03. Đây là composition, không phải
  module thứ năm.
- Public reader deltas đã có cho M01/M02/M03: M04 normalized→M01; M05→M01/M03;
  M06 accepted-only→M01/M03; M07 materialization V2→M02.

### Đã được quyết định nhưng chưa triển khai

- L3-M04 package, logical namespace `layer3_catalog`, durable registry/checkpoint/receipt/current
  head, lineage read, status/resync, reconciliation scanner và outbox/inbox.
- Public list heads/published manifests theo cursor và relay event vào cùng intake path.
- Real authority mà M01–M03 hiện chỉ mô tả bằng protocols/fakes.
- Current eligibility xuyên catalog/graph/index, full source/evidence/lineage chain, rebuild và L5 projection.

### Khoảng cách contract bắt buộc giải quyết

`ArtifactManifestV1` không phải wire format của M04: DTO v1 dùng `logical_manifest_id`,
`manifest_version`, `manifest_scope_key`, `artifact_groups` và nhóm
`RAW/CURATED/ENTITIES/SEMANTIC/CHUNKS/EMBEDDINGS`; domain/V2 dùng tên/nhóm ở trên. M04 SHALL tiêu thụ
projection V2 từ domain đang lưu, không diễn giải DTO v1 hoặc hard-code mapping cũ. V2 hiện chưa expose
trực tiếp `quality_report_id`, `lineage_root`, `completeness`; phải dùng additive V2 evolution hoặc exact
companion reader có producer-consumer tests, không đọc private schema M08.

Reader V2 pin version nhưng repository lookup chủ yếu theo manifest ID rồi application kiểm tra version;
chưa có public history/head pagination. Reconciliation/rebuild cần public tenant-bound cursor contract.

## Actors and consumers

- **L2-M08 producer**: phát hành immutable accepted manifest độc lập với L3; không chờ receipt.
- **L3-M04 intake/reconciler**: verify exact manifest, registry, job, lifecycle, resync/reconcile.
- **Layer 3 materialization composition**: nhận exact route, gọi public L2 readers và M01/M02/M03 writers.
- **M01/M02/M03**: sở hữu business data/index và verification result; không tự chọn current head.
- **Layer 4**: read-only lineage/head eligibility consumer; không ghi M04.
- **Layer 5/operator**: xem safe status/lag và yêu cầu audited resync; không browse business data.
- **Auditor/support**: trace correlation/receipt/history trong đúng tenant và purpose.

## User scenarios and independent acceptance

### US-01 — Register exact published manifests idempotently (P1)

1. **Given** cùng `PUBLISHED` event đến hai lần với cùng identity/version/checksum, **when** intake,
   **then** có một registry row, một logical job; lần sau verify/no-op.
2. **Given** cùng org/scope/version hoặc manifest identity nhưng checksum khác, **when** intake,
   **then** integrity conflict được lưu, không overwrite và head không đổi.
3. **Given** sai tenant/version/checksum hoặc unknown major, **when** đọc manifest, **then** fail closed,
   không rò source/metadata tenant khác.

### US-02 — Recover without duplicate effects (P1)

1. **Given** worker commit page 7 rồi chết, **when** lease mới resume, **then** bắt đầu sau page 7,
   verify effect đã commit, không tăng logical count và receipt chưa complete sớm.
2. **Given** store commit thành công nhưng ack/checkpoint chưa ghi, **when** retry, **then** verify effect
   trước no-op/replay; không dựa riêng vào task success.
3. **Given** lease cũ hết hạn, **when** worker cũ ack sau worker mới, **then** fencing từ chối ghi cũ.

### US-03 — Distinguish business PARTIAL from materialization failure (P1)

1. **Given** file manifest `PARTIAL`, 332 `REVIEW_PENDING` omissions và mọi published entry đã verify,
   **when** finalize, **then** receipt `COMPLETED`, completeness vẫn `PARTIAL`, omissions=332 và không
   omission nào được index. 332 chỉ là fixture, không hard-code.
2. **Given** một required entry chưa verify/thiếu required lineage, **when** finalize, **then** job là
   `PARTIAL_FAILED` hoặc integrity failure phù hợp và receipt không `COMPLETED`.

### US-04 — Advance current monotonically and preserve history (P1)

1. **Given** v2 đến khi v1 đang chạy, **when** v2 complete trước, **then** v2 current; v1 complete muộn
   chỉ audit, không đẩy head lùi.
2. **Given** v2 bỏ entry của v1, **when** v2 current, **then** entry mất khỏi current scope, history còn;
   object vẫn current ở scope khác không bị tombstone toàn cục.
3. **Given** M08 head mới chưa materialize xong, **when** L4 đọc current, **then** L3 current cũ không
   mất hoặc trộn với snapshot mới.

### US-05 — Reconcile partial cross-store success (P1)

1. **Given** Neo4j MERGE thành công nhưng receipt chưa commit, **when** retry/reconcile, **then** node/
   edge không nhân bản và receipt chỉ complete sau count/root/evidence verify.
2. **Given** event và manual resync chạy gần nhau, **when** cùng intake manifest, **then** một effect.
3. **Given** replay/resync cùng manifest, **when** đối chiếu registry và stores, **then** duplicate=0
   theo identity/count/checksum, không chỉ HTTP/task success.

### US-06 — Trace evidence to the real source (P1)

1. **Given** claim/chunk có PDF citation, **when** trace, **then** đi qua exact artifact, normalized
   element/evidence, page/line hoặc span khi có, Drive fileId/revision hoặc modifiedTime thực tế,
   sealed checksum/run L2 và L1 lineage khi public contract có.
2. **Given** Mongo-derived object, **when** trace, **then** source có collection và `_id`; không bịa
   page/line hay provider checksum.
3. **Given** thiếu mắt xích bắt buộc, **when** finalize/read, **then** entry chưa `INDEXED`, receipt chưa
   complete và result báo `MISSING`/`PARTIAL` cùng missing link cụ thể.

### US-07 — Operate independently and rebuild truthfully (P1)

1. **Given** L3 `NOT_CONFIGURED` hoặc Neo4j down, **when** M08 publish, **then** M08 vẫn thành công;
   L3 status đo được và resync sau phục hồi.
2. **Given** test environment sạch và artifacts còn retention, **when** rebuild, **then** head, counts,
   entry roots, source refs khớp bản trước.
3. **Given** required L2 artifact hết retention, **when** rebuild, **then** báo
   `REBUILD_NOT_POSSIBLE`, không tuyên bố thành công.

## Scope

### In scope

- Intake `PUBLISHED`, theo dõi `SUPERSEDED`, xử lý `REVOKED`; event/polling/resync chung idempotency.
- Manifest/entry/omission registry; job/entry states; page checkpoint, lease/fence, retry, receipt, head.
- Catalog pointer tới M01 record/entity/fact, M02 chunk/vector, M03 node/relation, quality/artifact;
  source reference, evidence, lineage hai chiều.
- Membership/tombstone theo scope, history/audit và verify sau partial success không có 2PC.
- L4 read-only lineage/head; L5 status/resync; rebuild từ retained public L2 truth.

### Out of scope

- Raw/object store, bucket L3, raw Mongo/PDF, sealed L2 copy, raw snapshot.
- Ghi curated/vector/graph thay M01/M02/M03; processing/quality/review decision.
- Business browser, search/answer generation, request-time masking hoặc arbitrary graph query.
- Bắt M08 chờ L3, thêm nhóm RAW, đọc private schema L1/L2.
- Physical DDL/index syntax, queue technology, endpoint shape, deployment topology (plan work).

## Main flow, lifecycle and failure model

M08 publish → event/reconciliation cursor → M04 exact read/register → lease/fence → composition đọc
exact entry theo page → store commit+verify → M04 catalog/source/evidence/lineage+checkpoint → receipt
→ CAS current/membership → status/outbox.

- `PUBLISHED`: materialize nếu eligible, pin checksum/root.
- `SUPERSEDED`: in-flight job có thể complete cho audit nhưng không vượt current version cao hơn.
- `REVOKED`: không materialize mới, rút serving eligibility; history/audit còn.
- Event có thể trùng/sai thứ tự/mất và chỉ là wake-up/reference. Public persisted truth mới là authority.
- Không có distributed transaction giữa PostgreSQL và Neo4j. Partial success để lại durable state có
  thể verify/reconcile; task ack không đủ để complete receipt/current.

Job states: `PENDING`, `RUNNING`, `COMPLETED`, `PARTIAL_FAILED`, `FAILED_INTEGRITY`,
`FAILED_RETRYABLE`, `SUPERSEDED_BEFORE_SYNC`, `REVOKED`. Entry states: `PENDING`, `FETCHED`,
`VERIFIED`, `INDEXED`, `FAILED_INTEGRITY`, `FAILED_RETRYABLE`, `OMITTED`.

`FAILED_INTEGRITY` không chuyển thẳng sang `INDEXED`; cần version/contract evidence mới. Retryable
failure có attempt/deadline/backoff hữu hạn. Omission chỉ vào registry/audit, không materializer.

## Public contracts and dependency boundaries

Tên M04 là đề xuất theo convention repo, đều DRAFT tới khi machine-verifiable tests khóa shape.

| Contract | Producer | Consumers | Minimum behavior / compatibility |
| --- | --- | --- | --- |
| `PublishedManifestReaderV2` | L2-M08 | L3-M04 | Hiện có; exact org/id/version/checksum/lifecycle/groups/omissions; additive V2 hoặc new major nếu breaking |
| Published head/manifest cursor reader | L2-M08 | M04 reconciler | Chưa có; tenant-bound deterministic cursor, checksum/head, bounded pages |
| M04/M05/M06/M07 exact readers | L2 owners | composition/M04 evidence | Bổ sung consumer/fields bằng compatible version; không private import |
| Manifest intake port V1 | M04 | relay/reconciler/resync | Cùng validate/register/dedupe cho mọi trigger; no raw payload |
| Store verification ports | M01/M02/M03 | M04 | Exact route/result, counts/roots/checksum/reference receipt; idempotent |
| `LineageReadPortV1` | M04 | L4 | Trace manifest/artifact/entity/chunk/claim, current/pin, bounded cursor, missing links |
| Head/eligibility read V1 | M04 | L4, visibility writers | Completed-only exact token/version/checksum, revoke/lag status |
| Layer3 status query V1 | M04 | L5 gateway | Capability/health/lag/job/receipt safe metadata only |
| Resync manifest command V1 | L5 gateway | M04 | Authorized exact scope/manifest/range/reason/correlation; durable idempotent acceptance |
| Materialization outbox V1 | M04 | composition/L5 | Reference-only, deduped; no secret/PII/business payload |

Unknown major fail closed. Additive fields giữ semantics trong major; breaking canonicalization/lifecycle
tạo major mới. L4 read-only; L5 status/resync only; không consumer nào đọc bảng M04 trực tiếp.

## Functional requirements

- **L3-M04-FR001 — Exact identity**: registry SHALL bind org, scope, manifest/logical ID, version,
  checksum, root run, generation, lifecycle, completeness, lineage root và contract version.
- **L3-M04-FR002 — Eligibility**: only `PUBLISHED` starts new work; superseded/revoked follow rules above.
- **L3-M04-FR003 — Input validation**: before dispatch verify tenant, exact manifest/checksum/roots,
  groups/applicability, entries, omissions and supported contract.
- **L3-M04-FR004 — Routing**: use tested V2/domain group names; unknown fails closed; omission not dispatched.
- **L3-M04-FR005 — Reconciliation**: bounded durable cursor recovers lost/out-of-order events through same intake.
- **L3-M04-FR006 — Dedupe/conflict**: exact replay no-op/verify; same identity/version another checksum conflicts.
- **L3-M04-FR007 — Durable states**: persist job/entry state, attempt, retryability, safe error, timestamps/correlation.
- **L3-M04-FR008 — Checkpoint**: after verified commit persist cursor, page/checksum, accumulated count/root,
  attempt, lease expiry and fence.
- **L3-M04-FR009 — Lease fencing**: only current lease/fence advances checkpoint/receipt.
- **L3-M04-FR010 — Store verification**: verify M01/M02/M03 exact count/root/checksum; task success insufficient.
- **L3-M04-FR011 — Partial success**: inspect prior effects and converge without duplicate/destructive rollback.
- **L3-M04-FR012 — Receipt**: carry identity/checksum, M08 completeness, materialization state,
  required/verified/failed entries, omissions by reason, store counts/roots, times, safe errors, correlation.
- **L3-M04-FR013 — Completion**: only all required published entry/store/reference/evidence/lineage
  verification permits `COMPLETED`; valid M08 `PARTIAL` MAY complete.
- **L3-M04-FR014 — Monotonic head**: CAS org+scope never decreases version or exposes incomplete head.
- **L3-M04-FR015 — M08 relation**: retain M08 head relation but own independent materialized head;
  M08 advancing alone does not change L3 current.
- **L3-M04-FR016 — Membership**: current follows completed head; history remains; shared object tombstone
  only when no relevant current scope references it.
- **L3-M04-FR017 — Snapshot reads**: L4 pins head/manifest to avoid mixed catalog/graph/index snapshots.
- **L3-M04-FR018 — Catalog ownership**: store pointers/verification metadata, not M01/M02/M03 content.
- **L3-M04-FR019 — Drive source**: when public, keep fileId, revision or modifiedTime, provider checksum
  if present, source asset, L2 run/sealed checksum and L1 ref; absence explicit, never synthesized.
- **L3-M04-FR020 — Mongo source**: keep collection/`_id`, source asset, L2 run/sealed checksum and
  public upstream lineage; no PDF locator semantics.
- **L3-M04-FR021 — Evidence**: each edge binds exact IDs/version/checksum, tenant, role/origin and
  break status; inference is not accepted fact.
- **L3-M04-FR022 — Trace result**: lineage returns `COMPLETE`, `PARTIAL` or `MISSING`, names unavailable
  links safely and bounds/paginates traversal.
- **L3-M04-FR023 — Tenant/security**: trusted tenant/purpose on every read/command; no cross-tenant leak.
- **L3-M04-FR024 — Independence**: no-config/degraded/outage is observable but never fails M08 publish.
- **L3-M04-FR025 — Audit/metrics**: actor, purpose, correlation, transitions; queue/L2/catalog/graph/
  verify/total times, counts/retries and publish→receipt/current lag.
- **L3-M04-FR026 — Minimization**: no secret, raw PDF/Mongo, dense payload, unrestricted PII in log/event/status.
- **L3-M04-FR027 — Bounded work**: page size 100–500, bounded memory/concurrency/retry/pool use.
- **L3-M04-FR028 — Rebuild**: use retained public L2 manifests/readers; reproduce truth or report gap.

## Business rules

- **L3-M04-BR01 — Exact registration/lifecycle**: unique tenant/scope/version/checksum plus manifest
  identity; only eligible lifecycle; checksum conflict never overwrites or advances head.
- **L3-M04-BR02 — Durable idempotent progress**: all triggers share job/entry identity, checkpoint,
  lease/fence. Replay verify/no-op and creates no new logical row/node/edge.
- **L3-M04-BR03 — Verified completion**: receipt completes only after all required published entries
  and applicable store/evidence/lineage verify. Omission counted, never materialized; M08 `PARTIAL`
  differs from L3 `PARTIAL_FAILED`.
- **L3-M04-BR04 — Monotonic current membership**: only `COMPLETED` receipt CASes head; version never
  regresses; tombstone is scope-aware; history remains.
- **L3-M04-BR05 — Evidence without raw ownership**: retain exact public pointers/checksums and report
  missing facts; never copy raw/sealed source, invent provider metadata or promote inference.

Cross-layer `L3-BR-X01…X11` và ADR-L3-001…009 apply in full.

## Logical data entities

Physical names/DDL are plan work. Logical namespace `layer3_catalog` requires:

| Entity | Business key / purpose | Required constraints/lookups |
| --- | --- | --- |
| Manifest Registry | org+scope+version; manifest ID+checksum | Unique exact identity, lifecycle/completeness/roots, conflict/head/reconcile |
| Manifest Entry | manifest+group+artifact+version+checksum | Unique exact entry, owner/required/applicable/state/store result/retry |
| Manifest Omission | manifest+group+target+reason+root | Separate denominator/count; never materialized |
| Materialization Job | exact manifest checksum | One job across triggers, state/attempt/lease/fence/deadline/correlation |
| Materialization Checkpoint | job+entry+page | Cursor/page checksum/count/root/fence; resume/stale rejection |
| Materialization Receipt | manifest+result attempt | Immutable summary, counts/roots/errors/times |
| Current Head | org+scope | Monotonic version/checksum/receipt/token/eligibility |
| Manifest Membership | org+scope+manifest+object | Active/tombstoned history, shared-scope safety |
| Artifact Catalog | exact artifact version/checksum | Owner store pointer, quality/producer/classification, reverse lookup |
| Source Reference | provider+stable source+known revision | Drive/Mongo discriminated shape, explicit absence, L2/upstream refs |
| Evidence Pointer | exact evidence ID/version/checksum | Locator/role/origin/classification/break status |
| Lineage Edge | tenant+exact from/to+kind/version | Bidirectional bounded traversal, accepted/inferred semantics |
| Materialization Inbox/Outbox | event/dedupe identity | Reference relay/status/retry/lease/correlation |

Indexes must serve tenant/scope/version/head, pending/retry/lease, artifact/source/evidence reverse
lookup and bounded lineage traversal. Exact index/retention design belongs to plan.

## Acceptance criteria

- **L3-M04-AC01 — Duplicate/conflicting intake**: duplicate same checksum produces one row/job;
  same identity/version different checksum records conflict and changes no head/store count.
- **L3-M04-AC02 — Page-7 recovery**: committed page 7 followed by crash resumes after verified
  progress, no effect-count change, no premature completed receipt; stale fence cannot ack.
- **L3-M04-AC03 — Valid partial manifest**: file `PARTIAL` + fixture 332 `REVIEW_PENDING`, all published
  entries verified → receipt `COMPLETED`, completeness `PARTIAL`, omissions 332, omitted objects absent.
- **L3-M04-AC04 — Concurrent v1/v2/tombstone**: v2 remains current after late v1; removed item leaves
  that scope, history and other current scope membership remain.
- **L3-M04-AC05 — Evidence chain**: published PDF claim/chunk traces exact artifact→normalized/evidence
  element→page/line/span if supplied→Drive identity→L2 sealed checksum/run→available L1 lineage;
  missing required link blocks `INDEXED`/`COMPLETED` and is reported.
- **L3-M04-AC06 — Graph before receipt**: Neo4j commit then catalog failure; retry adds zero nodes/edges
  and completes only after exact verification.
- **L3-M04-AC07 — Fail closed**: wrong org/checksum/version/major changes no effect/head and leaks no metadata.
- **L3-M04-AC08 — Independence/recovery**: L3 absent/graph down does not fail M08; status is truthful and
  authorized resync converges after recovery.
- **L3-M04-AC09 — Event/resync race**: concurrent triggers yield one job and zero duplicate across all stores,
  proven by count/checksum not task success.
- **L3-M04-AC10 — Rebuild**: retained truth reproduces head/counts/roots/source refs; retention gap returns
  `REBUILD_NOT_POSSIBLE` and never false success.
- **L3-M04-AC11 — Revoked/superseded**: revoke removes serving eligibility but keeps history;
  superseded in-flight result cannot replace newer current.
- **L3-M04-AC12 — Snapshot-safe L4**: visibility mismatch returns not-ready/lag or consistent pin,
  never mixed old/new labeled current.

## Error outcomes and retry policy

| Outcome | Retryable | Required effect |
| --- | --- | --- |
| `NOT_CONFIGURED` | After config change | Status only; L2 unaffected |
| `MANIFEST_NOT_FOUND` / `RETENTION_GAP` | After producer change | No dispatch/head; rebuild gap explicit |
| `TENANT_MISMATCH` / `CONTRACT_UNSUPPORTED` | No | Safe denial, no existence leak |
| `CHECKSUM_CONFLICT` / `ROOT_MISMATCH` | No | Preserve original; integrity state; head unchanged |
| `REFERENCE_GAP` / `EVIDENCE_GAP` | Valid new version only | Entry not indexed; receipt incomplete |
| `STORE_UNAVAILABLE` / `L2_READ_TIMEOUT` | Bounded | Keep checkpoint; no fake completion |
| `LEASE_LOST` / `FENCE_STALE` | No for stale worker | Reject mutation; preserve successor progress |
| `HEAD_REGRESSION` / `CAS_CONFLICT` | Reconcile | Current unchanged; compare authoritative state |
| `CURSOR_INVALID` / `PAGE_CHECKSUM_MISMATCH` | No | Do not advance progress |
| Unknown safe error | Bounded then classify | `FAILED_RETRYABLE`; no payload in log/status |

## Security and privacy requirements

- Trusted server context supplies org/actor/role/purpose; event/client fields cannot self-authorize.
- All primary/reverse lookups include tenant; IDs/checksums alone never bypass isolation.
- L4 receives safe metadata/evidence/classification; L5 receives status only.
- Audit/events/outbox never contain raw content, vectors, secret or unrestricted PII.
- Negative role/grant tests prove M04 write isolation; direct cross-schema access is never a fallback.

## Non-functional requirements

- **L3-M04-NFR01**: 100% published entries verify with producer canonicalization/byte contract;
  omissions have a separate denominator/root.
- **L3-M04-NFR02**: replay/resync/concurrent triggers produce zero duplicates; v1/v2 never regress current.
- **L3-M04-NFR03**: 100% current objects trace to manifest and available source level; missing is explicit.
- **L3-M04-NFR04**: crash at every page/store/receipt/head boundary converges to uninterrupted truth.
- **L3-M04-NFR05**: PoC targets: 21,170 Mongo references ≤15 minutes; 1,390 file references ≤10
  minutes after readers ready, separating queue/network/catalog/graph/verify. Targets/fixtures are not claims.
- **L3-M04-NFR06**: page 100–500, bounded memory/pool/concurrency/retries and deterministic cursors.
- **L3-M04-NFR07**: outage remains measurable/resyncable; unavailable store never appears completed/PASS.
- **L3-M04-NFR08**: metrics include queue_wait_ms, read_l2_ms, catalog_ms, graph_ms, verify_ms,
  total_ms, counts/retries and publish→receipt/current lag; logs pass secret/PII scan.

## Dependencies and assumptions

- CP01 locks V2 completeness/lineage truth, event compatibility, head/history cursor and relay.
- M04/M05/M06/M07 readers stay exact/bounded/tenant-bound; missing fields require producer-owned
  additive/versioned contract and producer-consumer tests.
- M01/M02/M03 DRAFT write/visibility contracts are the verification boundary; no private repo/DB import.
- Provider fields are conditional: Drive may return revision or modifiedTime and may lack checksum;
  Mongo has collection/`_id`, not PDF locators.
- Rebuild depends on measured retention; impossible history is reported, not reconstructed by guess.
- CP02 may use downstream fakes for skeleton, but cannot claim real `COMPLETED` until CP03/04/05;
  CP06 closes lineage/L5/rebuild/E2E.

## As-built vs required changes

| Baseline path/contract | As-built truth at `46515535…` | Required change / owner |
| --- | --- | --- |
| `quality_review/public/v2/manifests.py` | V2 exists, M04 sole consumer; lacks completeness/quality/lineage roots | Additive V2 or successor + M08↔M04 tests |
| `quality_review/application/queries/read_layer3_manifest.py` | Exact projection/checks exist | Preserve; close historical version semantics and safe errors |
| `quality_review/composition.py` | Reader in `M08Composition` | Prove active runtime wiring, not only local compose test |
| M08 persistence/query | Exact head lookup, no public paged history/since query | Add owner cursor reader; no direct table access |
| M08 outbox/events | Durable refs; naming families differ; no L3 relay | Compatibility decision + deduped relay/inbox/reconcile |
| M04 V2 normalized/evidence | M01 allowed; source ref generic; provider details incomplete | Add M04 evidence/source projection compatibly |
| M05 V2 / M06 V1 | M01/M03 consumers and evidence refs exist | Minimal M04 lineage consumer/companion contracts |
| M07 V2 | Payload reader for M02 only | M04 uses M02 verification metadata; never opens vector payload |
| `layer3/materialization.py` | Exact M01/M02/M03 routes; semantic group naming inconsistent for graph | One tested adapter mapping; unknown fail closed |
| `layer3/composition.py` | M01–M03 capability gated; waiting M04 | Compose/inject real M04 authority, preserve independence |
| M01–M03 metadata authority ports | Protocol/fake placeholders | Implement once in M04; no fabricated production authority |
| `layer3/metadata_lineage/**` | Absent | Create in implementation phase; no fifth module |
| catalog migration namespace | Absent | Plan forward migration/roles/grants |
| L3 registry/checkpoints docs | M01–M03 DRAFT; CP02 BLOCKED | Register DRAFT M04 and update only after immutable evidence |

## Measurable success criteria

- **SC-01**: duplicate same-checksum intake yields exactly one manifest/job; conflict yields zero overwrite/head change.
- **SC-02**: crash/retry/resync at every boundary yields zero duplicate and identical counts/roots/heads.
- **SC-03**: 100% required published entries have store/evidence/lineage verification before completion.
- **SC-04**: all v1/v2 races show zero head regression and correct scope/history membership.
- **SC-05**: 100% current objects return manifest plus available source trace; missing never fabricated.
- **SC-06**: tenant/version/checksum/fence/role negative tests expose zero unauthorized data/mutation.
- **SC-07**: L2 publish succeeds in all no-L3/degraded tests; L3 status/resync converge truthfully.
- **SC-08**: retained rebuild matches head/counts/roots/source refs; retention gaps fail accurately.
- **SC-09**: benchmark reports actual results against 15/10-minute targets with component timings;
  unmet target remains quantified failure.

## Requirement-to-acceptance-to-evidence traceability

| Requirement | Acceptance | Minimum evidence | Gate |
| --- | --- | --- | --- |
| FR001–006, BR01 | AC01, AC07, AC11 | M08↔M04 contract, duplicate/conflict/lifecycle | CP01/02 |
| FR007–011, BR02 | AC02, AC06, AC09 | State/lease/fence/crash/race/partial-store | CP02/06 |
| FR012–013, BR03 | AC03, AC05, AC06 | Receipt/completeness/omission/store verify | CP02/06 |
| FR014–017, BR04 | AC04, AC11, AC12 | CAS/membership/tombstone/snapshot | CP02/06 |
| FR018–022, BR05 | AC05, AC10 | Source/evidence/lineage E2E/rebuild | CP06 |
| FR023–028, NFR01–08 | AC07–10 | Security/no-config/metrics/benchmark/rebuild | CP02/06 |

## Acceptance checkpoints

1. **CP01 dependency**: M08 V2 truth, event/relay, reconciliation cursor and required L2 source/evidence
   readers have producer-consumer compatibility evidence.
2. **L3-CP02**: logical catalog migration, registry/intake/state/checkpoint/lease/fence/receipt/head and
   composition skeleton pass duplicate/crash/race/lifecycle/tenant/source tests. Fakes cannot prove real completion.
3. **CP03–CP05 dependencies**: M01/M02/M03 return exact counts/roots and visibility; partial success
   reconciles without 2PC or duplicate.
4. **L3-CP06**: full lineage, L4 read, L5 status/resync, security, rebuild and benchmarks run on an
   immutable commit/environment. Missing external evidence keeps `BLOCKED`.

## ADR alignment

- **ADR-L3-001**: exactly four modules; M04 owns catalog/lineage; composition is not a fifth module.
- **ADR-L3-002**: pull after independent M08 publish and independent L3 receipt.
- **ADR-L3-003**: pointers/checksums, never raw/sealed copies.
- **ADR-L3-004**: isolated logical schema/role/migration namespace; physical design in plan.
- **ADR-L3-005/006**: verify M02/M03 effects without owning their content/transactions.
- **ADR-L3-007**: project-owned catalog; OpenMetadata not assumed.
- **ADR-L3-008**: event+resync+reconcile share idempotency/recovery.
- **ADR-L3-009**: L5 status/resync only, no data browser.

## Open verification facts for clarify/plan

Không còn câu hỏi phạm vi cần người dùng trả lời. Các fact sau phải đóng bằng evidence:

| Open fact | Current evidence | Closure |
| --- | --- | --- |
| V2 completeness/quality/lineage | Domain có; V2 thiếu | Additive/successor schema tests |
| Canonical M08 event name | Hai naming family | Compatibility decision + relay tests |
| Reconciliation pagination | Private head only | Public tenant cursor + restart tests |
| Historical version lookup | Request pin; repo mostly ID lookup | Multi-version persistence/read evidence |
| Drive revision/checksum | Generic refs/source asset | Provider projection value or explicit absence |
| Mongo collection/`_id` | Upstream owner; lineage chưa đóng | E2E public reference test |
| M04 consumer on M04–M07 | Existing literals favor M01–M03 | Minimal owner-approved deltas/tests |
| `SEMANTIC_ARTIFACTS` vs `SEMANTIC_ENRICHMENT` | As-built mismatch | One tested mapping; unknown fail closed |
| L2 rebuild retention | Not guaranteed | Named policy + success/gap evidence |
| PoC performance | Targets only | Repeatable benchmark with commit/fixture/environment |

Spec review makes M04 ready for `$speckit.plan`; it does not promote contracts, implement M04,
mark CP02/CP06 PASS or claim benchmark success.
