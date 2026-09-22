# Feature Specification: F006 — HITL Review & Metadata Enrichment

**Feature Branch**: `main` (nhánh hiện tại; không có hook tạo nhánh cho lần specify này)

**Feature ID**: `F006`

**Feature Directory**: `specs/007-hitl-review-enrichment`

**Created**: 2026-09-22

**Status**: Draft

**Input**: User description: "F006 HITL Review & Metadata Enrichment (L1-M08); ưu tiên
nghiệp vụ, logic chính và sản phẩm đầu ra; giảm task môi trường, hỗ trợ, security/timeout/
harden xung quanh."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

## Feature Overview

F006 là vertical slice đầu tiên của **Module L1-M08 — HITL Review & Metadata Enrichment**
trên **Layer 1 — Connectivity & Metadata Intelligence**. Feature nhận kết quả phân loại từ
F005 và đưa **người có thẩm quyền** vào quy trình để biến proposal thành metadata đã xác
minh — hoặc từ chối / yêu cầu thêm ngữ cảnh — mà **không ghi đè proposal gốc**.

F006 MUST tái sử dụng contract đã có: tenant và authorization principal; canonical DataAsset
và AssetVersion; AnnotationProposal / SemanticClaim; EvidenceReference và ContextPackage;
ClassificationRun; audit; outbox/event; optimistic concurrency; standard error; UTC timestamp;
idempotency. F006 MUST NOT xây asset, proposal, evidence hay classification model riêng.

Đầu vào từ F005 gồm: ClassificationRun; AnnotationProposal/SemanticClaim; claim-level
confidence và breakdown; evidence references; conflict report; safety decision; review routing
recommendation; asset ID/version; component/input fingerprints.

Pipeline nghiệp vụ:

1. Tạo ReviewTask theo routing policy (idempotent).
2. Gán / claim reviewer đúng tenant, domain, role và evidence scope.
3. Hiển thị Decision Package đầy đủ.
4. Thu nhận quyết định: Approve, Approve with edits, Reject, Request more context, Reassign.
5. Tạo verified hoặc rejected annotation result, giữ proposal gốc.
6. Ghi correction, reason và audit.
7. Phát publish-eligibility cho F007 khi quyết định cuối hợp lệ; không publish catalog.

### Business Outcome

Demo cốt lõi: Data Steward mở một review task, xem technical metadata, proposal, confidence,
evidence và conflict; sau đó approve, chỉnh sửa hoặc reject. Mọi quyết định được kiểm tra
quyền, version, evidence freshness và lưu audit. Proposal ban đầu không bị ghi đè.

### Delivery Focus

Lần specify này ưu tiên **sản phẩm đầu ra** và **logic review**:

- Tạo ReviewTask từ F005 routing.
- Queue + claim có optimistic locking.
- Decision package đủ để quyết định.
- Approve / Approve with edits / Reject / Request more context.
- Verified annotation liên kết proposal, evidence, decision.
- Một final result hiệu lực trên một task version.

Các hạng mục môi trường, support tooling, timeout/retry matrix mới, observability stack,
security hardening mở rộng (ACL live propagation, sanitization engine, residency, notification
kênh production) MUST được **tái sử dụng từ nền tảng** hoặc **để P2 / ngoài slice đầu**.
Chúng không blocking demo review.

Safety nghiệp vụ **không được cắt**:

- Proposal gốc immutable.
- Verified metadata chỉ sinh từ valid human decision.
- Reviewer phải đúng tenant/domain/scope.
- Edit/reject/more-context/reassign bắt buộc có reason.
- Concurrent decide chỉ một final result.
- Overdue **không** auto-approve.
- Stale evidence/task **không** được approve.
- F006 tạo publish eligibility; F007 mới publication.

Maker-checker/quorum và SLA/escalation đầy đủ là **P2**. Slice P1 MUST không thiết kế model
khiến bổ sung quorum sau này phải phá vỡ contract. Standard review mặc định **một** reviewer
có thẩm quyền.

### Actors

- **Data Steward (chính)**: xem queue thuộc domain được phân công; claim; xem decision
  package; approve; approve with edits; reject; request more context; release/reassign khi
  được phép. MUST NOT review ngoài tenant/domain/scope; MUST NOT xem evidence không được
  cấp quyền; MUST NOT sửa proposal gốc; MUST NOT publish OpenMetadata.
- **Domain Reviewer**: xác nhận domain, business concept, business entity, description,
  business purpose.
- **Security / Data Governance Reviewer**: xác nhận hoặc xử lý sensitivity, PII category,
  restricted asset, secret/policy violation, retention/governance metadata.
- **Platform Administrator**: quản lý reviewer-domain assignment; cấu hình ReviewPolicy và
  SLA (P2); reassign khi reviewer không khả dụng; xem audit theo quyền. MUST NOT bỏ qua
  maker-checker/quorum bằng cách sửa trực tiếp dữ liệu.
- **Automated service**: tạo task theo routing; tính SLA; gửi overdue/escalation (P2); đánh
  dấu stale khi input đổi. MUST NOT tạo quyết định APPROVE thay con người.

### Boundary and Ownership

| Feature | Làm | Không làm (rơi vào F006 nếu làm) |
|---------|-----|-----------------------------------|
| **F005** | Semantic proposals, confidence, evidence, conflict, route | Verified annotation, ReviewTask, human decision |
| **F006** | ReviewTask, eligibility, human decision, verified/rejected result, feedback, publish-eligibility | Classify, retrieve, LLM, OpenMetadata, ProcessingPlan |
| **F007** | Publish OpenMetadata, catalog state, ProcessingPlan, `layer1.asset.published` | Human review decision |

- **L1-M08** sở hữu ReviewTask, ReviewAssignment, ReviewDecision, ReviewVote, FieldCorrection,
  VerifiedAnnotation (kết quả human), FeedbackRecord, PublishEligibilityCommand.
- **L1-M07** sở hữu AnnotationProposal / ClassificationRun; F006 chỉ consume, không classify.
- **L1-M05** sở hữu asset identity/version.
- **L1-M06** sở hữu evidence/context; F006 đọc theo ACL, không retrieve/parse.
- F006 MUST NOT gọi OpenMetadata và MUST NOT tạo ProcessingPlan.

## User Scenarios & Testing *(mandatory)*

Mã truy vết: `F006/US1`, `F006/FR-TASK-001`, `F006/AC-001`.

### User Story 1 - Tạo ReviewTask từ classification result (Priority: P1)

**ID**: US1

**Traces**: L1-M08 BR01, AC01

