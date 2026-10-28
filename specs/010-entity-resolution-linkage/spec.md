# Module Specification: L2-M05 — Entity Resolution & Record Linkage

**Tên tiếng Việt**: Module phân giải thực thể và liên kết bản ghi  
**Status**: DRAFT  
**Owner**: Layer 2 / L2-M05  
**Boundary**: Tạo candidate, tính feature, quyết định liên kết và phát hành canonical entity snapshot từ output versioned của L2-M04  
**Date**: 2026-10-28

## Purpose and outcomes

L2-M05 xác định những record và document mention nào có thể cùng đại diện cho một Customer,
Order hoặc Ticket/Complaint. Module sở hữu entity schema, candidate generation, blocking, feature
calculation, deterministic scoring, quyết định `AUTO_LINK`/`NEEDS_REVIEW`/`NO_LINK`, canonical
entity snapshot, evidence và explainability.

MVP xử lý customer, order và ticket/complaint đã chuẩn hóa từ MongoDB cùng mention về khách hàng,
đơn hàng, khiếu nại hoặc chính sách trong PDF/DOCX/TXT đã đi qua M03 và M04. Mọi quyết định phải
truy ngược đến input version, candidate version, feature values, evidence, conflict rules và
threshold policy đã dùng. Cùng input bất biến và cùng policy phải tạo cùng candidate, score,
decision và canonical snapshot checksum.

L2-M05 không gán business meaning ngoài entity/link schema đã đăng ký. LLM nếu được phép chỉ có thể
đề xuất candidate hoặc tạo explanation draft; deterministic gate của M05 luôn là thẩm quyền cuối
cùng và phải có thể tạo lại quyết định mà không phụ thuộc LLM.

## User scenarios and testing

### US-01 — Liên kết customer record bằng bằng chứng mạnh (Priority P1)

Data steward cần nhận biết hai customer record có thể cùng một người mà không tạo false merge khi
identifier tin cậy xung đột.

**Acceptance scenarios**

1. **Given** hai record có cùng normalized email hoặc phone và không có hard conflict, **when**
   candidate được đánh giá, **then** decision chứa exact evidence, feature vector, score, threshold
   policy version và reason codes.
2. **Given** hai record có customer identifier tin cậy khác nhau theo cùng namespace, **when** tên
   và địa chỉ giống nhau, **then** hard conflict ngăn `AUTO_LINK`.
3. **Given** chỉ có tên gần giống nhưng không đủ evidence độc lập, **when** scoring hoàn tất,
   **then** module chọn `NEEDS_REVIEW` hoặc `NO_LINK`, không tự merge.

### US-02 — Liên kết order và ticket/complaint đúng loại (Priority P1)

Operations consumer cần nối order, customer và ticket/complaint bằng order number, ticket number,
customer reference và ràng buộc thời gian hợp lệ.

**Acceptance scenarios**

1. **Given** order number chính xác và customer evidence tương thích, **when** order record từ hai
   delivery được so sánh, **then** module có thể link cùng Order mà không tạo entity trùng.
2. **Given** ticket tham chiếu order/customer hợp lệ, **when** relation candidate được đánh giá,
   **then** module phát hành quan hệ typed với evidence và temporal validity.
3. **Given** candidate có entity type không tương thích hoặc quan hệ thời gian bất khả thi, **when**
   gate chạy, **then** candidate không được auto-link dù similarity score cao.

### US-03 — Liên kết document mention với record có cấu trúc (Priority P1)

Reviewer cần biết một mention trong PDF/DOCX/TXT có thể nói về customer, order, complaint hoặc
policy nào và phải truy ngược về citation gốc.

**Acceptance scenarios**

1. **Given** mention có order/ticket number chính xác, **when** candidate được tạo, **then** evidence
   giữ nguyên document version, element identity và citation locator từ M03/M04.
2. **Given** mention chỉ có tên hoặc địa chỉ mơ hồ, **when** candidate set được chấm điểm, **then**
   set bị giới hạn, kết quả không được auto-link nếu thiếu evidence tối thiểu.
3. **Given** mention nói về policy chứ không phải Customer/Order/Ticket, **when** phân loại relation,
   **then** module giữ `DocumentMention` và quan hệ policy-reference hợp lệ, không ép thành entity
   nghiệp vụ khác.

### US-04 — Review quyết định và bảo toàn phiên bản (Priority P1)

Data steward cần approve/reject một candidate cụ thể mà không làm quyết định cũ áp nhầm vào dữ liệu
hoặc feature version mới.

