# Module Specification: L3-M03 — Knowledge Graph Store

**Tên tiếng Việt**: Kho đồ thị tri thức có phiên bản và bằng chứng cho Layer 4
**Status**: DRAFT — SPECIFICATION READY, IMPLEMENTATION NOT STARTED
**Owner**: Layer 3 / L3-M03
**Boundary**: Materialize entity, relation và semantic projection đủ điều kiện; quản lý graph
version/membership; cung cấp graph write/read/visibility contracts
**Date**: 2026-11-20
**Checkpoint**: L3-CP05
**Source baseline**: repository `main` tại
`c164d43ba80330c2d154b4c8c9a586cf8d387c99` (`feat: implement L3-M02 vector index`,
2026-11-20 21:15:39 +07:00), được xác nhận là HEAD mới nhất của
`HuyDang05/Data-Platform` tại thời điểm lập spec
**Design sources**: Google Doc `KLTN_Data platform`, tabs `Thiết kế chi tiết layer 3` và
`Quy trình phát triển Layer 3`, phiên bản hiển thị 1.1 ngày 2026-11-20

## Purpose and outcomes

L3-M03 sở hữu graph projection phục vụ traversal có căn cứ giữa customer, order, ticket
complaint, document mention và các semantic object chỉ khi upstream contract xác định được
mapping chính xác. Module nhận exact route đã được L3-M04 xác thực, đọc exact artifact từ
public reader của owner, kiểm tra tenant/type/direction/checksum/evidence/endpoints rồi
materialize graph bất biến theo version.

Kết quả quan sát được khi module hoàn thành:

- Một stable entity trong một organization được dùng lại xuyên run; version và manifest
  membership được giữ riêng, không ghi đè lịch sử hoặc clone theo manifest.
- Quan hệ M05 giữ nguyên loại và hướng gốc; traversal nghiệp vụ có thể đi xuôi/ngược cạnh
  nhưng không tạo cạnh đảo chiều giả.
- M06 chỉ đóng góp graph object khi artifact `ACCEPTED`, có full evidence và mapping đã
  được contract xác nhận. `REJECTED`, `REVIEW_REQUIRED`, omission và mapping chưa biết
  đều fail closed.
- Replay, crash sau graph commit, resume theo page và concurrent manifests hội tụ về cùng
  count/root, không tạo logical duplicate và không để graph chưa có receipt/current bị lộ.
- Layer 4 đọc neighbor/path depth tối đa 3 bằng stable public identities, đúng tenant và
  snapshot; không nhận arbitrary Cypher, internal Neo4j IDs, raw PII hoặc protected payload.
- CP05 chỉ PASS sau integration trên Neo4j thật/disposable cùng evidence commit, count/root,
  security và latency. Spec review hoặc fake graph không phải bằng chứng hoàn thành.

## Repository baseline and truth classification

### Đã triển khai

- `src/data_platform/layer3/curated_store/**` và public contracts M01 đã tồn tại; M01 lưu
  canonical entity/relation/fact và có current/pinned read semantics. Contract registry vẫn
  đánh dấu DRAFT.
- `src/data_platform/layer3/vector_index/**` và public contracts M02 đã tồn tại; M02 có
  metadata-authority ports, visibility CAS và local evidence. CP04 vẫn `BLOCKED` theo
  `integration/layer3/checkpoints.md`.
- `src/data_platform/layer3/materialization.py` hiện chỉ route M01/M02;
  `src/data_platform/layer3/composition.py` chỉ compose M01/M02 và chờ M04 authority.
- M05 public V2 có exact batch/page/lookup, stable `entity_id`, snapshots, members và
  relation refs. M05 công bố bốn `EntityType`: `CUSTOMER`, `ORDER`,
  `TICKET_COMPLAINT`, `DOCUMENT_MENTION`; sáu relation: `PLACED`, `RAISED_BY`,
  `CONCERNS_ORDER`, `MENTIONS`, `COREFERS_WITH`, `MENTIONS_POLICY`.
- M06 public V1 có `SEMANTIC_METADATA`, `ENRICHMENT_VALUE`, `ENTITY_MENTION`,
  `SEMANTIC_CLAIM`, `RELATIONSHIP_CLAIM`, `DERIVED_ASSESSMENT`; disposition gồm
  `ACCEPTED`, `REVIEW_REQUIRED`, `REJECTED`, `SUPERSEDED`. Accepted artifact yêu
  cầu full support coverage.
- M08 public V2 chỉ cho `L3-M04` đọc exact published manifest và lọc materializable
  entries bằng lifecycle/applicable/accepted.

### DRAFT nhưng đã có contract/code

- M01/M02 contracts, workers và visibility projections là DRAFT; code hiện hữu không chứng
  minh external integration gate/checkpoint đã PASS.