Khi F005 hoàn thành classification và route yêu cầu review, hệ thống tạo ReviewTask cho đúng
asset version và proposal bundle.

**Why this priority**: Không có task thì steward không có việc để làm; đây là cổng vào HITL.

**Independent Test**: Dùng classification result fixture (PENDING_REVIEW, conflict, restricted,
first-time policy) mà không cần UI hay OpenMetadata; nhận đúng một active ReviewTask với
reason, priority, scope, SLA, proposal IDs, asset version, classification run, evidence
fingerprints, conflict/safety summary.

**Acceptance Scenarios**:

1. **Given** F005 route `PENDING_REVIEW` cho một AssetVersion và proposal bundle, **When**
   hệ thống xử lý kết quả classification, **Then** tạo đúng một ReviewTask gắn asset version,
   proposal IDs, classification run, review type/reasons, required scope, priority, SLA due
   time và fingerprints (`AC-001`).
2. **Given** classification lần đầu có confidence cao nhưng ReviewPolicy yêu cầu first-time
   human verification, **When** routing chạy, **Then** vẫn tạo ReviewTask (`AC-002`).
3. **Given** conflict severity HIGH, **When** tạo task, **Then** primary type gồm
   `CONFLICT_REVIEW` và priority `HIGH` (`AC-003`).
4. **Given** proposal Restricted hoặc PII quan trọng, **When** tạo task, **Then** review type
   gồm `SENSITIVITY_PII_REVIEW` hoặc `SECURITY_REVIEW` theo policy (`AC-004`).
5. **Given** cùng tenant, asset version, proposal bundle fingerprint, policy version và review
   reason đã có active task, **When** F005 gửi lại event, **Then** không tạo task trùng; xử lý
   idempotent (`AC-005`).
6. **Given** asset chưa có domain mapping, **When** tạo task, **Then** vào default data
   governance queue; không tự chọn reviewer ngẫu nhiên (`AC-006`).

---

### User Story 2 - Reviewer xem queue và claim task (Priority: P1)

**ID**: US2

**Traces**: L1-M08 BR02, AC02

Reviewer xem các task thuộc phạm vi được phép, lọc theo domain/priority/SLA/status/review
type, và claim bằng optimistic locking.

**Why this priority**: Demo steward phải lấy được đúng việc của mình; claim sai tenant/domain
là lỗi quản trị.

**Independent Test**: Hai reviewer cùng claim một task version thì chỉ một người thành công;
reviewer ngoài domain bị từ chối; reviewer đủ quyền thấy task trong queue.

**Acceptance Scenarios**:

1. **Given** reviewer thuộc tenant A domain HR, **When** mở queue, **Then** chỉ thấy task
   tenant A / domain được phép (`AC-007`).
2. **Given** reviewer đủ điều kiện và task còn decidable, **When** claim đúng task version,
   **Then** claimed_by/claimed_at được ghi, version tăng, audit được lưu (`AC-008`).
3. **Given** reviewer ngoài domain hoặc ngoài tenant, **When** claim, **Then** bị từ chối
   (`REVIEW_SCOPE_DENIED` hoặc `REVIEWER_NOT_ELIGIBLE`) (`AC-009`).
4. **Given** hai reviewer claim cùng task/version, **When** cả hai gửi claim, **Then** chỉ một
   claim thành công; cái còn lại nhận `REVIEW_VERSION_CONFLICT` (`AC-010`).
5. **Given** reviewer đã claim nhưng sau đó mất quyền, **When** submit decision, **Then** bị
   từ chối; task không auto-approve; claim được release hoặc chờ reassign; audit reason
   (`AC-011`).
6. **Given** task chưa terminal, **When** người có quyền reassign không kèm reason, **Then**
   bị từ chối `REASON_REQUIRED` (`AC-012`).
7. **Given** reassign hợp lệ, **When** hoàn tất, **Then** proposal, evidence và lịch sử claim
   vẫn còn; assignment cũ/mới được audit (`AC-013`).

---

### User Story 3 - Xem decision package đầy đủ (Priority: P1)

**ID**: US3

**Traces**: L1-M08 BR03, AC03

Reviewer xem asset technical metadata, version/schema diff, từng semantic claim kèm
confidence breakdown, evidence (theo ACL), conflict, safety, verified annotation hiện có,
prior decisions, provenance và version/fingerprint.

**Why this priority**: Quyết định không có package đầy đủ không thể audit hay giải thích.

**Independent Test**: Mở task từ fixture A/B/C; kiểm tra từng claim có evidence riêng;
evidence không quyền thì không lộ excerpt; HTML/script trong evidence không được thực thi
như nội dung hệ thống.

**Acceptance Scenarios**:

1. **Given** task hợp lệ, **When** reviewer mở chi tiết, **Then** thấy asset version, proposals,
   confidence theo claim, evidence citations được phép, conflict và safety (`AC-014`).
2. **Given** nhiều field claims, **When** xem package, **Then** mỗi claim có evidence riêng,
   không chỉ một confidence tổng (`AC-015`).
3. **Given** reviewer không có quyền xem một evidence, **When** mở package, **Then** excerpt
   không hiển thị; có trạng thái access-filtered (`AC-016`).
4. **Given** đã có verified annotation, **When** có proposal mới, **Then** hiển thị diff
   verified hiện tại vs proposal (`AC-017`).
5. **Given** evidence đã superseded, **When** mở hoặc submit, **Then** task stale; không
   approve được trên evidence cũ (`AC-018`).
6. **Given** evidence chứa HTML/script, **When** hiển thị, **Then** nội dung được coi là
   untrusted text; không thực thi, không thành system instruction (`AC-019`).

---

### User Story 4 - Approve proposal (Priority: P1)

**ID**: US4

**Traces**: L1-M08 BR04, AC04

Reviewer có thẩm quyền approve proposal được chỉ định. Hệ thống tạo immutable ReviewDecision,
chuyển accepted claims thành verified annotations, giữ proposal gốc, ghi audit, phát
`review.decided` và publish-eligibility cho F007 khi policy/quorum đạt.

**Why this priority**: Đây là chuyển proposal thành sự thật có thẩm quyền — cốt lõi HITL.

**Independent Test**: Approve không sửa giá trị vẫn tạo đầy đủ traceability: decision,
verified annotation, proposal không đổi, audit, đúng một `review.decided` hiệu lực; không gọi
OpenMetadata.

**Acceptance Scenarios**:

1. **Given** reviewer đủ quyền, task/asset/proposal/evidence còn current, không blocking
   issue, **When** APPROVE, **Then** tạo verified annotations liên kết proposal, evidence,
   decision, reviewer và thời điểm (`AC-020`).