**Acceptance scenarios**

1. **Given** một `NEEDS_REVIEW` candidate version, **when** reviewer approve hoặc reject, **then**
   outcome bị ràng buộc với exact pair, input versions, feature policy và candidate checksum.
2. **Given** record được sửa hoặc candidate được tính lại dưới policy mới, **when** candidate version
   thay đổi, **then** review outcome cũ không tự động áp vào version mới.
3. **Given** prior reviewed rejection còn hiệu lực với exact candidate version, **when** replay cùng
   input/policy xảy ra, **then** module tái sử dụng outcome mà không mở review trùng.

### US-05 — Cập nhật incremental, split và merge minh bạch (Priority P1)

Consumer cần canonical entity thay đổi có lịch sử khi record mới, correction hoặc review làm thay
đổi membership.

**Acceptance scenarios**

1. **Given** record mới, **when** không có candidate đủ evidence, **then** record tạo singleton
   entity snapshot thay vì bị gắn vào entity gần nhất.
2. **Given** corrected record làm mất link evidence, **when** đánh giá lại, **then** module tạo
   successor snapshot và explicit split/review proposal; không cascade im lặng.
3. **Given** approved merge hoặc split, **when** snapshot mới được phát hành, **then** stable entity
   identity, supersession graph, membership changes và source attribution đều truy ngược được.

### US-06 — Đánh giá chất lượng bằng gold fixture (Priority P1)

Product owner cần hiệu chỉnh threshold bằng dữ liệu đã gán nhãn và đo false merge/false split trước
khi mở auto-link.

**Acceptance scenarios**

1. **Given** gold fixture có labeled pairs và entity clusters, **when** policy được đánh giá, **then**
   báo cáo có precision, recall, F1, false-merge rate, false-split rate và pairwise metrics theo
   entity type/source segment.
2. **Given** baseline auto-link/review threshold 0.90/0.70, **when** gold evaluation không đạt gate,
   **then** policy không được promotion chỉ vì dùng baseline.
3. **Given** cùng gold fixture và policy, **when** evaluation chạy lại, **then** metric counts,
   decision matrix và checksum giống hệt nhau.

## Scope

### In scope

- Consume immutable complete `NormalizedRecordV1` và `NormalizedArtifactV1` batches từ L2-M04.
- Entity schema cho `Customer`, `Order`, `TicketComplaint` và `DocumentMention`.
- Typed relation schema và compatibility matrix giữa bốn loại entity.
- Deterministic candidate generation bằng exact identifier, normalized email/phone, order/ticket
  number, name/address similarity, source và temporal constraints.
- Versioned blocking rules, bounded candidate sets, deterministic feature vector và scoring policy.
- `AUTO_LINK`, `NEEDS_REVIEW`, `NO_LINK` với versioned configurable thresholds.
- Hard conflict gate, minimum-evidence rule và trusted-source conflict handling.
- Immutable link decision, evidence/explanation, review binding và decision supersession.
- Versioned canonical entity snapshots, membership, survivorship/source attribution, temporal
  validity, supersession, split/merge proposal và approved transition history.
- Incremental processing, exact replay, idempotent delivery và bounded checkpoint/resume.
- Gold-fixture evaluation cho false merge, false split, precision, recall, F1 và pairwise metrics.

### Out of scope

- Chuẩn hóa raw value, null semantics, document text hoặc citation; L2-M04 sở hữu normalization.
- Semantic enrichment, open-ended relation extraction hoặc business classification; L2-M06 sở hữu.
- Review queue/workflow, reviewer authorization UI hoặc release approval; L2-M08 sở hữu workflow.
- Probabilistic hoặc LLM-only decision có thể bypass deterministic gate.
- Tự tạo identifier, email, phone, order number, ticket number hoặc evidence còn thiếu.
- Unbounded all-pairs comparison, cross-organization candidate hoặc direct upstream table join.
- Silent destructive merge, cascade rewrite lịch sử hoặc xóa entity/source membership cũ.
- Ghi trực tiếp production search, catalog, graph hoặc vector store và định nghĩa Layer 3 schema.
- Promotion CP-L2-03 hoặc production readiness chỉ từ specification/local fixture.

## Public contracts