- M05 `EntityResolutionBatchReadRequestV2.consumer_module` hiện chỉ cho `L2-M06`,
  `L2-M08`, `L3-M01`; chưa có `L3-M03`.
- M06 `SemanticBatchReadRequestV1.consumer_module` hiện chỉ cho `L2-M07`, `L2-M08`,
  `L3-M01`, `L5-MANAGEMENT`; accepted-only guard mới khóa riêng `L3-M01`.
- M01 public read contract có entity/relation/fact projection và visibility token, nhưng
  chưa chứng minh M03 có thể dùng nó thay exact M05/M06 artifact identity.

### Phụ thuộc chưa có

- Package/runtime `layer3/knowledge_graph`, `GraphWritePortV1`, `GraphReadPortV1` và
  graph visibility contract chưa tồn tại.
- L3-M04 durable registry, reference validation, checkpoint, receipt và current-head
  authority chưa tồn tại; CP02 đang `BLOCKED`.
- CP00 chưa có evidence Neo4j AuraDB Free thật về connectivity, constraints/indexes, quota,
  driver/server version và operational limits.
- Không có exact mapping contract để biến M06 artifact thành `Topic` hoặc `Policy`;
  M06 không có artifact kind TOPIC/POLICY. `Document` cũng không phải M05 EntityType.

### L3-M03 sẽ xây

- Versioned graph identities, entity/relation versions, manifest membership, current
  projection, deterministic roots/counts, bounded materialization/reconcile và read-only
  neighbor/path surface.
- Allowlist type/direction từ contract; conditional semantic mapping registry; deduplication
  giữa M05 typed relation và M06 relationship projection bằng exact upstream identity.
- Capability/failure surface cho `NOT_CONFIGURED`, `GRAPH_UNAVAILABLE`, integrity
  conflict và bounded retry.

## Actors

- **L3-M04 authority**: đăng ký manifest, xác thực exact route/reference, giữ
  checkpoint/receipt/current head và phát visibility command.
- **L3 materialization composition/worker**: đọc public M05/M06 theo route exact, gửi page
  có căn cứ vào M03, verify kết quả rồi báo M04.
- **L2-M05 producer**: owner stable entity, snapshot, member và typed relation.
- **L2-M06 producer**: owner semantic artifact, disposition, evidence, confidence và
  optional upstream relation binding.
- **L3-M01**: owner curated entity/relation/fact; có thể cung cấp public projection để đối
  chiếu ID/evidence, nhưng M03 không đọc schema/repository nội bộ M01.
- **Layer 4 reader**: đọc graph facts/evidence theo authorization/snapshot, tự compose câu
  trả lời và áp masking/policy; không ghi graph.
- **Operator/auditor**: yêu cầu resync qua M04 và xem sanitized capability/count/root/
  latency evidence; không sửa graph business content.

## User scenarios and independent acceptance

### US-01 — Materialize stable typed graph and cross-source paths (P1)

1. **Given** exact M05 batch chứa Customer, Order, TicketComplaint và DocumentMention đã
   được M08 phát hành, **when** M03 materialize đúng tenant/version/checksum, **then**
   stable nodes và typed edges tồn tại với evidence, source artifact và membership tương
   ứng (`AC01`, `AC04`).
2. **Given** M05 có `PLACED Customer→Order`, `RAISED_BY TicketComplaint→Customer` và
   `CONCERNS_ORDER TicketComplaint→Order`, **when** Layer 4 yêu cầu đường
   Customer–Order–Ticket, **then** graph có thể traverse inbound/outbound nhưng response
   vẫn ghi hướng cạnh gốc; không tạo `Order→TicketComplaint` giả (`AC01`, `AC05`).
3. **Given** DocumentMention từ PDF liên kết Customer từ Mongo qua `MENTIONS`, **when**
   query path, **then** path xuyên nguồn dùng đúng stable IDs, checksums và evidence
   pointers (`AC01`).

### US-02 — Preserve versions, current membership and concurrent-head safety (P1)

1. **Given** hai runs tham chiếu cùng `(organization_id, stable_id)`, **when** cả hai
   materialize, **then** có một stable identity, các versions/memberships riêng và replay
   không tăng stable-node count (`AC01`, `AC02`).
2. **Given** v1 current, v2 đến khi v1 đang chạy, **when** v2 nhận receipt `COMPLETED`
   và CAS thành current trước, **then** v1 hoàn tất muộn không thể chiếm current
   (`AC02`, `AC06`).
3. **Given** v2 bỏ một edge nhưng edge/endpoint còn thuộc current scope khác, **when** v2
   được activate, **then** edge biến mất khỏi scope v2, lịch sử và scope khác vẫn còn
   (`AC06`).