2. **Given** APPROVE thành công, **When** đọc lại proposal gốc, **Then** giá trị proposal
   không đổi (`AC-021`).
3. **Given** APPROVE thành công, **When** quan sát downstream, **Then** phát `review.decided`
   đúng một lần hiệu lực; F006 không gọi OpenMetadata; publish-eligibility được tạo cho F007
   nếu standard quorum (một reviewer) đạt (`AC-022`, `AC-023`, `AC-024`).

---

### User Story 5 - Approve with edits (Priority: P1)

**ID**: US5

**Traces**: L1-M08 BR05, AC05

Reviewer chỉnh từng claim trước khi approve. Mỗi edit lưu field, giá trị proposal cũ, giá trị
verified mới, reviewer, timestamp, reason và evidence/rationale. Proposal gốc không đổi. Giá
trị người sửa là verified value hiện hành.

**Why this priority**: Steward thường phải bổ sung purpose/PII type; mất correction trail thì
không đánh giá được AI.

**Independent Test**: Fixture A sửa purpose kèm reason; proposal cũ giữ nguyên; FieldCorrection
có old/new/reason; verified annotation dùng purpose mới.

**Acceptance Scenarios**:

1. **Given** purpose đề xuất chưa đủ, **When** APPROVE_WITH_EDITS với purpose mới và reason,
   **Then** proposal cũ giữ nguyên; verified value là giá trị edit; FeedbackRecord (khi bật)
   ghi correction (`AC-025`).
2. **Given** edit domain/concept bằng term ID không hợp lệ, **When** submit, **Then** bị từ
   chối `GLOSSARY_TERM_INVALID`; không tạo verified (`AC-026`).
3. **Given** nhiều field được sửa, **When** quyết định thành công, **Then** mỗi correction có
   old/new/reason độc lập (`AC-027`).
4. **Given** APPROVE_WITH_EDITS thiếu reason, **When** submit, **Then** `REASON_REQUIRED`
   (`AC-028`).
5. **Given** field không thuộc editable scope hoặc không thuộc asset version, **When** edit,
   **Then** `INVALID_CORRECTION` (`AC-029`).

---

### User Story 6 - Reject hoặc request more context (Priority: P1)

**ID**: US6

**Traces**: L1-M08 BR04, AC06

Reviewer reject với reason (không tạo verified annotation) hoặc request more context với
reason và context gap. F006 phát contract cho F004/F005; MUST NOT tự retrieve hoặc classify.
Reassign có reason, không phải final decision.

**Why this priority**: HITL phải có lối thoát khi proposal sai hoặc thiếu bằng chứng.

**Independent Test**: Reject fixture D không tạo verified; more-context fixture E phát
`review.context_requested` và không chạy parser/LLM trong F006.

**Acceptance Scenarios**:

1. **Given** proposal sai và evidence yếu, **When** REJECT có reason, **Then** proposal bị
   rejected theo kết quả review; không tạo verified annotation; decision/audit được lưu
   (`AC-030`).
2. **Given** REJECT thiếu reason, **When** submit, **Then** 422 `REASON_REQUIRED` (`AC-031`).
3. **Given** ContextPackage rỗng / thiếu evidence, **When** REQUEST_MORE_CONTEXT có reason và
   gap, **Then** task sang `MORE_CONTEXT`; phát `review.context_requested` (`AC-032`).
4. **Given** REQUEST_MORE_CONTEXT, **When** quan sát F006, **Then** không tự parse/retrieve
   tài liệu và không gọi LLM (`AC-033`).
5. **Given** F004/F005 trả proposal/evidence mới, **When** sẵn sàng review lại, **Then** tạo
   task version hoặc re-review chain mới; không ghi đè decision cũ nếu đã terminal (`AC-034`).

---

### User Story 7 - Bảo vệ concurrency và version (Priority: P1)

**ID**: US7

**Traces**: L1-M08 BR06, AC07

Claim, reassign và decide dùng expected task version/ETag. Hai reviewer submit cùng version:
request hợp lệ đầu tiên được xử lý; request sau conflict. Không hai final decisions. Retry
cùng idempotency key trả cùng kết quả. Decision + annotation + audit + outbox bắt buộc phải
cùng thành hoặc cùng thất bại về mặt nghiệp vụ.

**Why this priority**: Hai steward cùng lúc là tình huống demo/thật; mất đúng đắn thì catalog
sai.

**Independent Test**: Fixture G — hai reviewer mở version 3; một thành công; một nhận
`REVIEW_VERSION_CONFLICT`.

**Acceptance Scenarios**:

1. **Given** hai quyết định cùng ETag, **When** cả hai submit, **Then** cái đầu thành công,
   cái sau `REVIEW_VERSION_CONFLICT`; chỉ một final result (`AC-035`).
2. **Given** retry cùng idempotency key sau thành công, **When** gửi lại, **Then** cùng result,
   không tạo decision thứ hai (`AC-036`).
3. **Given** task đã terminal, **When** submit quyết định khác, **Then** `REVIEW_ALREADY_DECIDED`
   hoặc `REVIEW_TASK_NOT_DECIDABLE` (`AC-037`).
4. **Given** audit hoặc outbox bắt buộc không ghi được, **When** decide, **Then** không commit
   verified annotation không truy vết được (`AC-038`).
5. **Given** callback classification/context đến sau terminal, **When** xử lý, **Then** không
   ghi đè decision; ghi nhận late/stale; task mới chỉ khi policy và input version yêu cầu
   (`AC-039`).

---

### User Story 8 - SLA, escalation và stale re-review (Priority: P2)

**ID**: US8

**Traces**: L1-M08 BR07, BR09, AC08 (một phần)

Hệ thống theo dõi deadline, đánh dấu due soon/overdue, escalate theo policy, không
auto-approve quá hạn, và tạo re-review khi annotation/evidence stale có impact.

**Why this priority**: Cần cho vận hành thật nhưng **không blocking demo P1**. Invariant
**không auto-approve overdue** và **không approve stale** vẫn thuộc P1 dù engine SLA đầy đủ
là P2.

**Independent Test**: Fixture H cho overdue (P2); fixture F/C cho stale (P1 freshness).

**Acceptance Scenarios** (P2 trừ khi ghi P1):

1. **Given** còn dưới bốn giờ đến hạn, **When** đánh giá SLA, **Then** `DUE_SOON` (`AC-040`, P2).
2. **Given** quá hạn 48 giờ mặc định, **When** đánh giá SLA, **Then** `OVERDUE`; phát
   `review.overdue`; không auto-approve (`AC-041`, `AC-042` — không auto-approve là **P1**).