| Contract | Producer | Consumers | Version | Compatibility |
| --- | --- | --- | --- | --- |
| `ProcessingStepCommandV1` (M05 operations) | L2-M01 | L2-M05 | DRAFT v1 | Unsupported major/operation fails closed; references only |
| `NormalizationBatchReferenceV1` / `NormalizationBatchReaderV1` | L2-M04 | L2-M05 | M04 DRAFT v1 | Exact organization/root/policy/completeness binding |
| `EntityResolutionPolicyV1` | L2-M05 | M05 workers/review/evaluation | DRAFT v1 | Immutable thresholds, blocking, feature and conflict versions |
| `EntityCandidateV1` / `CandidateFeatureVectorV1` | L2-M05 | L2-M05/L2-M08 | DRAFT v1 | Candidate identity binds exact member/input/policy versions |
| `EntityLinkDecisionV1` | L2-M05 | L2-M06/L2-M08/audit consumers | DRAFT v1 | Closed decision zones; append-only supersession |
| `CanonicalEntitySnapshotV1` | L2-M05 | L2-M06/L2-M07/L2-M08 | DRAFT v1 | Immutable version; stable entity ID; explicit predecessor |
| `EntityRelationV1` | L2-M05 | L2-M06/L2-M08 | DRAFT v1 | Only registered source/target type pairs and temporal validity |
| `EntityReviewOutcomeBindingV1` | L2-M08 | L2-M05 | DRAFT v1 | Exact candidate/version/checksum binding; no wildcard reuse |
| `EntityResolutionEvaluationV1` | L2-M05 | policy owners/evidence consumers | DRAFT v1 | Gold fixture and policy checksum bound |
| `EntityResolutionCheckpointV1` | L2-M05 | L2-M01 recovery/M05 resume | DRAFT v1 | Immutable predecessor chain and durable decision position |
| `EntityResolutionBatchReferenceV1` / reader | L2-M05 | L2-M01/M06/M08 | DRAFT v1 | Complete terminal batches only |
| `ProcessingStepStatusV1` | L2-M05 | L2-M01 | DRAFT v1 | References/counts/state/reason codes; no source body |

### Entity and relation model

| Source type | Target type | Valid relation examples | Invalid behavior |
| --- | --- | --- | --- |
| Customer | Customer | `SAME_AS` candidate/decision | Link across organizations or hard identifier conflict |
| Order | Order | `SAME_AS` candidate/decision | Merge only because customer names are similar |
| TicketComplaint | TicketComplaint | `SAME_AS` candidate/decision | Merge incompatible trusted ticket numbers |
| Customer | Order | `PLACED` / `BELONGS_TO_CUSTOMER` | Infer owner without customer evidence |
| Customer | TicketComplaint | `SUBJECT_OF` / `RAISED_BY` | Infer complainant from name alone when ambiguous |
| Order | TicketComplaint | `CONCERNED_BY` / `CONCERNS_ORDER` | Link when complaint predates possible order lifecycle |
| DocumentMention | Customer/Order/TicketComplaint | `MENTIONS` / `REFERS_TO` | Drop citation or convert mention into target entity |
| DocumentMention | DocumentMention | `COREFERS_WITH` when policy permits | Cross-document clustering without bounded evidence |
| DocumentMention | Policy reference | `MENTIONS_POLICY` | Force policy mention into Customer/Order/Ticket |

`SAME_AS` applies only between compatible entity types. Cross-type rows create typed relations, not
identity merge. A `DocumentMention` remains independently addressable even after it links to a
canonical entity.

## Domain invariants

### Input, entity and candidate identity

- **L2-M05-BR01**: M05 MUST accept only supported, complete, immutable M04 batch references under
  the exact organization/run/step/root checksum and policy binding. Foreign, partial or mismatched
  input produces zero candidates and zero entity effects.
- **L2-M05-BR02**: M05 MUST consume M04 only through versioned public contracts/readers and MUST
  NOT import M04 internals, query M04 tables or reconstruct private content locations.
- **L2-M05-BR03**: Every source member MUST retain exact normalized output identity/version,
  upstream source attribution, evidence lineage and M03 citation when it originated in a document.
- **L2-M05-BR04**: Entity types are the closed MVP set `Customer`, `Order`, `TicketComplaint` and
  `DocumentMention`. Unknown or incompatible type MUST fail closed or become a review observation;
  it MUST NOT be coerced to the nearest type.
- **L2-M05-BR05**: Candidate identity MUST derive from organization, ordered member identities and
  versions, candidate kind, policy versions and evidence scope. Delivery order, worker, clock and
  storage order MUST NOT alter identity.