### US-03 — Project accepted semantic facts without inventing knowledge (P1)

1. **Given** M06 `REJECTED` hoặc `REVIEW_REQUIRED` claim, **when** route được đối
   chiếu, **then** không có eligible semantic node/edge (`AC03`).
2. **Given** accepted `RELATIONSHIP_CLAIM` tham chiếu exact M05 upstream relation,
   **when** cả hai mô tả cùng sự kiện, **then** graph giữ một logical relation lineage,
   không tạo hai cạnh độc lập (`AC03`, `AC07`).
3. **Given** accepted successor n+1 có applied review receipt, **when** materialize,
   **then** version n+1 và evidence thật được giữ; predecessor không còn current nếu hết
   membership (`AC03`, `AC06`).
4. **Given** semantic key nói về topic/policy nhưng chưa có mapping contract, **when**
   materialize, **then** fail closed hoặc loại khỏi MVP có báo cáo dependency; không suy
   diễn từ text (`AC03`, `AC08`).

### US-04 — Recover from crash and integrity/availability failure (P1)

1. **Given** worker chết sau graph commit nhưng trước M04 receipt, **when** retry exact
   page, **then** count/root được verify, duplicate bằng 0 và receipt chỉ hoàn tất sau
   verify (`AC02`, `AC09`).
2. **Given** worker chết giữa page/node/edge, **when** resume từ checkpoint M04, **then**
   mọi required edge được đối chiếu lại và không có dangling current edge (`AC09`).
3. **Given** checksum/evidence/type/direction/endpoint sai, **when** write, **then** kết
   quả `FAILED_INTEGRITY`, không overwrite/retry vô hạn/đổi current (`AC10`).
4. **Given** Neo4j unavailable/quota/connection failure, **when** M03 được gọi, **then**
   trả lỗi cấu trúc; M08 vẫn publish độc lập và M04 không complete receipt nếu graph là
   required store (`AC11`).

### US-05 — Read bounded graph safely for Layer 4 (P1)

1. **Given** trusted authorization và current/pinned selector, **when** Layer 4 query
   neighbors/path với depth ≤3, limit ≤100, **then** response deterministic chỉ chứa
   eligible objects cùng snapshot với stable IDs, versions, evidence và hướng thật
   (`AC12`).
2. **Given** org A và B cùng stable_id, **when** A query, **then** path không thể qua
   endpoint B; tenant predicate áp trên anchor, mọi node và hai đầu edge (`AC13`).
3. **Given** graph page đã ghi nhưng chưa có receipt/current hoặc head đã revoked,
   **when** current query, **then** dữ liệu đó không xuất hiện (`AC12`, `AC14`).

## Scope

### In scope

- Exact materialization của M08 groups `ENTITY_RESOLUTION` và `SEMANTIC_ARTIFACTS`
  do M04 route.
- M05 stable entity types và typed relations đúng allowlist/source-target direction.
- Conditional projection cho M06 accepted mention/claim/relationship/assessment chỉ khi
  mapping contract, exact subjects/endpoints và evidence đầy đủ.
- Immutable versions, deterministic relation identity, manifest/scope membership,
  current/historical visibility, supersession/revocation/tombstone theo membership.
- Bounded page writes, replay, conflict, resume/reconcile counts + canonical roots.
- Read-only neighbors/path với tenant/auth/snapshot/depth/limit/cursor/deadline.
- Additive/versioned M05/M06 consumer deltas cho L3-M03 cùng producer-consumer tests.

### Out of scope

- Raw PDF/Mongo record, normalized full document, sealed L2 artifact, email/phone thô,
  secret, DSN, protected payload hoặc unrestricted display label trong graph.
- Entity resolution, relation extraction mới, semantic inference, confidence generation,
  review/quality decision hoặc tự chọn manifest/latest head.
- M01 curated ownership, M02 vector index, M04 registry/checkpoint/receipt/head/lineage.
- Arbitrary Cypher, mutation từ L4, response synthesis, request-time masking/policy.
- `Product` node; M05 không công bố Product EntityType.
- `Document`, `Claim`, `Topic`, `Policy` khi chưa có exact source/mapping contract.
- Physical Cypher/DDL, driver pooling, worker wiring và file layout chi tiết; chuyển sang
  `$speckit.plan` sau CP00 probe.

## Inputs, outputs and ownership