3. **Given** asset/evidence/proposal version có impact bị superseded, **When** mở hoặc submit,
   **Then** không approve; task `STALE` hoặc `CANCELLED_STALE` (`AC-043`, **P1**).
4. **Given** verified annotation stale vì evidence/glossary/policy liên quan, **When** policy
   yêu cầu, **Then** tạo re-review task liên kết decision/annotation cũ; không xóa lịch sử
   (`AC-044`).
5. **Given** schema change không liên quan field/claim, **When** đánh stale, **Then** không
   làm mọi annotation stale (`AC-045`).

---

### User Story 9 - Xuất feedback dataset an toàn (Priority: P2)

**ID**: US9

**Traces**: L1-M08 BR08

Sau quyết định, tạo FeedbackRecord: proposal, final label, correction, confidence, fingerprints,
component versions, decision type, review duration. Không chứa secret hay unmasked restricted
sample.

**Why this priority**: Phục vụ đánh giá khóa luận; **không blocking** demo approve/reject.

**Independent Test**: Sau fixture A/D, FeedbackRecord có proposal/final/fingerprints; không có
password/token/raw restricted sample.

**Acceptance Scenarios**:

1. **Given** decision hoàn tất, **When** ghi feedback, **Then** có proposal, final value hoặc
   rejection, action, fingerprints, task/decision reference (`AC-046`).
2. **Given** evidence/sample nhạy cảm, **When** xuất feedback, **Then** chỉ reference/mask/
   category/fingerprint; không secret, không raw restricted sample (`AC-047`).

---

### Edge Cases

Hành vi bắt buộc (P1 trừ khi ghi P2):

- Classification event gửi lặp lại → idempotent, không duplicate active task.
- Proposal bundle thiếu claim → task vẫn tạo được nếu routing yêu cầu; package hiển thị gap;
  không bịa claim.
- Proposal/evidence thuộc tenant khác → từ chối, không lộ nội dung.
- Asset version không còn current có impact → stale; không approve.
- Evidence superseded khi task đang mở → chặn submit; stale.
- Glossary term deprecated trên claim đang review → không approve với term đó; re-review P2
  nếu annotation đã verified.
- Reviewer không có domain mapping → không thấy/claim task domain đó; unmapped asset vào
  default governance queue.
- Reviewer mất quyền sau claim / account disabled → không decide; không auto-approve.
- Hai reviewer claim đồng thời / decide đồng thời → một thành công.
- Client retry decision → idempotency key cùng result.
- APPROVE_WITH_EDITS / REJECT / REQUEST_MORE_CONTEXT / REASSIGN thiếu reason →
  `REASON_REQUIRED`.
- Edit term/owner/steward/retention không tồn tại hoặc không hợp lệ → lỗi reference tương ứng.
- Edit field không thuộc asset version → `INVALID_CORRECTION`.
- Task quá SLA nhưng vẫn claimed → vẫn decidable; không auto-approve (P2 SLA state).
- Request more context nhiều lần → chain mới; không mất lịch sử.
- Context refresh trả proposal mới sau MORE_CONTEXT → task/review version mới.
- Late callback sau terminal → không overwrite.
- Restricted chưa đủ quorum → không publish-eligible (P2 khi policy bật; P1 không được thiết
  kế model chặn quorum).
- Hai maker-checker vote mâu thuẫn → không publish; escalate (P2).
- Audit/outbox bắt buộc thất bại → không để verified unaudited.
- Reviewer reason chứa HTML/script → untrusted text; không thực thi.
- Reviewer reason chứa secret-like → redact/block theo policy nền tảng đã có (không build
  detector mới trong F006 nếu platform đã có).
- Evidence access bị thu hồi trước submit → không approve claim thiếu evidence bắt buộc.
- Asset archived / task cancelled trong lúc submit → `REVIEW_TASK_NOT_DECIDABLE`.
- Existing verified đã có version mới hơn proposal đang review → stale/conflict package;
  không overwrite im lặng.
- Feedback export field nhạy cảm → mask (P2).
- Priority/SLA policy đổi giữa chừng → task đang mở giữ deadline đã gán trừ khi admin đổi có
  audit (P2).

## Requirements *(mandatory)*

### Functional Requirements — Task creation and routing

- **FR-TASK-001**: Hệ thống MUST tạo ReviewTask khi có ít nhất một điều kiện: classification
  lần đầu của asset/version (nếu policy yêu cầu); F005 route `PENDING_REVIEW`; confidence nằm
  khoảng cần review; HIGH conflict; sensitivity `RESTRICTED`; PII quan trọng; safety/policy
  issue; verified annotation `STALE`; reviewer/policy yêu cầu thêm context; tenant/domain
  luôn bắt human verification.
- **FR-TASK-002**: Cùng tenant + asset version + proposal bundle/input fingerprint + review
  policy version + review reason MUST NOT tạo nhiều active ReviewTask tương đương. Replay
  F005 MUST idempotent.
- **FR-TASK-003**: ReviewTask MUST có primary review type thuộc tối thiểu:
  `SEMANTIC_REVIEW`, `SENSITIVITY_PII_REVIEW`, `CONFLICT_REVIEW`, `STALE_REVERIFICATION`,
  `SECURITY_REVIEW`. Một task MAY có nhiều reason.
- **FR-TASK-004**: Priority MUST thuộc `LOW` | `NORMAL` | `HIGH` | `CRITICAL`. Baseline:
  first-time standard / medium confidence → `NORMAL`; HIGH conflict → `HIGH`;
  restricted/secret/policy violation → `CRITICAL`; stale verified metadata → `HIGH`.
- **FR-TASK-005**: Mỗi ReviewTask MUST chứa: task ID/version; tenant ID; asset ID/version;
  proposal IDs; classification run ID; review type/reasons; required domain/scope; required
  reviewer role; required approval count; priority; status; SLA due time; assignment;
  evidence/component fingerprints; created time UTC; correlation/causation.

### Functional Requirements — Assignment and eligibility

- **FR-ASSIGN-001**: Reviewer chỉ đủ điều kiện khi thuộc đúng tenant; có quyền review; có
  domain/scope assignment; được phép xem asset và evidence cần thiết; role phù hợp review
  type; không vi phạm maker-checker (khi policy bật).
- **FR-ASSIGN-002**: Route theo asset domain nếu biết; source owner/steward; business unit;
  sensitivity/PII scope; ReviewPolicy. Domain chưa rõ → default data governance queue; MUST
  NOT chọn reviewer ngẫu nhiên.
- **FR-ASSIGN-003**: Claim MUST kiểm tra task còn decidable, task version, eligibility; ghi
  claimed_by/claimed_at; tăng version; audit.
