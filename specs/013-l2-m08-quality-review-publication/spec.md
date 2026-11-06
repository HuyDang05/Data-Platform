# Module Specification: L2-M08 — Quality Validation & Review Workflow

**Tên tiếng Việt**: Module kiểm định chất lượng, điều phối duyệt và phát hành cuối  
**Status**: DRAFT — SPECIFICATION READY, IMPLEMENTATION NOT STARTED  
**Owner**: Layer 2 / L2-M08  
**Boundary**: Quality/evidence/confidence gate, review workflow, owner-effect reconciliation và final publication  
**Date**: 2026-11-06

## Purpose and outcomes

L2-M08 là authority duy nhất của Layer 2 cho kiểm định chất lượng cuối, quản lý review và phát
hành manifest cuối. Module nhận output trung gian đã khóa phiên bản từ M04–M07, chạy rule xác định,
tách machine quality khỏi human adjudication, điều phối quyết định về đúng owner và chỉ công bố
accepted view khi toàn bộ receipt/binding/generation hợp lệ.

`ReviewIntake` hoạt động độc lập final `VALIDATE_QUALITY`: review phát sinh sớm từ M05/M06/M07
phải được tiếp nhận dù producer graph chưa hoàn tất. `PASS` của content gate chỉ cấp quyền compose
desired manifest; nó không đồng nghĩa `PUBLISHED`. M01 chỉ hoàn tất `FINAL_PUBLISH` khi đọc được
final published manifest/completion receipt đúng run, generation, scope và checksum.

### Actors

- `REVIEWER`, `ENTITY_REVIEWER`, `DATA_STEWARD`: xem exact target/evidence trong scope, claim lease,
  ra quyết định hoặc adjudication được phép.
- `OPERATOR`: retry/reconcile/replay theo policy; không mặc nhiên được xem PII hay approve entity.
- `SECURITY_ADMIN`: revoke vì incident bảo mật theo expected head/version.
- M01: điều phối generation, wait set, rework và completion.
- M05/M06/M07: producer và owner duy nhất được áp mutation lên state của chính mình.
- Layer 3 publication bridge và Layer 5: consumer qua public contracts; Layer 5 sở hữu UI.

### User scenarios and independent acceptance

#### US-01 — Gate xác định không che lỗi bắt buộc (P1)

1. **Given** score 9600, producer acceptance hợp lệ, không blocker/pending effect, **when** evaluate,
   **then** gate `PASS` nhưng chưa `PUBLISHED` (`AC01`, `T08-01`).
2. **Given** score 8800 và không blocking fail, **when** evaluate hoặc redeliver requirement ba lần,
   **then** `REVIEW_REQUIRED` và chỉ một task được tạo (`AC02`, `T08-02`).
3. **Given** score 9900 nhưng thiếu evidence bắt buộc, **when** evaluate, **then** `FAIL`, không gọi
   publication (`AC03`, `T08-03`). `ERROR`/unknown denominator không được đổi thành `PASS` hoặc
   `NOT_APPLICABLE` (`T08-19`).

#### US-02 — Review sớm, concurrency và effect tách biệt (P1)

1. **Given** M05 phát review trước M06/final node, **when** intake, **then** task vẫn durable và có
   thể resolve mà không tạo vòng chờ (`T08-15`).
2. **Given** hai reviewer submit cùng task/version, **when** commit đồng thời, **then** đúng một
   decision được accept; request còn lại nhận conflict (`AC05`, `T08-05`).
3. **Given** decision đã accept nhưng owner effect còn `PENDING`, **when** đọc trạng thái, **then**
   API trả đúng `PENDING`; HTTP 202 không được mô tả là applied/published.
4. **Given** owner đã apply nhưng receipt bị mất, **when** reconcile, **then** M08 query owner bằng
   `outcome_id`, không apply lần hai (`T08-17`).

#### US-03 — EDIT/REWORK bất biến và hữu hạn (P1)

1. **Given** EDIT hợp lệ trên allowlisted path kèm evidence, **when** owner apply, **then** tạo
   successor, chạy lại dependency closure và giữ machine result cũ để audit (`AC06`, `T08-06`).