| Flow | Owner/source of truth | L3-M03 behavior | Output/consumer |
| --- | --- | --- | --- |
| Manifest route + verified refs | L3-M04 over M08 V2 | Chỉ nhận exact applicable/accepted entry; không discover latest | Graph result/checkpoint verification cho M04 |
| Entity/member/relation | L2-M05 V2 | Giữ stable identity, version, type, direction, checksum, evidence | Versioned graph projections |
| Accepted semantic artifact | L2-M06 V1 | Accepted-only + mapping + evidence; dedupe exact M05 projection | Conditional semantic projections |
| Curated projection | L3-M01 public | Optional ID/evidence cross-check; không đọc schema nội bộ | Integrity evidence |
| Visibility command | L3-M04 | Completed-receipt CAS, activate/revoke membership | Current graph projection |
| Neighbor/path read | Layer 4 | Enforce auth, tenant, snapshot, allowlists, bounds | Graph facts + evidence pointers |

## Public contracts

| Contract | Producer | Consumers | Version / maturity | Compatibility |
| --- | --- | --- | --- | --- |
| `PublishedManifestReaderV2` | L2-M08 | L3-M04 | EXISTING DRAFT v2 | Exact org/id/version/checksum; M04 route only |
| `EntityResolutionBatchReaderV2` | L2-M05 | L3-M03 composition | EXISTING v2 + REQUIRED DELTA | Add `L3-M03`; exact batch/page/item; no private import |
| `SemanticBatchReaderV1` | L2-M06 | L3-M03 composition | EXISTING v1 + REQUIRED DELTA | Add `L3-M03`, force `ACCEPTED_ONLY` |
| M01 public read/projection | L3-M01 | approved L3 consumers | EXISTING DRAFT v1 + POSSIBLE DELTA | Exact ID/evidence cross-check only |
| `GraphWritePortV1` | L3-M03 | L3 composition | PROPOSED v1 | Paged idempotent write; refs; counts/root; safe errors |
| `GraphVisibilityPortV1` | L3-M03 | L3-M04 | PROPOSED v1 | Completed receipt + expected prior head/projection CAS |
| `GraphReadPortV1` | L3-M03 | Layer 4 | PROPOSED v1 | Bounded neighbors/path; auth + tenant + current/pin |
| Semantic mapping registry | owner agreed in plan | M03 | REQUIRED before enabling type | Exact kind/key/schema/binding mapping; versioned/fail-closed |

### GraphWritePortV1 behavioral contract

Request SHALL carry organization/correlation/scope; manifest id/version/checksum; group,
artifact id/version/checksum, producer, route and verified-reference receipt; page/cursor,
batch/page/item checksums, expected counts and idempotency key; graph objects, evidence and
memberships; mapping contract id/version/root for conditional semantic projections.

Result SHALL separate accepted/inserted/unchanged/rejected counts for stable entities,
versions, relations and memberships; return deterministic page/artifact root, cursor and
sanitized error. Same identity/version/checksum is idempotent. Same identity/version with
another checksum is an integrity conflict and cannot overwrite.

### GraphVisibilityPortV1 behavioral contract

Command SHALL carry command identity/checksum, tenant/scope, target manifest, completed
receipt, expected previous manifest version and expected projection version. M03 returns
`APPLIED`, `UNCHANGED` or `FAILED`, projection version and changed membership count.
Head regression, stale CAS, receipt mismatch, unverified manifest and cross-tenant commands
are rejected.

Neo4j and M04 catalog have no common transaction. Current safety is therefore M04 head/
receipt token plus M03 membership verification on every read. Nếu M04 CAS xong nhưng graph
projection chưa theo kịp, CURRENT read trả structured not-ready/visibility-lag; không trộn
snapshot hoặc âm thầm phục vụ old head.

### GraphReadPortV1 behavioral contract

Request SHALL carry trusted authorization, organization/correlation, exactly one visibility
selector (M04-resolved current token hoặc authorized pinned manifest), anchor stable IDs,
`NEIGHBORS`/`PATH`, allowlisted types/direction, `max_depth` 1–3, `limit` 1–100,
cursor và deadline.

Response SHALL expose stable IDs, graph-object version, artifact id/version/checksum,
membership, evidence/source pointers, true relation direction và current/historical state.
Nó SHALL NOT expose internal Neo4j IDs, raw PII/protected payload, arbitrary properties hay
raw query text. Ordering/cursor deterministic cho cùng snapshot/request.

## Logical graph model and source matrix

### Logical identities

- **StableEntity**: `(organization_id, stable_id)`; key không chứa tên người/email/phone.
- **EntityVersion**: immutable snapshot identity gồm org, stable id, upstream snapshot/
  artifact version và checksum; tách khỏi stable identity.
- **GraphRelationVersion**: deterministic identity gồm org, owner relation/logical id,
  exact version/checksum, type và typed endpoints.
- **ManifestMembership**: bind graph object/version với org, scope, manifest identity và
  state. Không lưu mọi manifest trong một property list tăng vô hạn.