- **FR-ASSIGN-004**: Reassign yêu cầu quyền; reviewer/group đích hợp lệ; reason bắt buộc;
  task chưa terminal; audit old/new. MUST NOT làm mất proposal, evidence, lịch sử claim.
- **FR-ASSIGN-005**: Nếu reviewer mất quyền khi CLAIMED: không submit decision; không
  auto-approve; release hoặc reassign; audit; `REVIEWER_NOT_ELIGIBLE` / `REVIEW_SCOPE_DENIED`.

### Functional Requirements — Decision package

- **FR-PACKAGE-001**: Package MUST có asset display/native name, type, source, external FQN,
  asset version, schema fingerprint, technical metadata, current/prior version diff, profile
  summary phù hợp quyền.
- **FR-PACKAGE-002**: Mỗi claim MUST hiện: claim type, proposed value, term ID/version nếu
  có, confidence, breakdown, method, explanation, verification status, routing reason. MUST
  NOT chỉ một confidence tổng.
- **FR-PACKAGE-003**: Mỗi claim MUST hiện evidence IDs, safe excerpt được phép, citation,
  document/source version, quality, retrieval score khi có. Không quyền → không excerpt, có
  access-filtered. Reviewer MUST NOT approve claim thiếu evidence bắt buộc nếu policy cấm.
- **FR-PACKAGE-004**: Package MUST hiện conflict severity, values/signals mâu thuẫn, existing
  verified annotation, safety decision, sensitivity/PII summary, policy warnings.
- **FR-PACKAGE-005**: Evidence, description và model explanation là untrusted content: không
  thực thi HTML/script; không coi document instruction là system instruction; không tự kích
  hoạt link/tool; không hiện raw secret.

### Functional Requirements — Review actions

- **FR-ACTION-001**: APPROVE chấp nhận proposal chỉ định; không đổi proposal; tạo verified
  annotations; tạo ReviewDecision; audit; phát publish-eligibility khi policy/quorum đạt.
  Hợp lệ chỉ khi reviewer đủ quyền; task/asset/proposal/evidence current; không blocking
  issue; quorum đạt hoặc ghi như một vote chờ quorum (P2).
- **FR-ACTION-002**: APPROVE_WITH_EDITS cho sửa field-level; reason bắt buộc; lưu old/new;
  không sửa proposal gốc; giá trị edit thành verified khi quorum/policy đạt.
- **FR-ACTION-003**: REJECT reason bắt buộc; không tạo verified từ claim bị reject; ghi
  decision/audit; MAY phát classification feedback; MUST NOT phát publish-eligible cho claim
  bị reject.
- **FR-ACTION-004**: REQUEST_MORE_CONTEXT yêu cầu reason, missing information, câu hỏi/gap,
  claim cần evidence. Task → `MORE_CONTEXT`; phát `review.context_requested`. F006 MUST NOT
  tự retrieve hoặc gọi LLM. Proposal/evidence mới → task version/review chain mới.
- **FR-ACTION-005**: REASSIGN yêu cầu reason, đích hợp lệ, eligibility, audit. Không phải
  final review decision. `REASSIGNED` là sự kiện/substate; task MUST vẫn trong active queue
  với assignment mới.
- **FR-ACTION-006**: Reason bắt buộc với APPROVE_WITH_EDITS, REJECT, REQUEST_MORE_CONTEXT,
  REASSIGN. APPROVE nguyên trạng MAY không cần reason nhưng MUST lưu decision metadata.

### Functional Requirements — Metadata enrichment

- **FR-ENRICH-001**: Reviewer MAY xác nhận/sửa/bổ sung: domain, business concept, business
  entity, business description, business purpose, sensitivity, PII categories, owner team,
  data steward, retention policy/reference, business criticality nếu taxonomy hỗ trợ.
- **FR-ENRICH-002**: Metadata được quản trị MUST tham chiếu controlled values khi áp dụng
  (glossary term, domain, owner/team, steward, retention, sensitivity IDs). MUST NOT tạo
  glossary/domain term official mới từ form review.
- **FR-ENRICH-003**: Mỗi field correction độc lập MUST có traceability (old/new/reason/
  reviewer/time).
- **FR-ENRICH-004**: MUST NOT update proposal gốc. Lưu riêng proposed value, verified value,
  correction relation, reason, reviewer, decision, time.

### Functional Requirements — Verified annotation

- **FR-VERIFY-001**: VerifiedAnnotation MUST có: annotation ID/version; tenant; asset
  ID/version; target asset/field; type; verified value; controlled reference nếu có;
  verification status; reviewer/decision reference; evidence references; original proposal
  reference; verified time UTC; policy version.
- **FR-VERIFY-002**: Khi reviewer edit: human-verified value là current verified; proposal AI
  giữ nguyên; không xóa disagreement; feedback phản ánh correction.
- **FR-VERIFY-003**: Verified annotation MUST NOT bị ghi đè tại chỗ. Thay đổi → version mới,
  lịch sử old/new, liên kết decision, effective/current rõ ràng.
- **FR-VERIFY-004**: Rejected proposal có decision và reason; MUST NOT thành verified; vẫn
  giữ proposal/evidence/conflict cho audit/evaluation.

### Functional Requirements — Concurrency and exactly-once-effective decision

- **FR-CONCURRENCY-001**: Claim, reassign, decide MUST dùng expected task version/ETag. Version
  đổi → `REVIEW_VERSION_CONFLICT`; không áp dụng decision trên state cũ.
- **FR-CONCURRENCY-002**: Một review task version chuẩn chỉ có một final result hiệu lực.
  Duplicate cùng idempotency key → cùng result. Submission khác sau terminal → từ chối.
- **FR-CONCURRENCY-003**: ReviewDecision, FieldCorrection, verified/rejected result, audit,
  outbox/publish-eligibility MUST atomic về nghiệp vụ. Audit/outbox bắt buộc thất bại → không
  commit decision không truy vết.
- **FR-CONCURRENCY-004**: Context/classification callback sau terminal MUST NOT ghi đè
  decision.

### Functional Requirements — Maker-checker / quorum (contract P1, enforcement P2)

- **FR-QUORUM-001**: Standard review mặc định cần **một** authorized reviewer (P1).
- **FR-QUORUM-002**: ReviewPolicy MAY yêu cầu hai reviewer khác nhau cho restricted,
  high-risk PII, security review, critical business data. Slice P1 MAY để required approval
  count = 1 trên fixture thường; model MUST lưu required approval count.