2. **Given** target/task/generation stale, **when** submit, **then** không mutation và trả
   `L2-REVIEW-STALE`; duplicate cùng decision hash vẫn trả durable result cũ (`AC07`, `T08-07`).
3. **Given** root target lineage đã tiêu thụ hai content rework cycles, **when** yêu cầu lần ba,
   **then** không enqueue và chuyển manual escalation/`FAILED_QUALITY` (`AC08`, `T08-08`).

#### US-04 — Final publication có receipt chính xác và phục hồi được (P1)

1. **Given** receipt thiếu/thừa/sai org, ID, version, checksum hoặc size, **when** reconcile,
   **then** manifest không `PUBLISHED` (`AC09`, `T08-09`).
2. **Given** durable storage commit xong nhưng acknowledgement mất, **when** retry cùng
   `publication_key`, **then** receipt cũ được trả và không có logical duplicate (`AC10`, `T08-10`).
3. **Given** publication transaction commit nhưng dispatcher chết, **when** restart, **then** cùng
   `event_id` được redeliver và consumer dedupe (`AC11`, `T08-11`).

#### US-05 — Partial, correction, revoke và audit (P1)

1. **Given** optional `EMBEDDINGS` lỗi và snapshot cho phép partial, **when** publish, **then**
   `completeness=PARTIAL` có omissions đầy đủ; thiếu required curated/entity/policy dependency thì
   không publish (`AC12`, `T08-12`).
2. **Given** correction đã qua gate, **when** receipt mới hoàn tất, **then** head CAS sang manifest
   mới và bản cũ chỉ lúc đó `SUPERSEDED` (`AC13`, `T08-13`).
3. **Given** revoke hợp lệ, **when** commit authoritative state, **then** deny overlay chặn serving
   trước khi consumer ack; propagation vẫn hiển thị pending (`T08-18`).
4. **Given** run được báo thành công, **when** audit, **then** truy được chuỗi source → run/step →
   transformations/claims/review → receipts/manifest (`AC14`, `T08-14`).

## Scope

### In scope

- `ReviewIntake` độc lập final evaluator; `WaitSet` tách `human_blockers`,
  `owner_effect_blockers`, `quality_blockers` và typed reevaluation-ready.
- Registry/bundle `QualityRuleV1`, `QualityRuleResultV1`, `QualityReportV1`, `QR-001..QR-016`,
  formula `QUALITY-1`, applicability, waiver/adjudication và deterministic gate.
- Bounded critic với findings có exact target/rule/evidence và shared budget.
- Review requirement/task/lease/decision/outcome/effect; owner dispatch và receipt reconciliation.
- Accepted-view `ArtifactManifestV1`, V3 final publication receipts, exact set verification,
  partial/correction/supersession/revoke/retention lifecycle.
- Reference-only status/events, management V2 projections và public readers cho M01/L5/owners.

### Out of scope

- Review UI hoặc tài khoản/role assignment; Layer 5 sở hữu giao diện.
- Ghi trực tiếp tables/repositories M05/M06/M07, sửa source/M04 hoặc dùng private imports.
- Vector index/search, retrieval/RAG/chatbot, business refund/order action hoặc Layer 3 serving SLA.
- Force publish, admin override rule `NEVER`, critic tự approve/publish hay chain-of-thought storage.
- Source/connector mới, OCR/native Google Docs/PostgreSQL source reader, graph DB.
- Distributed atomic transaction xuyên SQL/object store/Layer 3.

### MVP và extension boundary

MVP hỗ trợ output từ MongoDB documents và Google Drive PDF text-layer/DOCX/TXT qua các public
boundaries hiện có, với development bridge và production-like durable bridge được phân biệt rõ.
Layer 3 service thật, full load/chaos/SLO, OCR và retrieval readiness là gate/deferred owner riêng;
không được trình bày như đã nghiệm thu M08.

## Public contracts