- **EvidencePointer**: exact IDs/roots/checksums; M04 sở hữu dereference/full lineage.

### Source-to-graph eligibility matrix

| Source | Candidate graph type | Creation condition | Evidence/membership | MVP |
| --- | --- | --- | --- | --- |
| M05 `CUSTOMER` | Customer | Exact stable snapshot, tenant/checksum valid | M05 evidence + M04 verified refs + membership | Included |
| M05 `ORDER` | Order | Như trên | Như trên | Included |
| M05 `TICKET_COMPLAINT` | TicketComplaint | Như trên | Như trên | Included |
| M05 `DOCUMENT_MENTION` | DocumentMention | Exact snapshot; không raw surface form | Như trên | Included |
| M05 `PLACED` | Customer→Order | Exact endpoint types/direction | relation id/checksum/evidence + membership | Included |
| M05 `RAISED_BY` | TicketComplaint→Customer | Exact endpoint types/direction | Như trên | Included |
| M05 `CONCERNS_ORDER` | TicketComplaint→Order | Giữ hướng; traversal có thể reverse | Như trên | Included |
| M05 `MENTIONS` | DocumentMention→Customer | Endpoints tồn tại | Như trên | Included |
| M05 `COREFERS_WITH` | DocumentMention→DocumentMention | Không tự suy ra symmetry | Như trên | Included |
| M05 `MENTIONS_POLICY` | DocumentMention→DocumentMention | Không rewrite target thành Policy | Như trên | Included theo contract |
| M01/M04 document projection | Document | Exact owner ID/version/checksum | Verified evidence + membership | Conditional |
| M06 `ENTITY_MENTION` | Mention projection/link | ACCEPTED + LINKED + exact M05 target + mapping | Full evidence/review + membership | Conditional |
| M06 `RELATIONSHIP_CLAIM` | Existing relation projection/semantic edge | ACCEPTED; valid endpoints; dedupe `upstream_relation` | Artifact/evidence/upstream + membership | Conditional |
| M06 `SEMANTIC_CLAIM` | Claim/fact relation | ACCEPTED + explicit key/schema/binding mapping | Full evidence/confidence + membership | Excluded until mapping |
| M06 metadata/value/assessment | Topic/Policy/Claim projection | Explicit versioned mapping; no text inference | Exact refs/evidence + membership | Excluded until mapping |
| Unknown kind/type/version | None | Không coerce thành `OTHER` | Integrity error | Excluded |

## Domain invariants and functional requirements

- **L3-M03-BR01 — Stable identity and typed edges**: reuse một stable identity per
  `(organization_id, stable_id)`; versions/memberships riêng; giữ relation IDs/types/
  directions; cả hai typed endpoints phải tồn tại trước khi edge eligible.
- **L3-M03-BR02 — Idempotent mutation and current membership**: exact deterministic
  identities under uniqueness; replay tạo zero logical duplicate. Chỉ membership được M04
  command bằng completed receipt mới current; history immutable.
- **L3-M03-BR03 — Accepted semantic projections only**: M06-derived graph object cần
  `ACCEPTED`, full evidence, exact subjects và versioned mapping. Chỉ copy confidence/
  validity nếu public contract thực sự cung cấp; không tự tạo.
- **L3-M03-BR04 — Exact routed input**: chỉ nhận exact `ENTITY_RESOLUTION` hoặc
  `SEMANTIC_ARTIFACTS` route có tenant/scope/manifest/artifact/checksum/verified refs.
  Không đọc latest, chọn head, review hay materialize omission/non-applicable group.
- **L3-M03-BR05 — Allowlisted type/direction**: labels/relations đến từ allowlist gắn
  contract version. Unknown type/version, sai endpoint hoặc đảo hướng fail closed; không
  fallback `OTHER`.
- **L3-M03-BR06 — Version/checksum immutability**: same identity/version/checksum
  idempotent; khác checksum/evidence root là integrity conflict, không overwrite.
- **L3-M03-BR07 — Cross-source deduplication**: M06 relationship có exact
  `upstream_relation` attach lineage/evidence vào M05 relation lineage, không tạo duplicate
  business edge. Không chứng minh được mapping thì conditional hoặc fail.
- **L3-M03-BR08 — Scope-local tombstone/revocation**: removal đổi eligibility membership,
  không xóa shared identity/history. Object current ở scope khác vẫn eligible tại đó.
- **L3-M03-BR09 — Crash-safe bounded materialization**: bounded pages; verify graph commit
  bằng count/root trước M04 acknowledgment; resume/reconcile không mất edge/dangling/false receipt.
- **L3-M03-BR10 — Read isolation and bounds**: enforce tenant/snapshot trên anchors, mọi
  node và hai endpoint edge. Depth ≤3, limit ≤100, deadline và allowlists bắt buộc; cấm
  arbitrary Cypher.