- **FR-QUORUM-003**: Một người MUST NOT tính thành hai approvals.
- **FR-QUORUM-004**: Chưa đủ quorum → không final verified publishable state; không
  publish-eligibility; status chờ reviewer tiếp theo.
- **FR-QUORUM-005**: Vote xung đột → không publish; quorum CONFLICTED; escalate theo policy
  (P2); giữ toàn bộ votes/reasons.

### Functional Requirements — SLA (P2) và no auto-approve (P1)

- **FR-SLA-001**: Default SLA 48 giờ, cấu hình theo tenant/domain/type/priority/sensitivity
  (P2). Timestamp UTC.
- **FR-SLA-002**: SLA status `ON_TIME` | `DUE_SOON` (baseline < 4 giờ) | `OVERDUE` (P2).
- **FR-SLA-003**: Quá hạn MUST NOT auto-approve (**P1**). Phát `review.overdue` và escalate
  (P2). Task vẫn decidable nếu chưa cancel/reassign xong.
- **FR-SLA-004**: Reassign / more context: P2 policy làm rõ giữ, pause hay SLA mới; đổi
  deadline MUST audit; MUST NOT tự kéo dài không policy/reason.

### Functional Requirements — Stale and re-review

- **FR-STALE-001**: Khi mở hoặc submit, kiểm tra asset, proposal, evidence/document,
  ContextPackage/index, glossary/taxonomy, review policy, existing verified annotation
  versions/fingerprints.
- **FR-STALE-002**: Input quan trọng superseded → không approve; `STALE` hoặc
  `CANCELLED_STALE`; actionable status; MAY phát refresh/reclassification.
- **FR-STALE-003**: Verified stale → không xóa decision cũ; tạo re-review; liên kết previous
  task/decision/annotation; hiện diff và reason; decision mới tạo annotation version mới.
- **FR-STALE-004**: Stale trigger dựa trên impact: field/evidence của claim đổi/xóa; tài liệu
  evidence superseded; glossary deprecated/đổi; sensitivity policy đổi; asset identity/version
  liên quan đổi. Unrelated change MUST NOT làm mọi annotation stale.

### Functional Requirements — Feedback (P2)

- **FR-FEEDBACK-001**: FeedbackRecord tối thiểu: tenant/asset/version; proposal/claim type;
  proposed value; final value hoặc rejection; action; correction reason/category; proposal
  confidence; conflict severity; evidence/component fingerprints; rule/glossary/context/model
  versions; review duration; task/decision reference.
- **FR-FEEDBACK-002**: Feedback MUST NOT chứa password, token, private key, raw restricted
  sample, full sensitive excerpt, unmasked PII không cần thiết.
- **FR-FEEDBACK-003**: Export hỗ trợ đo approval/edit/reject/intervention rate, correction
  distance, accuracy theo claim, calibration, duration, agreement, adjudication — **không**
  đổi production review state. Evaluation dashboard đầy đủ ngoài slice.

### Functional Requirements — State

- **FR-STATE-001**: ReviewTask status: `PENDING`, `CLAIMED`, `MORE_CONTEXT`, `APPROVED`,
  `APPROVED_WITH_EDITS`, `REJECTED`, `STALE`, `EXPIRED`, `CANCELLED`. Terminal:
  `APPROVED`, `APPROVED_WITH_EDITS`, `REJECTED`, `STALE` (nếu không còn decidable),
  `EXPIRED`, `CANCELLED`. `REASSIGNED` không phải terminal.
- **FR-STATE-002**: Assignment: `UNASSIGNED`, `ASSIGNED`, `CLAIMED`, `RELEASED`,
  `REASSIGNED`.
- **FR-STATE-003**: Quorum: `NOT_REQUIRED`, `PENDING`, `SATISFIED`, `CONFLICTED`.
- **FR-STATE-004**: Annotation: `PROPOSED`, `VERIFIED`, `REJECTED`, `STALE`.
- **FR-STATE-005**: Transition MUST qua business rules; MUST NOT set trạng thái tùy ý.

### Functional Requirements — Errors

Tái sử dụng common error contract. F006 bổ sung tối thiểu (stable code, message, redacted
details, retryable, trace ID, timestamp UTC):

`REVIEW_TASK_NOT_FOUND`, `REVIEW_TASK_NOT_DECIDABLE`, `REVIEW_ALREADY_DECIDED`,
`REVIEW_SCOPE_DENIED`, `REVIEWER_NOT_ELIGIBLE`, `REVIEW_ASSIGNMENT_REQUIRED`,
`REVIEW_VERSION_CONFLICT`, `REASON_REQUIRED`, `INVALID_REVIEW_ACTION`,
`INVALID_CORRECTION`, `GLOSSARY_TERM_INVALID`, `OWNER_REFERENCE_INVALID`,
`RETENTION_POLICY_INVALID`, `ASSET_VERSION_STALE`, `PROPOSAL_VERSION_STALE`,
`EVIDENCE_STALE`, `CONTEXT_REFRESH_REQUIRED`, `AUDIT_WRITE_FAILED`.

`MAKER_CHECKER_VIOLATION`, `QUORUM_NOT_REACHED`, `QUORUM_CONFLICT` dành cho P2 khi policy
bật. Catalog error mở rộng, timeout matrix, INTERNAL_ERROR hardening thuộc nền tảng.

### Functional Requirements — Authorization (tối thiểu, không harden program)

- **FR-AUTH-001**: Mọi đọc queue/package, claim, decide, reassign, export MUST kiểm tra
  tenant, role, domain/asset scope, evidence access, review type.
- **FR-AUTH-002**: Reviewer MUST NOT tự thêm mình vào domain, tự giảm required approval
  count, tự bỏ Restricted policy, sửa task version hay proposal provenance, đặt catalog state.
- **FR-AUTH-003**: Tenant A MUST NOT xem/claim/decide/export task hay feedback/audit tenant B.
- **FR-AUTH-004**: Audit decision MUST ghi actor, action, target, old/new status/values khi
  edit, reason, timestamp UTC, trace/correlation, result. Audit MUST NOT sửa/xóa qua review
  interface thông thường.

Chi tiết sanitization engine, log-injection program, formula injection, live ACL, secret
rotation, residency **không** mở backlog F006; kế thừa platform + untrusted-content rule
FR-PACKAGE-005.

### Functional Requirements — Events and F007 handoff

F006 MUST phát (schema version, tenant, correlation/causation, timestamp UTC):

- **`review.created`**: task ID/version, asset ID/version, proposal IDs, review type, priority,
  SLA due, created time.
- **`review.claimed` / `review.reassigned`**: task/version, actor, old/new assignment, reason
  khi reassign.