| Contract | Producer | Consumers | Version / maturity | Compatibility |
| --- | --- | --- | --- | --- |
| `ReviewRequirementV1` | M05/M06/M07 | M08 | EXISTING CANDIDATE v1 + REQUIRED DELTA | Giữ V1 wire; version mới nếu thêm shape bắt buộc |
| `ReviewTaskV1`, lease/read projections | M08 | L5 | PROPOSED v1 / management v2 | Không phá management v1 |
| `ReviewDecisionV1` | L5/trusted gateway | M08 | PROPOSED v1 | Strict body, server-bound principal |
| `ReviewOutcomeV1` | M08 | M05/M06/M07 | EXISTING CANDIDATE v1 + REQUIRED DELTA | Owner-specific validation, no private call |
| `AppliedReviewReceiptV1` | M05/M06/M07 | M08/M01 | EXISTING CANDIDATE v1 + REQUIRED DELTA | Exact target/generation/outcome binding |
| `QualityRuleV1`, `QualityRuleResultV1`, `QualityReportV1` | M08 | M01/L5/publication | PROPOSED v1 | Immutable version/checksum; paged refs |
| `RuleAdjudicationV1`, `WaitSetV1` | M08 | M01/L5 | PROPOSED v1 | Machine result retained; typed blockers |
| `ArtifactManifestV1` / lifecycle events | M08 | M01/L3/L5 | PROPOSED v1 | Immutable versions, current head by CAS |
| `FinalPublicationCommitRequestV3`, `ArtifactReceiptV3`, `BatchCommitReceiptV3` | M08 / bridge | M08/M01/L5 | REQUIRED DELTA v3 | V2 staging/ack remains intermediate |
| Management `/api/management/v2/layer2` projections | L5 gateway | L5 UI/operators | REQUIRED DELTA v2 | V1 remains `INTERMEDIATE_ONLY` |

Không contract nào được promote `PUBLISHED` bởi specification này. Chi tiết locked shape nằm ở
[planning-constraints.md](planning-constraints.md).

## Domain invariants

### Functional requirements D1

- **L2-M08-BR01**: Rule registry SHALL khóa `rule_id/version/checksum`, target, severity, blocking,
  applicability, waiver, expected evidence và remediation; snapshot không resolve latest khi retry.
- **L2-M08-BR02**: Baseline SHALL đánh giá schema, completeness, validity, uniqueness, referential
  integrity, consistency, timeliness, evidence, lineage, confidence và policy theo target group.
- **L2-M08-BR03**: Deterministic rule SHALL trả `PASS/WARN/FAIL/NOT_APPLICABLE/ERROR` với exact
  target/rule/evidence; exception kỹ thuật không được ghi `PASS`.
- **L2-M08-BR04**: Machine confidence, machine quality và adjudicated effective quality SHALL tách
  biệt; critic self-score không là calibrated/final confidence.
- **L2-M08-BR05**: Gate SHALL dùng basis points: unwaivable blocking fail thắng mọi score;
  `<8000=FAIL`, `8000..9499` hoặc pending mandatory review=`REVIEW_REQUIRED`, `>=9500` chỉ `PASS`
  khi producer acceptance/prerequisites/effects hợp lệ.
- **L2-M08-BR06**: Critic SHALL read-only, bounded, map target/rule/evidence và không tự sửa score,
  approve, rework vô hạn hoặc publish.
- **L2-M08-BR07**: Review task SHALL bind exact target/version/generation, issue set, protected
  evidence, allowed actions, role/scope, due policy và idempotency.
- **L2-M08-BR08**: Claim/lease SHALL dùng authenticated role/scope, server clock, CAS/task version;
  lease 15 phút, `due_at` 72 giờ; expiry/cancel/stale không auto-approve.
- **L2-M08-BR09**: `APPROVE/EDIT/REJECT/REWORK` SHALL có reason; EDIT chỉ patch allowlisted paths,
  validate complete successor/evidence và không sửa identity/org/source/ACL/checksum/provenance/
  confidence. M05 dùng typed owner command.
- **L2-M08-BR10**: Duplicate cùng decision ID/hash SHALL trả kết quả cũ sau auth và trước stale
  check; cùng ID khác hash conflict; stale target/task/generation không mutation.
- **L2-M08-BR11**: Decision SHALL tạo immutable owner successor/rejection/rework outcome; owner
  áp qua public contract, M08 không viết owner state; decision terminal tách effect state.