- **L2-M05-BR06**: Pair ordering MUST be canonical so `(A,B)` and `(B,A)` cannot create duplicate
  same-entity candidates. Directed cross-type relations MUST preserve declared direction.

### Candidate generation and blocking

- **L2-M05-BR07**: Exact candidate keys MAY include registered customer identifier, normalized
  email/phone, order number and ticket/complaint number with explicit namespace and source trust.
- **L2-M05-BR08**: Similarity candidates MAY use normalized name/address features only under a
  versioned comparison policy that preserves field evidence and missingness.
- **L2-M05-BR09**: Blocking rules MUST be versioned, deterministic and observable. Each candidate
  MUST state which block(s) admitted it and why excluded records were not compared.
- **L2-M05-BR10**: Candidate generation MUST apply organization, entity-type, temporal and source
  constraints before expensive similarity evaluation whenever the policy provides them.
- **L2-M05-BR11**: Candidate set size per input member and per block MUST be bounded by policy.
  Truncation MUST be deterministic and emit a safe observation; unbounded all-pairs behavior is
  forbidden.
- **L2-M05-BR12**: A record with no admissible candidate MUST remain a singleton or unlinked
  mention. Absence of candidates MUST NOT trigger nearest-neighbor auto-link.
- **L2-M05-BR13**: LLM-assisted candidate suggestions, if enabled, MUST be marked as untrusted
  proposals, remain within the same bounds and pass all deterministic feature/conflict gates.

### Features, score and decision zones

- **L2-M05-BR14**: Feature definitions, normalization, missing-value behavior, weights and score
  aggregation MUST be immutable and versioned in `EntityResolutionPolicyV1`.
- **L2-M05-BR15**: Every calculated feature MUST retain name/version, typed value, availability,
  evidence references and contribution. Missing feature evidence MUST NOT be represented as a
  positive match.
- **L2-M05-BR16**: Scoring MUST be deterministic, bounded and reproducible from the recorded feature
  vector and policy without network, runtime locale, wall clock or LLM output.
- **L2-M05-BR17**: Decision zones are closed: score at or above auto-link threshold may be
  `AUTO_LINK`; score at or above review threshold but below auto-link is `NEEDS_REVIEW`; lower score
  is `NO_LINK`, subject to conflict and minimum-evidence gates.
- **L2-M05-BR18**: Thresholds MUST be configurable and versioned by entity/candidate type. `0.90`
  auto-link and `0.70` review are documentation baselines only and MUST be calibrated and approved
  against a versioned gold dataset before auto-link activation.
- **L2-M05-BR19**: A score above threshold is necessary but not sufficient for auto-link. Hard
  conflicts, insufficient evidence or prior exact-version rejection MUST override it.
- **L2-M05-BR20**: Every decision MUST record score, decision zone, applicable thresholds,
  threshold/policy version, feature vector checksum, conflict outcomes, evidence root and stable
  reason codes.

### Conflict and evidence rules

- **L2-M05-BR21**: Different trusted identifiers in the same registered namespace are a hard
  conflict unless a versioned source-correction or identifier-reuse rule explicitly applies.
- **L2-M05-BR22**: Incompatible entity types MUST never receive `SAME_AS`; valid cross-type matches
  create a typed relation candidate instead.
- **L2-M05-BR23**: Impossible temporal relations MUST block auto-link and relation publication,
  including lifecycle orderings that violate registered entity validity rules.
- **L2-M05-BR24**: Conflicting values from equally or more trusted sources MUST block auto-link or
  require review according to an explicit conflict policy; similarity cannot silently override it.
- **L2-M05-BR25**: Missing, unknown, invalid, redacted or non-comparable M04 fields remain distinct
  and MUST NOT be treated as equality, inequality or fabricated agreement.
- **L2-M05-BR26**: Minimum evidence MUST be declared by candidate type. Name-only, address-only or
  LLM-only evidence MUST NOT auto-link in the MVP.
- **L2-M05-BR27**: Explanation MUST distinguish supporting, opposing, missing and conflict evidence.
  It MUST NOT claim causality, certainty or identity beyond the deterministic decision.

### Canonical entity and survivorship

- **L2-M05-BR28**: A canonical entity has a stable organization-bound entity ID and immutable,
  monotonic snapshot versions. A new decision creates a successor snapshot; history is never
  overwritten.
- **L2-M05-BR29**: Membership MUST name exact source member/version, admitting decision and temporal
  validity. One member version MUST NOT belong to incompatible active same-entity clusters.