- **L3-M03-BR11 — Safe graph content**: không raw email/phone/full text/raw record/PDF/
  secret/DSN/protected payload/unclassified label/internal store ID.
- **L3-M03-BR12 — Capability independence**: missing/unavailable graph báo structured
  status và không làm M08 publish fail. Receipt M04 không complete nếu graph là required store
  mà chưa verify.

Cross-layer `L3-BR-X01…X11` áp dụng đầy đủ: lifecycle/omission, exact pin, immutable
content, idempotency, receipt-before-current, scope membership, lineage, public-contract-only,
capability independence và không copy raw.

## Acceptance criteria

- **L3-M03-AC01 — Stable identity, typed edge and cross-source path**: **Given** Mongo
  Customer/Order/TicketComplaint và PDF DocumentMention, **when** materialize, **then**
  Customer–Order–TicketComplaint và DocumentMention(PDF)→Customer(Mongo) paths tồn tại,
  stable identity không duplicate, edges giữ hướng/type/evidence.
- **L3-M03-AC02 — Replay/crash idempotency**: **Given** worker chết sau graph commit trước
  receipt, **when** exact retry, **then** duplicate stable/version/edge/membership bằng 0,
  roots/counts khớp uninterrupted run và receipt chỉ complete sau verify.
- **L3-M03-AC03 — Accepted semantic facts and conditional mapping**: **Given**
  rejected/review-required và accepted successor, **when** sync, **then** rejected/pending
  không tạo eligible object; n+1 giữ exact version/evidence/review receipt; Topic/Policy/
  Claim chỉ xuất hiện khi mapping contract đã đóng.
- **L3-M03-AC04 — Endpoint/type validation**: missing endpoint, reversed direction hoặc
  incompatible EntityType bị integrity reject; không dangling current edge.
- **L3-M03-AC05 — Direction-preserving traversal**: đường Customer→Order→TicketComplaint
  có thể traverse inbound `CONCERNS_ORDER`, nhưng response ghi stored direction
  TicketComplaint→Order và không tạo inverse edge.
- **L3-M03-AC06 — Concurrent heads and scope tombstone**: v2 complete trước v1 thì current
  vẫn v2 khi v1 hoàn tất muộn; removed membership chỉ biến mất ở scope bị ảnh hưởng; history/
  scope khác còn.
- **L3-M03-AC07 — M05/M06 deduplication**: M05 relation R và accepted M06 claim có exact
  upstream R tạo một logical relation lineage mang cả hai evidence bindings.
- **L3-M03-AC08 — Unknown mapping/version**: unknown semantic mapping hoặc major version
  trả non-retryable integrity error, không tạo `OTHER`, current không đổi.
- **L3-M03-AC09 — Mid-page recovery/reconcile**: crash sau subset nodes/edges rồi resume
  cho final counts/root bằng uninterrupted output, không skip edge; ack sau verified commit.
- **L3-M03-AC10 — Checksum/evidence conflict**: same identity/version khác checksum/root
  fail integrity, original unchanged, không visibility transition.
- **L3-M03-AC11 — Graph unavailable**: missing config/outage/quota trả
  `NOT_CONFIGURED` hoặc `GRAPH_UNAVAILABLE` đúng retryability; bounded retry; M08 độc lập.
- **L3-M03-AC12 — Bounded snapshot read**: valid current/pin trả only same-snapshot
  eligible objects theo deterministic order/cursor với IDs/versions/membership/evidence/
  directions; unreceipted/revoked absent.
- **L3-M03-AC13 — Cross-tenant denial**: org A query không nhận node/edge/path endpoint
  của org B dù stable_id string giống nhau.
- **L3-M03-AC14 — Visibility lag safety**: M04 head CAS xong nhưng graph chưa apply thì
  CURRENT trả not-ready/lag, không partial new data hoặc mismatched old head.

## Error outcomes and retry policy

| Outcome | Retryable | Required effect |
| --- | --- | --- |
| `L3-M03-NOT-CONFIGURED` | No until config changes | No graph operation; L2 unaffected |
| `L3-M03-GRAPH-UNAVAILABLE` | Yes, bounded+jitter | No fake receipt/current; preserve checkpoint |
| `L3-M03-INTEGRITY-CONFLICT` | No | No overwrite/current change |
| `L3-M03-TENANT-MISMATCH` | No | Deny with sanitized audit identity |
| `L3-M03-REFERENCE-GAP` / `EVIDENCE-GAP` | No until new exact version | No eligible object |
| `L3-M03-ENDPOINT-MISSING` / `TYPE-DIRECTION-MISMATCH` | No | No dangling edge |
| `L3-M03-MAPPING-UNKNOWN` / `SCHEMA-UNSUPPORTED` | No | No fallback/guess |
| `L3-M03-CHECKSUM-MISMATCH` | No | Immutable original remains |
| `L3-M03-VISIBILITY-CONFLICT` / `HEAD-REGRESSION` | No; reconcile | Current unchanged |
| `L3-M03-VISIBILITY-LAG` | Yes within deadline | Not-ready; never mixed snapshot |
| `L3-M03-CURSOR-INVALID` / `QUERY-BOUNDS-INVALID` | No | No query execution |
| `L3-M03-FORBIDDEN` | No | No existence/data leakage |