- **L2-M08-BR12**: Root target lineage SHALL tối đa hai content rework cycles; EDIT đổi business
  content tính một cycle, APPROVE không đổi content không tính; policy/model/context đổi cần replay.
- **L2-M08-BR13**: Desired manifest SHALL mô tả deterministic groups/entries/omissions/scope/head,
  exact quality/review/lineage/access refs và required/optional/applicability.
- **L2-M08-BR14**: V3 commit SHALL dùng stable `publication_key`; chỉ exact durable receipt set khớp
  IDs/versions/checksums/sizes/org/key mới cho phép publish.
- **L2-M08-BR15**: Publication transaction SHALL CAS generation/head/cancel, persist manifest,
  receipts, audit, outbox và completion atomically trong operational DB; external I/O ở ngoài.
- **L2-M08-BR16**: Partial mặc định tắt; chỉ omit optional snapshot-declared group/item với reason,
  count/ref và dependency closure hợp lệ; required curated/entity/policy không được omit.
- **L2-M08-BR17**: Correction SHALL tạo successor/receipt mới; predecessor chỉ superseded sau publish
  thành công. Revoke SHALL có role/reason/incident/expected version, deny overlay và lifecycle event.
- **L2-M08-BR18**: Completion SHALL cung cấp quality/review/counts/omissions/quarantine/receipt/
  manifest/lineage summary; không run nào `SUCCEEDED` thiếu final publication evidence.

### Quality rule và scoring invariants

- `QR-001..QR-016` là minimum bundle: `SCHEMA_VALID`, `INPUT_BINDING`, `EVIDENCE_RESOLVABLE`,
  `SUPPORT_AND_CONDITIONS`, `ENTITY_REFERENTIAL_INTEGRITY`, `TEMPORAL_POLICY`, `ACL_AND_PII`,
  `CHUNK_COVERAGE`, `VECTOR_INTEGRITY`, `LINEAGE_COMPLETE`, `UNIQUE_EFFECTS`,
  `REQUIRED_COMPLETENESS`, `CONFIDENCE_ACCEPTANCE`, `TIMELINESS_AND_VALUES`,
  `REVIEW_EFFECTS_COMPLETE`, `MANIFEST_RECEIPTS`.
- `QUALITY-1` dimension weights là completeness 15, validity/schema 15, consistency/referential 15,
  uniqueness 5, timeliness 5, evidence/support 25, lineage 10, policy/confidence 10.
- Applicable denominator loại `NOT_APPLICABLE` chỉ khi có proof. Required group rỗng, rejected
  candidate, omitted data, `ERROR` hay unknown denominator không được loại để tăng score.
- Final content score là `MIN` của scores mọi included groups; per-item hard gates chạy độc lập.
  `QR-016` chạy ở receipt-validation phase và không bị nhét vào weighted content score trước commit.
- Authorized adjudication chỉ áp rule `AUTHORIZED_REVIEW`, bind exact target/rule/result/evidence/
  actor/scope/expiry. Machine score cũ bất biến; `NEVER` không có admin shortcut.

### Review, wait set và publication invariants

- Review intake không phụ thuộc final node. `reevaluation-ready` chỉ mở đúng dependency closure để
  evaluator chạy; nó không resolve quality blocker hoặc cho publish.
- Accepted decision chưa là applied effect. `PENDING/APPLIED/FAILED` được lưu và hiển thị riêng;
  failed/stale owner receipt không resolve wait set.
- Events/status truyền bounded immutable refs/checksums, không body/vector/PII/secret. Broker là
  at-least-once; exactly-once chỉ ở logical effect qua inbox/uniqueness/CAS.
- Publication visibility dựa authoritative `PUBLISHED` manifest binding; durable intermediate object
  không tự trở thành serving data. Layer 2 `PUBLISHED` khác Layer 3 index/search ready.
- Output ACL không rộng hơn input, sensitivity không giảm, current revocation được kiểm tại reader.
  Protected candidate/rejected/conflict audit không lộ như verified serving facts.

## State transitions