- **`review.context_requested`**: task/version, asset/version, proposal/claim IDs, missing
  information, reason, reviewer.
- **`review.decided`**: task/version, decision ID/action, asset/version, verified/rejected
  annotation IDs, reviewer, quorum status, publish eligibility.
- **`review.overdue`**: P2; task/version, SLA due, assignment/group, escalation target.

F006 MUST NOT phát `layer1.asset.published`. Publish-eligibility command/event là đầu vào
F007, không phải publication.

### Key Entities

- **ReviewTask**: một việc review gắn **đúng một** asset version và proposal bundle; chứa
  type, priority, SLA, fingerprints, status, version.
- **ReviewAssignment**: ai đang chịu trách nhiệm; claim/release/reassign không xóa lịch sử.
- **ReviewerEligibility**: kết quả kiểm tra tenant/role/domain/evidence/review type/
  maker-checker.
- **ReviewPolicy**: routing, required approval count, first-time verification, SLA (P2).
- **DecisionPackage**: read model cho reviewer; không phải bản sao proposal có thể sửa.
- **ReviewAction**: APPROVE, APPROVE_WITH_EDITS, REJECT, REQUEST_MORE_CONTEXT, REASSIGN.
- **ReviewDecision**: kết quả immutable của một lần decide (hoặc aggregate final khi quorum).
- **ReviewVote**: phiếu immutable cho maker-checker; P1 có thể 1-1 với decision.
- **FieldCorrection**: old/new/reason cho từng field; liên kết decision; không sửa proposal.
- **VerifiedAnnotation**: giá trị người xác nhận; liên kết decision, proposal gốc, evidence;
  version hóa.
- **ReviewReason**: lý do bắt buộc với edit/reject/more-context/reassign.
- **SLAStatus**: ON_TIME / DUE_SOON / OVERDUE.
- **QuorumStatus**: NOT_REQUIRED / PENDING / SATISFIED / CONFLICTED.
- **ReverificationLink**: nối task/decision/annotation cũ với re-review mới.
- **FeedbackRecord**: mẫu đánh giá an toàn sau decision (P2).
- **PublishEligibilityCommand**: tín hiệu F007 được phép publish; F006 không tự publish.
- **ReviewAuditEvent**: dấu vết actor/action/target/result.

Quan hệ: task → proposal bundle + asset version; proposal gốc immutable; decision tạo
corrections và annotation result; VerifiedAnnotation bắt buộc liên kết decision; standard
review một final decision hiệu lực; maker-checker nhiều vote immutable, một aggregate final.

## Success Criteria *(mandatory)*

### Measurable Outcomes

Slice P1 thành công khi:

- **SC-001**: 100% final decisions có actor, timestamp UTC, audit; reason có mặt khi action
  bắt buộc reason.
- **SC-002**: 100% verified annotations truy ngược được proposal, evidence, asset version và
  decision.
- **SC-003**: 0 proposal gốc bị ghi đè.
- **SC-004**: 0 reviewer ngoài tenant/domain/scope decide thành công.
- **SC-005**: 0 task tạo hai final decisions hiệu lực; 100% conflict version trả mã ổn định.
- **SC-006**: 100% APPROVE_WITH_EDITS có old/new/reason; 100% REJECT / REQUEST_MORE_CONTEXT
  / REASSIGN có reason.
- **SC-007**: 0 overdue task bị auto-approve; 0 stale task được approve.
- **SC-008**: F006 không gọi catalog publication và không tạo ProcessingPlan; sau final
  decision hợp lệ, publish-eligibility được tạo exactly-once-effective.
- **SC-009**: Steward hoàn thành happy path demo (mở task → xem package → approve hoặc
  edit/reject) trên gold fixture A hoặc B mà không cần OpenMetadata.
- **SC-010**: Gold fixtures A, B, D, E, G vượt integration; C và F vượt stale/conflict
  (không overwrite verified).

P2 / không gate slice đầu:

- Feedback 100% sau decision hoặc lý do không tạo được; 0 secret/raw restricted trong
  feedback.
- Restricted không publish-eligible trước quorum khi policy bật.
- Metric backlog/SLA/time-to-decision đầy đủ; p95 latency. Đây là số liệu khóa luận, **không**
  phải gate P1.

### Gold Fixtures

- **Fixture A — HR/Payroll approve with edits**: `ERP_DB.public.tbl_24`. F005: Domain HR,
  Payroll, purpose quản lý lương, Confidential, confidence 0.78, evidence Data Dictionary +
  SRS. Steward `APPROVE_WITH_EDITS` purpose thành “Quản lý lương, phụ cấp và bảo hiểm xã hội
  của nhân viên” với reason proposal chưa mô tả phụ cấp/BHXH. Kỳ vọng: proposal cũ không đổi;
  FieldCorrection old/new/reason; verified dùng purpose mới.
- **Fixture B — CRM PII review**: `CRM.public.customers`; `full_name` PERSONAL_NAME, `email`
  EMAIL, `phone` PHONE; sensitivity Confidential/Restricted theo policy. Route đúng reviewer;
  PII hiện với masked evidence. Maker-checker P2: chưa đủ hai approval thì không
  publish-eligible.
- **Fixture C — Conflict review**: verified Domain Finance vs proposal HR, HIGH. Priority
  HIGH; Finance không bị ghi đè; reviewer chọn giữ Finance, đổi HR, hoặc more context; đổi
  thì annotation version mới.
- **Fixture D — Reject**: Domain Sales, evidence không đủ. Reject có reason; không verified;
  decision/audit có rejection.
- **Fixture E — More context**: confidence thấp vì ContextPackage rỗng. REQUEST_MORE_CONTEXT
  phát `review.context_requested`; F006 không chạy F004/F005.
- **Fixture F — Stale evidence**: đang mở task, evidence có version mới. Submit bị chặn; STALE;
  không verified từ evidence cũ.
- **Fixture G — Concurrency**: hai reviewer, task version 3. Một thành công; một 409
  `REVIEW_VERSION_CONFLICT`.
- **Fixture H — SLA overdue (P2)**: SLA 48 giờ đã quá hạn. OVERDUE; `review.overdue`; không
  auto-approve.

## In Scope / Out of Scope

### In scope (slice đầu — sản phẩm)