- **L2-M05-BR30**: Survivorship MUST be field-specific, versioned and deterministic. Each canonical
  attribute MUST identify contributing source values, selected value, source trust, validity and
  rule; no value may be invented.
- **L2-M05-BR31**: Source attribution and conflicting alternatives MUST remain accessible even when
  one value survives into the snapshot. Survivorship MUST NOT delete losing evidence.
- **L2-M05-BR32**: Entity relations MUST carry relation type, source/target snapshot identity,
  evidence, decision, valid-from/to and supersession when changed.
- **L2-M05-BR33**: Merge and split MUST be explicit versioned transitions with affected entities,
  membership delta, initiating decision/review and successor identities. Silent cascading changes
  are forbidden.
- **L2-M05-BR34**: A prior reviewed decision may influence only the exact candidate/member/policy
  version it names. New input, feature, blocking, threshold or conflict versions require a new
  candidate decision unless an explicit compatibility rule is approved.

### Incremental behavior, replay and evaluation

- **L2-M05-BR35**: A new record/mention MUST be evaluated only against bounded eligible candidates;
  unaffected entity snapshots MUST not be rewritten.
- **L2-M05-BR36**: A corrected or superseded input MUST create a new member version and reevaluation
  impact set. It MUST NOT mutate prior candidate, decision or entity snapshots.
- **L2-M05-BR37**: Rejected review outcomes MUST suppress only the exact candidate version and MUST
  be retained as negative evidence for audit; they MUST NOT become global pair blacklists.
- **L2-M05-BR38**: Replay with identical inputs/policies/review bindings MUST reuse the same semantic
  effects. Replay under changed policy creates append-only decisions/snapshots linked to predecessors.
- **L2-M05-BR39**: Incremental merge/split or correction MUST publish an explicit impact summary;
  consumers MUST NOT observe a partially updated cluster as a complete snapshot.
- **L2-M05-BR40**: Gold evaluation MUST bind labeled pair/cluster fixture version, population scope,
  policy/checksums and evaluation rules. Reports MUST distinguish training/calibration data from
  held-out acceptance data.
- **L2-M05-BR41**: Evaluation MUST report true/false positive/negative pair counts, precision,
  recall, F1, false-merge rate, false-split rate and pairwise metrics overall and by registered
  entity type/source segment when sample size permits.
- **L2-M05-BR42**: Auto-link policy MUST NOT be promoted unless named quality gates on held-out gold
  data pass and sample/label limitations are recorded. Baseline thresholds alone are not evidence.
- **L2-M05-BR43**: Candidate, feature, decision, review binding, canonical snapshot, relation,
  evaluation and checkpoint histories MUST be append-only and checksum-bound.
- **L2-M05-BR44**: M05 MUST NOT call an LLM as the deciding gate, assign open-ended business
  semantics, mutate M04 evidence, write L2-M08 review state or publish directly to production Layer 3.

## Use cases and ports

### Use cases

- Consume and validate M05 step commands and immutable M04 batch references.
- Generate bounded candidates through versioned blocks and exact/similarity evidence.
- Calculate deterministic feature vectors, conflicts and decision scores.
- Apply reviewed outcomes bound to exact candidate versions.
- Create or supersede canonical entity snapshots and typed relations.
- Propose and apply explicit approved merge/split transitions.
- Reevaluate corrected/new member versions without rewriting unaffected history.
- Resume from durable checkpoints and deduplicate command/replay effects.
- Evaluate policy versions against calibration and held-out gold fixtures.
- Serve complete resolution batches and safe reference-only M01 status.

### Required ports

- Public L2-M04 normalization batch reader.
- M05-owned immutable policy and threshold assignment reader.
- Candidate blocking/index lookup and bounded similarity feature ports.
- Command receipt, semantic dedupe, candidate, feature, conflict and decision persistence ports.
- Canonical entity snapshot, membership, relation and supersession persistence ports.
- Public L2-M08 reviewed-outcome reader bound to candidate versions.
- Gold fixture and evaluation result ports.
- Checkpoint, impact-set, outbox/status, clock, deadline and bounded-work ports.
- Complete-only M05 output reader for downstream consumers.

Domain/application logic MUST have no M04 internal, database SDK, LLM decision, transport or
production Layer 3 dependency. Optional LLM proposal/explanation capability remains behind an
untrusted assist port and cannot satisfy deterministic decision evidence.

## Data ownership