| Aggregate | From | Trigger / guards | To | Durable effect |
| --- | --- | --- | --- | --- |
| Quality evaluation | `EVALUATING` | rules complete, denominator valid | `PASS/REVIEW_REQUIRED/FAIL` | immutable results/report |
| Quality evaluation | `EVALUATING` | technical error/dependency unknown | `TECHNICAL_ERROR` | recovery/dependency outcome; no publish |
| Review task | `OPEN` | authorized claim + expected version | `CLAIMED` | 15m lease, task version++ |
| Review task | `CLAIMED` | renew/release/expiry before due | `CLAIMED/OPEN` | CAS lease mutation |
| Review task | `OPEN/CLAIMED` | due/cancel/target superseded | `EXPIRED/CANCELLED/STALE` | terminal audit, no approval |
| Review task | `CLAIMED` | valid decision transaction | terminal action state | decision + outbox; effect `PENDING` |
| Owner effect | `PENDING` | exact receipt | `APPLIED` | successor/rejection ref; reevaluation-ready |
| Owner effect | `PENDING` | owner stale/conflict/terminal reject | `FAILED` | escalation/follow-up; blocker remains |
| Wait set | `OPEN` | all blocker classes closed | `RESOLVED` | versioned event to M01 |
| Manifest | `DRAFT` | deterministic desired frozen | `COMMITTING` | intent + stable publication key |
| Manifest | `COMMITTING` | exact receipt equality + CAS | `PUBLISHED` | head/audit/outbox/completion |
| Manifest | `COMMITTING` | integrity mismatch | `FAILED_COMMIT` | quarantine; no blind retry |
| Manifest | `PUBLISHED` | successor published/head CAS | `SUPERSEDED` | history retained |
| Manifest | `PUBLISHED` | authorized incident revoke | `REVOKED` | deny overlay + lifecycle outbox |

Forbidden: score masking required failure; `ERROR→PASS/NOT_APPLICABLE`; stale/cancelled approval;
effect `PENDING→APPLIED` without owner receipt; third content rework; retry against latest snapshot;
in-place published edit; V2 acknowledgement masquerading V3 receipt; missing/extra receipt publish;
serving staging object; revoke fallback to possibly affected predecessor.

Retry resumes same exact bindings and semantic keys. Timeout after durable commit queries the same
`publication_key`. Cancel/publish races use generation/fence/head CAS: cancel-first aborts publish;
publish-first returns already-published conflict and requires revoke for withdrawal.

## Use cases and ports

- Use cases: `IntakeReviewRequirement`, `EvaluateArtifactSet`, `VerifyCriticFindings`,
  `ClaimReviewTask`, `RenewReviewLease`, `SubmitReviewDecision`, `DispatchOwnerOutcome`,
  `ReconcileOwnerEffect`, `ReevaluateSuccessor`, `ComposeManifest`, `CommitManifest`,
  `ReconcilePublication`, `ApplyManifestLifecycle`, `ReadAuditChain`.
- Input ports: exact producer batch/readers, rule/profile/policy resolver, M01 snapshot/generation/
  fence, identity/access/current-revocation, owner receipt reader, clock/ID.
- Output ports: owner outcome dispatch/query, M01 wait/rework/completion, V3 publication bridge,
  manifest/quality/review public readers, audit/outbox, Layer 5 projections.
- Critic/model/provider adapter không đi vào domain/application và không là authority.

## Data ownership

M08 sở hữu evaluation sessions, immutable rule results/reports, review requirements/tasks/leases/
decisions/adjudications, outcome effects, wait sets, publication intents, manifests/heads/receipts,
lifecycle commands, audit/inbox/outbox trong namespace `m08_`. Mutable task/head/current state dùng
CAS; decisions/results/manifests đã phát hành bất biến.

M08 không sở hữu producer payload, entity membership, semantic claim, chunk/vector hoặc Layer 3
index. Owner module duy nhất được tạo successor của artifact nó sở hữu. Pending review, published
manifest/citation, audit và legal hold là retention pins; cleanup chỉ xử lý orphan/staging hết hạn
sau public reachability check và phải có dry-run/audit. Legal erasure dùng tombstone/redaction
lifecycle có audit, không âm thầm phá historical binding.

## Security and failure model