Unknown store errors may retry only a bounded number of times. Logs contain safe codes,
correlation and exact IDs/checksums, never payload/PII/secret.

## Non-functional requirements

- **L3-M03-NFR01**: replay/resume yields zero logical duplicates and identical roots/counts.
- **L3-M03-NFR02**: path depth≤3 p95 target ≤500 ms trên graph thật; report cold/warm,
  repeats, counts, manifest/root, network, driver/server versions và hardware.
- **L3-M03-NFR03**: 100% current graph objects retain artifact, membership và required
  evidence/source pointers; omissions counted separately.
- **L3-M03-NFR04**: cross-tenant/revoked/unreceipted/PII/protected/arbitrary-query negative
  tests expose zero unauthorized object.
- **L3-M03-NFR05**: bounded page/depth/result/time; không unbounded manifest property list
  hay infinite retry.
- **L3-M03-NFR06**: crash ở page/object/receipt/visibility boundaries converges without
  graph loss hoặc false current.
- **L3-M03-NFR07**: graph absence/outage observable; không fail L2 publication hoặc được
  che thành CP05 PASS.

## Dependencies and assumptions

- **CP00**: live Neo4j evidence về connectivity, uniqueness/index capabilities, quota,
  versions và safe credentials trước physical plan.
- **CP01**: M05/M06 producer-consumer deltas authorize L3-M03 exact accepted reads.
- **CP02**: M04 registry, reference receipt, checkpoint, completed receipt và monotonic
  head. Thiếu nó thì runtime `WAITING_FOR_L3_M04`.
- **CP03**: M01 stable projections đủ ổn định cho public ID/evidence cross-check; code
  presence không có nghĩa CP03 PASS.
- **CP05**: M03 gate của spec này.
- **CP06**: E2E lineage/L5/rebuild consume CP05; không thuộc ownership M03.

Assumptions: M04 route only M08 published accepted applicable entries; M05 owns graph
identity/relation; M06 owns disposition/evidence/confidence; manifest `PARTIAL` có thể nhận
receipt `COMPLETED` cho đúng published entries; historical read cần authorized explicit pin.

## Measurable success criteria

- **SC-01**: expected M05 stable/version/typed-relation counts và canonical roots khớp graph,
  unexplained discrepancy bằng 0.
- **SC-02**: hai required cross-source paths có 100% required evidence và zero duplicate.
- **SC-03**: replay/crash/resume thay đổi logical counts bằng 0 và roots identical.
- **SC-04**: rejected/review-required/omitted/unknown-mapping object count bằng 0.
- **SC-05**: v1→v2, late completion và scope tombstone pass 100% race cases; no head regression.
- **SC-06**: cross-tenant/revoked/unreceipted cases expose zero object/path.
- **SC-07**: 100% current objects resolve artifact/checksum/membership/evidence.
- **SC-08**: CP05 reports actual p95 against 500 ms; unmet target remains quantified failure.
- **SC-09**: CP05 evidence names immutable commit, graph environment/capabilities, manifest/
  root/counts, tests và blockers.

## As-built vs required changes

| Baseline path/contract | As-built truth | Required change |
| --- | --- | --- |
| `layer3/materialization.py` | Routes M01/M02 only | Add exact M03 dispatch without changing M01/M02 ownership |
| `layer3/composition.py` | Composes M01/M02; waits M04 | Add capability-gated M03 and explicit statuses |
| `layer3/knowledge_graph/**` | Absent | Create owning module/contracts/ports/adapters/tests; no fifth module |
| M05 `public/v2/reader.py` | Consumer excludes M03; exact lookup exists | Add L3-M03 + producer/consumer regression tests |
| M05 common/domain relations | Four entities/six relations; MENTIONS_POLICY→DocumentMention | Preserve exact allowlist/direction; no Product/Policy rewrite |
| M06 `public/v1/batches.py` | Consumer excludes M03; guard names M01 | Add M03 and accepted-only guard/tests |
| M06 `public/v1/artifacts.py` | Six kinds; no TOPIC/POLICY; optional upstream relation | Mapping contract or explicit exclusion; dedupe upstream relation |
| M08 `public/v2/manifests.py` | Only M04 consumer | Preserve ownership; M03 receives M04 route only |
| M01 public V1 | DRAFT entity/relation/fact incl. DOCUMENT | Add only necessary public exact query evidence; no private DB |
| Layer 3 registry/checkpoints | M01/M02 DRAFT; CP00/02/03/04 blocked; no CP05 | Register M03 DRAFT and CP05 BLOCKED until real evidence |