- **EntityResolutionPolicyV1**: immutable blocking, feature, weights, conflict, minimum-evidence,
  threshold, survivorship, relation and compatibility rules.
- **EntityMemberVersion**: immutable reference to exact M04 record/mention output and provenance.
- **EntityCandidateV1**: canonical member pair/set, blocks, candidate version and evidence scope.
- **CandidateFeatureVectorV1**: deterministic typed features, contributions and evidence root.
- **EntityLinkDecisionV1**: decision zone, score, thresholds, conflicts, explanation and supersession.
- **CanonicalEntitySnapshotV1**: stable entity ID, version, member set, canonical attributes,
  source attribution, temporal validity and predecessor.
- **EntityRelationV1**: typed source/target snapshot relation with validity and evidence.
- **EntityReviewOutcomeBindingV1**: consumed exact-version approval/rejection reference owned by M08.
- **EntityTransition**: explicit merge/split proposal or approved transition with membership delta.
- **EntityResolutionEvaluationV1**: gold fixture identity, metrics, segment results and policy gate.
- **EntityResolutionCheckpointV1**: durable candidate/member/impact position and predecessor chain.
- **EntityResolutionBatchReceipt/ReferenceV1**: complete decision/snapshot counts and checksum root.

Only L2-M05 writes its policy assignments, candidates, features, decisions, entity snapshots,
relations, transitions, evaluation receipts and checkpoints. M05 stores only references to M04
evidence and M08 review outcomes; it does not write their state. Retention preserves all versions
needed for audit, replay, split/merge reconstruction and metric reproduction.

## Security and failure model

| Failure | Classification | Required outcome |
| --- | --- | --- |
| Wrong organization/input/root/policy binding | Security / non-retryable | Zero candidate/entity output; non-disclosing reason |
| Partial or unsupported M04 input | Integrity / non-retryable | No successful batch or canonical snapshot |
| Candidate bound exceeded | Safety / reviewable | Deterministic truncation, observation and no unsafe auto-link |
| Hard identifier/type/temporal/trusted-source conflict | Decision gate | Block auto-link; retain opposing evidence |
| Insufficient or missing evidence | Decision gate | Review/no-link; never fabricate agreement |
| Stale review outcome | Integrity / non-retryable binding | Do not apply; request current-version review if needed |
| Policy changes during run | Configuration / quarantined | Finish immutable snapshot or require explicit successor run |
| Crash, timeout or lost acknowledgement | Recoverable | Resume durable checkpoint; no duplicate decision/snapshot |
| LLM unavailable or returns unsafe proposal | Optional assist failure | Deterministic pipeline continues without accepting proposal |
| Raw/sensitive body in logs/status/errors | Security incident | Exclude body; retain only safe identity/count/reason references |

- **L2-M05-NFR01**: Every command, input, candidate, decision, review binding, snapshot, relation,
  evaluation, checkpoint and read MUST be organization-bound. Cross-organization comparison is
  forbidden and fails without revealing foreign existence.
- **L2-M05-NFR02**: Names, addresses, emails, phones, identifiers, document text and LLM prompts or
  responses MUST NOT appear in logs, metrics, audit summaries, M01 messages, exception text or
  operational diagnostics; safe checksums/counts/reason codes only.
- **L2-M05-NFR03**: Feature, score, candidate, decision, entity and metric identities MUST be
  deterministic under a registered canonicalization version and independent of worker, host locale,
  timezone, concurrency and delivery order.
- **L2-M05-NFR04**: Candidate counts per member/block, feature count/size, entity membership,
  reevaluation impact set, explanation size, retries, memory and processing time MUST be bounded by
  immutable policy.
- **L2-M05-NFR05**: Commands, candidates, decisions, transitions, snapshots, evaluations and
  checkpoints MUST be idempotent across duplicate delivery, replay, crash and lost acknowledgement.
- **L2-M05-NFR06**: Decision, canonical snapshot, relation, impact summary, checkpoint and status
  MUST commit atomically or through a recoverably ordered protocol; incomplete clusters are never
  exposed as complete.
- **L2-M05-NFR07**: Decision evidence MUST retain contract/policy/feature/threshold versions,
  actor/module, time, correlation/causation, run/step/fence, input and output checksums.
- **L2-M05-NFR08**: At least 99% of bounded candidates in the acceptance corpus MUST receive a
  deterministic decision or correctly classified review/non-success outcome within the M01
  deadline, excluding unavailable upstream service beyond its timeout.