- Principal/org/roles lấy từ trusted auth; browser headers không là authority. Cross-tenant ID trả
  404; cùng tenant thiếu role trả 403. Lease/decision/adjudication kiểm tenant, role và data scope.
- POST mutation yêu cầu idempotency + expected version; strict body/unknown field 422; safe Problem
  Details có stable code/retryable/incident/field errors, không stack/raw payload.
- Technical retryable errors được bounded retry; missing configuration/capability trả dependency
  action rõ và fail closed; integrity mismatch quarantine, không retry như lỗi mạng.
- Critic findings sai target/rule/evidence/checksum bị discard. Finding có ref hợp lệ nhưng semantic
  chưa xác nhận chỉ là review proposal.
- Secrets, credential URI, document body, unmasked restricted PII và vector không vào log/event/
  status/error. Evidence preview là endpoint/scoped reader riêng.
- Audit và outbox nằm cùng transaction với business change; log/metric không là audit authority.

## Non-functional requirements and measurable success

- 100% published manifests vượt all unwaivable blockers và có exact verified receipt set; orphan
  evidence/lineage published = 0 (`L2-NFR-01/12/13/22`).
- Duplicate task/event/retry tạo 0 duplicate logical effect; committed decision/manifest RPO=0 và
  recovery từ checkpoint trong 5 phút (`NFR-02/03`).
- Status API đạt P95≤500ms, P99≤1000ms ở 100 concurrent trên 8 vCPU/16 GiB; scale 1→4 đạt ≥2.5x
  khi workload độc lập/non-provider-bound (`NFR-06/07`). Đây là future measured gate.
- Negative authorization đạt 100%; zero secret/raw body/unmasked restricted PII trong log/event/
  error; deterministic replay hashes match 100% cùng snapshot (`NFR-10/11/14`).
- Contract compatibility, architecture boundary và requirement/test orphan checks phải pass; port có
  deterministic fake nhưng fake không là evidence model/production readiness (`NFR-15/18/19`).
- Mọi review/publish/revoke có immutable actor/reason/target/time/correlation audit; external context
  tối thiểu và budget bounded (`NFR-16/17/20/21/23`).
- Availability 99.5%, ingestion/parser throughput và full retention operations là shared/owner gates,
  không được tuyên bố đạt chỉ từ M08 spec. Phân loại đủ 24 NFR ở traceability.

## Dependencies, assumptions and deferred items

- M01 phải có typed wait-set/reevaluation-ready, generation/rework/final-completion validation.
- M05/M06/M07 phải nhận `ReviewOutcomeV1`, tạo immutable successor và trả queryable exact receipt.
- Publication shared infrastructure phải bổ sung V3 bridge/receipts/environment kind trong khi giữ
  V2 intermediate semantics. L5 cần management v2 projection; UI vẫn ngoài M08.
- Rule bundle/profile, auth roles/scopes, retention classes, production bridge identity và
  calibration receipts là operator-supplied, versioned configuration. Thiếu/sai thì fail closed.
- Real Layer 3 service, OCR/native Docs, retrieval/index readiness, full load/chaos/SLO và cleanup
  policy approval được defer đến owner/gate riêng.

## Acceptance checkpoints

1. **Contract checkpoint**: strict positive/negative compatibility cho review, quality, wait set,
   owner receipt, manifest và publication V3; V1/V2 legacy giữ nghĩa.
2. **Domain/application checkpoint**: `T08-01..T08-20`, `QR-001..016`, QUALITY-1, concurrency,
   stale, bounded rework, partial/correction/revoke và audit chain đều có deterministic assertions.
3. **Adapter/surface checkpoint**: development receipt adapter, production-like encrypted durable
   bridge và future Layer 3 service báo evidence riêng; M01/owners/L5 chỉ dùng public contracts.
4. **Verification checkpoint**: recovery/crash/outbox, isolation/security, PostgreSQL/object-store
   integration, API performance và NFR evidence gắn exact commit/environment. SPECIFY pass không
   đồng nghĩa implementation/checkpoint/production pass.

## Clarifications

- Không còn quyết định scope/semantics/security cần làm rõ. Các giá trị vận hành chưa được cấp là
  configuration prerequisites fail-closed, không phải quyết định semantics còn thiếu.