- Tạo ReviewTask idempotent từ F005 output/routing.
- Queue theo tenant/domain; claim/reassign có eligibility + optimistic locking.
- Decision package: proposal, confidence, evidence ACL, conflict, diff.
- APPROVE, APPROVE_WITH_EDITS, REJECT, REQUEST_MORE_CONTEXT.
- Verified/rejected annotation; proposal immutability; field corrections.
- Concurrent exactly-one final decision; audit + outbox cùng quyết định.
- Freshness chặn approve stale.
- Publish-eligibility cho F007.
- Gold fixtures A–G (H là P2).
- Traceability L1-M08 BR01–BR06 (P1) và BR07–BR09 (P2 hoặc invariant tối thiểu).
- Reuse tenant/auth, error, audit, idempotency, UTC từ nền tảng.

### Explicitly deferred (không blocking F006 P1)

- Environment bootstrap, CI matrix mới, runbook production, support tooling.
- Timeout/retry/circuit-breaker hardening mới.
- Security hardening ngoài tenant/role/domain, evidence ACL tối thiểu, untrusted content-as-data,
  no-secret trong feedback/log.
- SLA engine đầy đủ, escalation admin, notification email/SMS/Slack.
- Maker-checker hai reviewer trên mọi Restricted (giữ contract).
- Feedback export dashboard / evaluation thesis đầy đủ.
- Full management UI; chỉ cần hành vi quan sát được qua interface review tối thiểu hoặc
  tương đương kiểm thử.

### Out of scope

- Semantic classification mới; gọi LLM; rule/glossary matching; parse/index/retrieve tài liệu.
- Source discovery; business record extraction.
- Glossary term creation/management.
- OpenMetadata publication; catalog reconciliation; ProcessingPlan.
- Layer 2 extraction/cleaning/entity resolution.
- Model retraining/fine-tuning tự động.
- Quyết định framework/component UI; tên class, bảng, folder.
- Implementation tasks (`plan`/`tasks`).

## Assumptions

- F005 đã tạo proposal, confidence, evidence, conflict, routing recommendation.
- F004 evidence có citation và access metadata.
- Tenant/auth/RBAC contract đã tồn tại; owner/steward/domain mapping seed được cho PoC.
- Glossary/domain/retention có stable ID.
- Event/outbox và optimistic concurrency contract từ F000 đủ dùng.
- Mọi thời gian lưu UTC ISO-8601.
- Standard task cần một reviewer; maker-checker Restricted do ReviewPolicy, mặc định tắt hoặc
  count=1 trên demo trừ khi bật rõ.
- F007 nhận publish-eligibility nhưng không chạy trong F006.
- NFR security/reliability/performance/observability đầy đủ của chương trình được **kế thừa**,
  không biến thành backlog harden riêng của F006.

### Dependencies

Proposal/classification reader; asset/version repository; evidence/context reader;
identity/authorization; ReviewPolicy; reviewer-domain assignment; audit writer; outbox;
controlled taxonomy readers; scheduler SLA (P2); feedback export contract (P2).

## Traceability

| L1-M08 | Ý nghĩa | Bao phủ F006 |
|--------|---------|--------------|
| BR01 | Tạo task theo routing policy | FR-TASK-001–005, US1, AC-001–AC-006 |
| BR02 | Gán reviewer có thẩm quyền | FR-ASSIGN-001–005, US2, AC-007–AC-013 |
| BR03 | Decision package | FR-PACKAGE-001–005, US3, AC-014–AC-019 |
| BR04 | Review actions | FR-ACTION-001–006, US4–US6, AC-020–AC-034 |
| BR05 | Field-level corrections | FR-ENRICH-*, FR-VERIFY-002, US5, AC-025–AC-029 |
| BR06 | Optimistic locking | FR-CONCURRENCY-001–004, US7, AC-035–AC-039, Fixture G |
| BR07 | SLA và escalation | FR-SLA-*, US8; P2 trừ no auto-approve P1 |
| BR08 | Feedback dataset | FR-FEEDBACK-*, US9, P2 |
| BR09 | Re-review khi stale | FR-STALE-*, US8, AC-018, AC-043–AC-045, Fixture F/C |
| AC01–AC08 (module) | Acceptance module | Đóng bởi AC-001+ trên US1–US7 (P1) và US8–US9 (P2); không overclaim SLA/quorum đầy đủ là P1 |

Cross-cutting: CR-01 (no secret) → FR-FEEDBACK-002, FR-PACKAGE-005; CR-04 (claim có
confidence/method/evidence/verification) → FR-PACKAGE-002, FR-VERIFY-001; CR-05 (không ghi
đè verified im lặng) → FR-VERIFY-003, FR-STALE-003, Fixture C; CR-09 (decision và
publish-eligibility đáng tin) → FR-CONCURRENCY-002–003, FR-EVENT; CR-10 (UTC) → timestamps.

## Definition of Done

F006 slice đầu hoàn thành khi:

- ReviewTask tạo idempotent từ F005 output.
- Queue lọc tenant/domain; claim/reassign có authorization + optimistic locking.
- Decision package hiện proposal, confidence, evidence (ACL), conflict, diff.
- APPROVE tạo verified annotation; proposal gốc không đổi.
- APPROVE_WITH_EDITS lưu corrections old/new/reason.
- REJECT không tạo verified; REQUEST_MORE_CONTEXT phát contract đúng; F006 không retrieve/LLM.
- Concurrent decisions một result hiệu lực.
- Stale evidence/asset/proposal chặn approve; overdue không auto-approve.
- Decision + annotation + audit + outbox atomic về nghiệp vụ.
- Unit tests policy/state/eligibility/concurrency (và SLA tối thiểu no-auto-approve) xanh.
- Contract tests F005 input và F007 publish-eligibility xanh.
- Integration gold A, B, D, E, G xanh; C và F xanh cho conflict/stale.
- Tenant isolation và audit tối thiểu xanh (reuse platform).
- Requirement → acceptance → test traceability cho P1.

Không đưa vào DoD slice đầu: environment/support, timeout/security hardening programs, UI
đầy đủ, SLA/escalation production, maker-checker hai người bắt buộc, evaluation dashboard,
OpenMetadata, ProcessingPlan, chọn stack UI.

## Constitution Check

- F006 ở Layer 1, module M08; không tách service mới.
- Producer ReviewTask/ReviewDecision/VerifiedAnnotation/PublishEligibility; consumer F007
  dùng public contract có version. F005 là producer input, không bị F006 ghi ngược proposal.
- Không ghi implementation stack vào spec.
- Provenance, version, no silent overwrite tuân Constitution VII.
- Human-governed AI: chỉ human decision hợp lệ tạo `VERIFIED`; LLM/F005 không tự verify.
- Agent/automated service không APPROVE thay người; không tool ngoài phạm vi review.
- Tenant/RBAC/audit kế thừa platform; safety nghiệp vụ (scope, immutability, concurrency,
  stale, no auto-approve) là P1; harden program là deferred.