## Requirement-to-acceptance-to-test traceability

| Requirement | Acceptance | Minimum test/evidence | Gate |
| --- | --- | --- | --- |
| BR01, BR05 | AC01, AC04, AC05 | M05 type/direction matrix, endpoints, two paths | CP05 |
| BR02, BR06 | AC02, AC10 | Replay, checksum conflict, unique identities/count/root | CP05 |
| BR03, BR07 | AC03, AC07, AC08 | Accepted-only, successor, dedupe, unknown mapping | CP05 |
| BR04 | AC03, AC08, AC10 | Exact route; omission/non-applicable/revoked rejection | CP05 |
| BR08 | AC06, AC12, AC14 | Race, scope tombstone, revoke/current/history/lag | CP05 |
| BR09 | AC02, AC09 | Crash after commit/mid-page/before receipt | CP05 |
| BR10 | AC12, AC13, AC14 | Bounds/cursor/deadline/snapshot/tenant negatives | CP05 |
| BR11 | AC12, AC13 | PII/protected/internal-ID/injection leak scans | CP05 |
| BR12 | AC11 | No-config/down/quota; bounded retry; L2 independence | CP05 |
| L3-BR-X01…X11 | AC01…AC14 | Lifecycle, exact pin, no raw, receipt/current, boundaries | CP05 |
| NFR01…07 | AC02, AC09, AC11…14 | Real integration, benchmark, security, restart | CP05 |

## Acceptance checkpoints

1. **Contract checkpoint**: M04 exact authority and M05/M06 L3-M03 accepted-only deltas
   have machine-verifiable producer/consumer tests; conditional mappings versioned/excluded.
2. **Domain/application checkpoint**: BR01–BR12 và AC01–AC14 pass deterministic suites
   về identity, type/direction, dedupe, membership, races, recovery và read bounds.
3. **Adapter/security checkpoint**: CP00-probed constraints/capabilities, tenant predicates,
   parameterized/allowlisted traversal, safe failures và count/root reconciliation verified
   trên disposable/test Neo4j. Fake chỉ là fast deterministic evidence.
4. **L3-CP05 checkpoint**: CP00/01/02/03 entry dependencies evidenced; two paths, zero
   duplicates, accepted-only, current/history races, security, lineage và p95 reported trên
   exact commit/environment. Missing external dependency keeps CP05 `BLOCKED`.

Spec review chỉ có nghĩa tài liệu sẵn sàng cho `$speckit.plan`; không có nghĩa M03 đã tồn
tại, Neo4j đã probe, contracts promoted hoặc CP05 PASS.

## Open verification facts for plan/clarify

Không còn marker cần làm rõ về scope. Các fact sau phải được đóng bằng evidence:

| Open fact | Current evidence | Closure |
| --- | --- | --- |
| AuraDB constraints/quota/versions | Design document only | CP00 live probe trước physical design |
| L3-M03 authorization M05/M06 | Current literals exclude M03 | Additive/versioned delta + contract tests |
| Document graph identity | M05 no DOCUMENT; M01 DRAFT has one | Exact owner contract hoặc keep excluded |
| Claim/Topic/Policy mapping | No M06 kinds/registry | Versioned mapping hoặc explicit exclusion |
| M05/M06 dedupe root | `upstream_relation` optional | Canonical identity/count/root examples/tests |
| M04 visibility lag | M04 absent; M01/M02 pattern DRAFT | Lock visibility contract + lag tests |
| Real graph size/latency | No M03 evidence | Record manifest, counts, cold/warm p95 |

## ADR alignment

- ADR-L3-001: M03 là một trong đúng bốn modules; composition không phải module thứ năm.
- ADR-L3-002: pull manifest qua M04 + independent receipt; M08 không chờ L3.
- ADR-L3-003: chỉ processed identities/facts/pointers, không raw/sealed copies.
- ADR-L3-006: Neo4j AuraDB Free; live capability probe trước physical design.
- ADR-L3-007: registry/receipt/head/source/lineage authority thuộc M04.
- ADR-L3-008: event/resync/reconcile phải idempotent và có recovery evidence.
- ADR-L3-009: L5 chỉ status/resync; không data browser hoặc arbitrary graph query.