- **L2-M05-NFR09**: Contract drift tests MUST cover M01 command/status, M04 reader, all M05 public
  outputs and M08 review binding; unknown major, entity type, relation or decision zone fails closed.
- **L2-M05-NFR10**: Domain/application invariants and evaluation metrics MUST be reproducible with
  deterministic MongoDB/document-derived fixtures; local evidence is not live acceptance.
- **L2-M05-NFR11**: Explanations exposed outside M05 MUST use stable reason codes and bounded safe
  summaries. LLM-generated prose is advisory, labeled and never the sole audit evidence.
- **L2-M05-NFR12**: No skip, xfail, synthetic-only result or baseline threshold may be counted as
  auto-link quality acceptance or CP-L2-03 completion.

## Acceptance criteria

- **L2-M05-AC01**: The same immutable M04 inputs and M05 policy processed 100 times yield one
  semantic set of candidates, decisions, entity snapshots, relations and identical checksums.
- **L2-M05-AC02**: Every decision exposes feature/evidence references, score, conflict outcomes,
  threshold values and threshold/policy version; zero decision lacks explainability provenance.
- **L2-M05-AC03**: Exact identifier, normalized email/phone, order number and ticket number fixtures
  generate expected candidates only within organization/type/source/temporal bounds.
- **L2-M05-AC04**: Name/address similarity fixtures produce deterministic feature values and bounded
  candidate ordering; missing fields are never scored as positive agreement.
- **L2-M05-AC05**: Every hard identifier, incompatible type, impossible temporal and trusted-source
  conflict fixture produces zero `AUTO_LINK`, including when the raw score exceeds auto threshold.
- **L2-M05-AC06**: Candidate fixtures below minimum evidence create `NEEDS_REVIEW` or `NO_LINK` and
  never merge merely because they are the nearest candidate.
- **L2-M05-AC07**: Configured threshold boundaries at just below, equal to and just above each
  threshold yield the exact closed decision zones after conflict/minimum-evidence gates.
- **L2-M05-AC08**: Baseline `0.90/0.70` cannot be activated for auto-link until the named held-out
  gold quality gates pass and an approved immutable policy version exists.
- **L2-M05-AC09**: Review approval/rejection applies only to the exact candidate/member/feature/
  policy checksum it names; a new candidate version never inherits it implicitly.
- **L2-M05-AC10**: Canonical Customer, Order and TicketComplaint snapshots have stable IDs,
  monotonic versions, deterministic membership and field-level survivorship/source attribution.
- **L2-M05-AC11**: DocumentMention links retain M03 citation and M04 transformation lineage and do
  not erase or coerce the mention after linking to a canonical entity.
- **L2-M05-AC12**: Valid Customer–Order, Customer–TicketComplaint and Order–TicketComplaint fixtures
  create typed temporal relations; invalid type/direction/lifecycle fixtures create none.
- **L2-M05-AC13**: A new unmatched record creates a singleton snapshot; an eligible new member
  updates only its bounded impact set and leaves unrelated snapshots byte-identical.
- **L2-M05-AC14**: Corrected input creates new member/candidate/decision versions and an explicit
  impact summary without rewriting historical outputs.
- **L2-M05-AC15**: Approved split/merge creates explicit transition and successor snapshots with
  complete membership deltas; no consumer observes a silent or partial cascade.
- **L2-M05-AC16**: Crash before/after candidate, decision, snapshot, checkpoint or acknowledgement
  recovers the same final effects with zero duplicate active membership or relation.
- **L2-M05-AC17**: Gold evaluation reports exact TP/FP/TN/FN counts, precision, recall, F1,
  false-merge, false-split and pairwise metrics, bound to fixture and policy checksums.
- **L2-M05-AC18**: False-merge and false-split fixtures are measurable overall and by entity type/
  source segment; repeated evaluation produces identical metric values and report checksum.
- **L2-M05-AC19**: Wrong organization/input/policy/review/cursor binding, unknown major/type/decision
  and incomplete batch return zero entity content through a non-disclosing failure.
- **L2-M05-AC20**: Architecture and behavior evidence proves no LLM can decide or bypass conflicts,
  M05 invents no evidence, mutates no M04/M08 state, performs no silent cascade and writes no
  production Layer 3 storage directly.

## Success criteria

- 100 repeated executions for every gold input/policy combination create exactly one semantic
  decision/entity effect and identical checksums.
- 100% of link decisions contain reproducible features, evidence, conflicts, thresholds and policy
  versions; 100% of canonical attributes identify source contributors and survivorship rules.
- 100% of hard-conflict fixtures produce zero auto-link; 100% of stale review outcomes are rejected.
- Candidate count never exceeds its policy bound; truncation is deterministic and observable.
- All approved split/merge/correction scenarios preserve historical snapshots and publish complete
  successor/membership deltas with zero silent cascade.
- Held-out gold reports provide false-merge, false-split, precision, recall, F1 and pairwise metrics
  overall and by required segment, with repeatable counts/checksums.
- Auto-link remains disabled for any entity/candidate segment whose approved quality gates are not
  met, regardless of the 0.90/0.70 documentation baseline.
- At least 99% of bounded corpus candidates complete or receive the correct review/non-success
  classification within the orchestrator deadline.
- All contract, domain, organization-isolation, payload-exclusion, recovery, architecture and
  CP-L2-02/CP-L2-03 boundary tests pass without skip/xfail being counted as evidence.

## Dependencies and assumptions

- L2-M04 provides complete immutable normalized record/artifact batches, closed value states,
  transformation lineage and preserved citations through a public reader. M05 never reads M04
  storage directly.
- L2-M01 supplies command, deadline, retry and fencing context and consumes reference-only status.
- L2-M08 owns reviewer authorization, queue/workflow and reviewed outcome publication; M05 owns
  binding that outcome to exact candidate versions and producing successor entity decisions.
- Customer/order/ticket identifiers and source trust are organization/source-specific policy data;
  no global identifier namespace is assumed.
- `0.90`/`0.70` are starting documentation baselines only. Planning must define calibration,
  held-out gold gates and per-type threshold activation without weakening hard conflicts.
- Singleton entities are the safe default for unmatched structured records. Unlinked document
  mentions remain addressable without forcing singleton Customer/Order/Ticket creation.
- Policy authoring/approval authority, gold label governance and exact quality targets are finalized
  during planning; all published versions remain immutable and audit-bound.
- CP-L2-03 is currently `NOT STARTED`. This DRAFT specification neither promotes it nor claims
  M06/M07 enrichment completeness.
- Production persistence, transport, candidate index and optional LLM integration require separate
  implementation and evidence; local fixtures do not prove live acceptance.

## Acceptance checkpoints

1. **Upstream/CP-L2-02 compatibility checkpoint**: M05 reads only complete exact M04 public
   references and proves producer/consumer parity, tenant/root/policy/citation rejection. This adds
   consumer evidence but does not mark CP-L2-02 PASS.
2. **Contract checkpoint**: Policy, member, candidate, feature, decision, entity snapshot, relation,
   review binding, evaluation, checkpoint and reader contracts pass closed-union, unknown-major,
   prohibited-body and deterministic checksum tests.
3. **Domain/application checkpoint**: Blocking, candidate bounds, features, conflicts, thresholds,
   review binding, survivorship, incremental replay and explicit split/merge invariants pass with
   deterministic MongoDB/document-derived fixtures.
4. **Quality checkpoint**: Calibration and held-out gold fixtures reproduce false-merge,
   false-split, precision, recall, F1 and pairwise metrics; auto-link activates only for approved
   segments meeting named gates.
5. **Adapter/surface checkpoint**: Persistence, checkpoint recovery, M04/M08 readers, downstream
   complete-only reader and reference-only status prove idempotency, tenant isolation, bounded work
   and body-free operations. Local adapters do not prove production storage.
6. **CP-L2-03 contribution checkpoint**: M01 dispatches M05 after complete M04 output; M05 publishes
   deterministic complete entity/decision references consumable by M06/M08. CP-L2-03 remains
   pending until M05/M06/M07 owner-consumer, quality, persistence, recovery, security and relevant
   environment evidence are independently approved.

No checkpoint may be marked PASS from this DRAFT specification alone. Evidence must identify exact
commit/tree, environment, input and gold fixture checksums, policy/threshold versions, commands,
metric counts, results, coverage, skips and remaining production/provider acceptance.

## Clarifications

No blocking clarification remains. Planning must freeze exact contract shapes, registered entity/
relation codes, candidate bounds, feature definitions, conflict precedence, threshold calibration
and approval gates, survivorship rules, review compatibility, split/merge transition protocol,
checkpoint granularity and persistence strategy without weakening deterministic, evidence-first,
tenant-isolated and no-silent-cascade invariants defined here.
