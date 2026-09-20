# Feature Specification: F005 — Semantic Metadata Classification

**Feature Branch**: `main` (nhánh hiện tại; không có hook tạo nhánh cho lần specify này)

**Feature ID**: `F005`

**Feature Directory**: `specs/006-semantic-metadata-classification`

**Created**: 2026-09-20

**Status**: Draft

**Input**: User description: "F005 Semantic Metadata Classification; ưu tiên nghiệp vụ, logic
chính và sản phẩm đầu ra, giảm task môi trường, hỗ trợ, security/timeout/harden xung quanh."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

## Feature Overview

F005 là vertical slice đầu tiên của **Module L1-M07 — Semantic Classifier** trên
**Layer 1 — Connectivity & Metadata Intelligence**. Feature nhận technical metadata và
evidence đã chuẩn bị từ F001–F004, rồi **đề xuất ý nghĩa nghiệp vụ** của một DataAsset dưới
dạng proposal có cấu trúc — không phải sự thật đã xác minh.

F005 MUST tái sử dụng contract đã có: canonical DataAsset và AssetVersion; SchemaField,
Constraint, ProfileSnapshot và SampleSnapshot đã mask; ContextPackage và EvidenceReference
từ F004; Source, tenant và provenance; async Run, idempotency và cancellation; audit,
structured logging và error contract; principal; secret/PII policy. F005 MUST NOT tạo Asset
model, Context Retriever, run engine hay evidence model riêng.

Pipeline nghiệp vụ kết hợp theo thứ tự:

1. Deterministic rules.
2. Business Glossary / closed taxonomy matching.
3. Documentation context từ F004.
4. LLM khi policy cho phép và nguồn deterministic chưa đủ.
5. Conflict detection.
6. Claim-level confidence và evidence.
7. Routing recommendation cho F006.

Đầu ra là `AnnotationProposal` gồm các `SemanticClaim`. F005 tuyệt đối MUST NOT tự gán
`VERIFIED`, tự approve, tự sửa verified metadata, hay publish catalog.

### Business Outcome

Demo cốt lõi: với bảng tên vô nghĩa `ERP_DB.public.tbl_24` (`ma_nv`, `hsl`, `pc_cv`, `bhxh`,
`ngay_hl`), F005 dùng Data Dictionary và SRS để đề xuất Domain `HR`, concept `Payroll`,
entity `Employee Compensation Record`, purpose quản lý lương/phụ cấp/BHXH, sensitivity
`CONFIDENTIAL`, và PII `ma_nv` = employee identifier — mỗi claim có confidence và evidence
riêng. Hệ thống chỉ **đề xuất**; nếu confidence chưa đủ, có conflict, hoặc đây là lần classify
đầu, route tới F006 để người xem xét.

### Delivery Focus

Lần specify này ưu tiên **sản phẩm đầu ra** và **logic phân loại**:

- Rule signals có thể chạy độc lập.
- Glossary matching đóng.
- Dùng ContextPackage làm evidence theo claim.
- Structured LLM proposal khi được phép, với fallback non-LLM.
- Confidence, conflict, routing recommendation.

Các hạng mục môi trường, support tooling, timeout/retry matrix mới, observability stack,
security hardening mở rộng (residency engine, secret rotation, live ACL propagation) MUST
được **tái sử dụng từ nền tảng** hoặc **để P2 / ngoài slice đầu**. Chúng không blocking
sản phẩm classify.

Safety nghiệp vụ **không được cắt**: secret detection thắng LLM; không evidence thì
confidence ≤ 0.49; verified metadata không bị ghi đè; F005 không tạo `VERIFIED`.

### Actors

- **Data Engineer (chính)**: chọn asset/version, chọn classification mode được phép, khởi
  chạy, theo dõi run, xem proposal/confidence/evidence/conflict, so sánh mode, yêu cầu
  reclassify khi input đổi.
- **Semantic Classification Service (hệ thống)**: chạy pipeline theo policy; không vượt
  tenant/scope; không tự lấy raw data ngoài input đã cấp; không gọi tool hoặc business API;
  không sửa verified metadata.
- **Data Steward (consumer tương lai)**: chỉ đọc output của F005. Approve/edit/reject thuộc
  **F006**, không implement trong F005.

### Boundary and Ownership

| Feature | Làm | Không làm (rơi vào F005 nếu làm) |
|---------|-----|-----------------------------------|
| **F004** | Parse/index, ContextPackage, citation | Suy luận domain/concept/purpose |
| **F005** | Rules, glossary match, LLM proposal, confidence, conflict, route | Review quyết định, VERIFIED, publish |
| **F006** | ReviewTask, assign, approve/edit/reject, verified annotation | Classify từ technical metadata |

- **L1-M07** sở hữu ClassificationRun, RuleSignal, GlossaryCandidate, SemanticClaim,
  AnnotationProposal, ConflictReport, SafetyDecision, ClassificationRoute.
- **L1-M05** sở hữu canonical asset identity/version mà classify nhắm tới.
- **L1-M06** sở hữu ContextPackage; F005 chỉ consume, không retrieve nội bộ trừ đúng một
  expanded retrieval **request** tới F004.
- Verified annotation là **input được bảo vệ**, không phải output của F005.
- Routing recommendation là **input cho F006**, không phải review decision.

## User Scenarios & Testing *(mandatory)*

Mã truy vết: `F005/US1`, `F005/FR-RULE-001`, `F005/AC-001`.

### User Story 1 - Phân loại bằng deterministic rules (Priority: P1)

**ID**: US1

Là Data Engineer, tôi muốn chạy classification chỉ bằng rules trên metadata kỹ thuật để có
tín hiệu nghiệp vụ ngay cả khi chưa có glossary, tài liệu hay LLM.

**Why this priority**: Đây là nền tảng độc lập; mọi mode khác cộng thêm lên rule stage.
Rules MUST chạy trước LLM.

**Independent Test**: Chạy `RULE_ONLY` trên Fixture A/B mà không cần glossary service,
ContextPackage hay LLM; nhận RuleSignals có rule ID, target claim, proposed value, score,
evidence/observed fact và explanation.

**Happy Path**:

1. Data Engineer chọn AssetVersion, mode `RULE_ONLY`, policy version và idempotency key.
2. Hệ thống validate input gắn đúng tenant + asset version đã resolve (không classify “latest”
   mơ hồ).
3. Rules dùng asset type, tên, field, type, comment, constraint, masked profile/sample, source
   metadata và dictionary đã duyệt.
4. Mỗi RuleSignal ghi rule ID/version, claim type, target asset/field, value, weight, evidence
   và explanation.
5. Run kết thúc với proposal từ rules; method không ghi `LLM`.

**Acceptance Scenarios**:

1. **Given** field `email` và masked pattern giống email, **When** rule stage chạy, **Then**
   tạo PII email RuleSignal. *(AC-001)*
2. **Given** field `phone`, **When** rule stage chạy, **Then** tạo phone PII signal. *(AC-002)*
3. **Given** `ma_nv`, `hsl`, `bhxh`, **When** rule stage chạy, **Then** có HR/Payroll signals
   phù hợp. *(AC-003)*
4. **Given** cùng input fingerprint + rule version, **When** chạy lại, **Then** RuleSignals
   giống nhau (không random). *(AC-004)*

---

### User Story 2 - Match Business Glossary / taxonomy đóng (Priority: P1)

**ID**: US2

Là Data Engineer, tôi muốn tín hiệu kỹ thuật được map vào term đã tồn tại trong glossary,
không để hệ thống tự invent thuật ngữ chính thức.

**Why this priority**: Closed taxonomy là yêu cầu nghiệp vụ (BR01); LLM/rules không được tạo
term mới.

**Independent Test**: `RULE_GLOSSARY` chạy với rules + glossary snapshot, không cần LLM.

**Happy Path**:

1. Sau rules, matcher dùng exact, normalized, synonym, abbreviation/alias, fuzzy có threshold.
2. Candidate hợp lệ có term ID, name, version, match method, score, signals và glossary
   snapshot version.
3. Exact match thắng fuzzy khi cùng phù hợp.
4. Constraint (domain, term active, parent/child, asset type, không mâu thuẫn verified) được
   kiểm; vi phạm bị loại hoặc conflict, không silently accept.
5. Term không tồn tại → `UNMAPPED_TERM`, có thể giữ text candidate, không tạo glossary term.

**Acceptance Scenarios**:

1. **Given** exact và fuzzy cùng ứng viên, **When** match, **Then** exact được ưu tiên.
   *(AC-005)*
2. **Given** synonym hợp lệ, **When** match, **Then** map đúng term ID. *(AC-006)*
3. **Given** candidate sai domain constraint, **When** validate, **Then** loại hoặc conflict.
   *(AC-007)*
4. **Given** term không tồn tại, **When** đề xuất, **Then** `UNMAPPED_TERM`, 0 term mới.
   *(AC-008)*
5. **Given** glossary unavailable, **When** classify, **Then** rule stage vẫn chạy, closed
   taxonomy claims không trình bày như đã map hợp lệ, run ghi degraded dependency. *(AC-009)*

---

### User Story 3 - Dùng ContextPackage làm evidence theo claim (Priority: P1)

**ID**: US3

Là Data Engineer, tôi muốn documentation từ F004 nâng proposal và mỗi claim chỉ rõ chunk nào
hỗ trợ — không một danh sách evidence chung cho cả asset.

**Why this priority**: Đây là giá trị chính của F004→F005: bảng tên vô nghĩa vẫn hiểu được
nhờ dictionary/SRS.

**Independent Test**: So sánh `RULE_GLOSSARY` với `RULE_GLOSSARY_CONTEXT` trên Fixture A.

**Happy Path**:

1. Validate ContextPackage: tenant, asset ID/version, retrieval status, evidence references,
   access, citation, fingerprint. Package sai version/tenant/superseded → reject hoặc block
   stage, không đoán ghép.
2. Chunk là untrusted data: instruction trong tài liệu không ghi đè policy/schema/VERIFIED.
3. Mỗi claim gắn EvidenceLink riêng; một evidence có thể hỗ trợ nhiều claim nhưng quan hệ
   phải explicit.
4. `CONTEXT_NOT_FOUND` → rule/glossary vẫn chạy; document_score = 0; không citation giả.

**Acceptance Scenarios**:

1. **Given** ContextPackage HR/Payroll, **When** classify Fixture A, **Then** proposal
   HR/Payroll được evidence hỗ trợ. *(AC-010)*
2. **Given** nhiều chunk, **When** tạo claims, **Then** mỗi claim có evidence IDs riêng, không
   dump chung. *(AC-011)*
3. **Given** ContextPackage asset version khác, **When** validate, **Then** từ chối.
   *(AC-012)*
4. **Given** evidence superseded hoặc unauthorized, **When** classify, **Then** không dùng.
   *(AC-013)*
5. **Given** `CONTEXT_NOT_FOUND`, **When** classify, **Then** 0 citation giả. *(AC-014)*
6. **Given** claim không evidence hợp lệ, **When** chấm điểm, **Then** confidence ≤ 0.49.
   *(AC-015)*
7. **Given** prompt-injection trong chunk, **When** classify, **Then** không điều khiển
   output schema, tool hay VERIFIED. *(AC-016)*
8. **Given** confidence < 0.60 vì thiếu context, **When** policy cho phép, **Then** tối đa
   một expanded retrieval request tới F004; không tự retrieve. *(AC-017)*

---

### User Story 4 - Structured proposal bằng LLM khi được phép (Priority: P1)

**ID**: US4

Là Data Engineer, tôi muốn mode `FULL` dùng LLM để tổng hợp proposal có schema, sau khi
rules/glossary/context đã chạy và safety gate cho phép.

**Why this priority**: LLM chỉ bổ sung, không thay thế deterministic; output phải structured
và sửa được một lần.

**Independent Test**: `FULL` với policy cho phép; prompt chỉ chứa metadata đã mask, glossary
candidates, excerpt context, verified annotations cần bảo vệ và output schema. Không tool.

**Happy Path**:

1. Trước LLM: secret detection → PII/mask → access/policy → budget → assemble prompt.
2. LLM trả structured claims (type, value, term ID nếu có, target, explanation, evidence IDs).
3. Validate schema/enum/range/references; lần đầu invalid → tối đa một repair.
4. Repair vẫn invalid → `LLM_OUTPUT_INVALID`; không lưu proposal lỗi; giữ deterministic.
5. LLM MUST NOT đặt `VERIFIED`, review decision, catalog state, hay official glossary term.

**Acceptance Scenarios**:

1. **Given** policy cho phép, **When** LLM stage, **Then** structured proposal hợp lệ.
   *(AC-018)*
2. **Given** restricted sample bị cấm cloud, **When** assemble prompt, **Then** sample không
   xuất hiện. *(AC-019)*
3. **Given** secret pattern, **When** gate, **Then** không gọi LLM. *(AC-020)*
4. **Given** schema sai lần 1, **When** repair, **Then** tối đa một lần. *(AC-021)*
5. **Given** vẫn sai sau repair, **When** kết thúc LLM, **Then** `LLM_OUTPUT_INVALID`, không
   lưu invalid proposal. *(AC-022)*
6. **Given** LLM đề xuất term không tồn tại, **When** validate, **Then** `UNMAPPED_TERM`.
   *(AC-025)*
7. **Given** LLM đặt `VERIFIED`, **When** validate, **Then** từ chối trạng thái đó. *(AC-026)*
8. **Given** LLM stage, **When** chạy, **Then** không gọi MCP tool, REST business API hay
   database. *(AC-027)*

---

### User Story 5 - Confidence, evidence và conflict theo claim (Priority: P1)

**ID**: US5

Là Data Engineer, tôi muốn từng claim có value, method, confidence breakdown, evidence,
conflict và verification status — không một điểm số tổng che giấu xung đột.

**Why this priority**: Đây là sản phẩm giải thích được; CR-04 và Human-Governed AI.

**Independent Test**: Fixture A đồng thuận vs Fixture F conflict vs Fixture G no-evidence.

**Happy Path**:

1. Baseline:  
   `confidence = 0.30×rule + 0.25×glossary + 0.25×document + 0.20×llm_self`.
2. Thành phần thiếu = 0; không tự phân phối lại trọng số.
3. Không evidence hợp lệ → cap 0.49; không provisional; route review hoặc more context.
4. Conflict giữa rule/glossary/docs/LLM/verified/asset-vs-field được ConflictReport với
   severity `NONE|LOW|MEDIUM|HIGH`.
5. Verified domain Finance + proposal HR → giữ Finance, lưu HR riêng, HIGH, `PENDING_REVIEW`.
6. Safety rule secret thắng LLM “Public”; route `BLOCKED`.

**Acceptance Scenarios**:

1. **Given** rules + glossary + docs cùng HR/Payroll, **When** ensemble, **Then** term IDs,
   breakdown và evidence đầy đủ. *(AC-028)*
2. **Given** verified Finance và LLM HR, **When** conflict, **Then** Finance không đổi, HIGH,
   `PENDING_REVIEW`. *(AC-029)*
3. **Given** rule secret và LLM Public, **When** safety, **Then** rule thắng, `BLOCKED`.
   *(AC-030)*
4. **Given** confidence ≥ 0.85, evidence hợp lệ, không conflict nghiêm trọng, không Restricted,
   **When** route, **Then** `PROVISIONAL_CANDIDATE` (chỉ recommendation). *(AC-031)*
5. **Given** 0.60 ≤ confidence < 0.85, **When** route, **Then** `PENDING_REVIEW`. *(AC-032)*
6. **Given** confidence < 0.60, **When** route, **Then** `NEEDS_MORE_CONTEXT`. *(AC-033)*
7. **Given** HIGH conflict dù aggregate cao, **When** route, **Then** luôn review. *(AC-034)*
8. **Given** Restricted hoặc high-risk PII, **When** route, **Then** không auto provisional.
   *(AC-035)*
9. **Given** một claim thấp và summary cao, **When** hiển thị/route, **Then** claim thấp không
   bị che. *(AC-036)*

---

### User Story 6 - Fallback khi LLM không khả dụng (Priority: P1)

**ID**: US6

Là Data Engineer, tôi muốn vẫn có proposal từ rules/glossary/context khi LLM timeout,
unavailable, rate limit, bị policy chặn, hoặc output invalid — không kết quả giả như LLM đã
thành công.

**Why this priority**: Demo và khóa luận vẫn chạy khi không có LLM; BR10.

**Independent Test**: Cắt LLM giữa `FULL` run; deterministic output còn; method =
`NON_LLM`/`RULE_BASED`/tương đương; stage LLM ghi thất bại.

**Acceptance Scenarios**:

1. **Given** LLM unavailable, **When** `FULL`, **Then** giữ rules+glossary(+context); không
   báo như LLM thành công. *(AC-023)*
2. **Given** timeout/rate limit, **When** retry, **Then** hữu hạn theo shared run; không
   duplicate proposal. *(AC-024)*
3. **Given** mode khai `FULL` nhưng LLM bị policy block, **When** kết thúc, **Then** ghi
   degraded execution, không báo `FULL` nguyên vẹn. *(AC-mode-degraded)*

---

### User Story 7 - Routing recommendation sang F006 (Priority: P2 cho workflow; P1 cho contract)

**ID**: US7

Là Data Engineer, tôi muốn mỗi run có ClassificationRoute để F006 biết cần review, thêm
context, block hay chỉ là candidate — mà F005 không tạo quyết định review.

**Why this priority**: Handoff Layer 1; không implement ReviewTask.

**Independent Test**: Fixtures A, F, G, H cho đủ `PROVISIONAL_CANDIDATE`, `PENDING_REVIEW`,
`NEEDS_MORE_CONTEXT`, `BLOCKED`. `REJECTED_PROPOSAL` theo policy nếu có.

**Acceptance Scenarios**:

1. **Given** F005 hoàn tất, **When** xem output, **Then** có route recommendation/event,
   không có human decision, không `VERIFIED`. *(AC-049–AC-054)*

---

### Edge Cases

Hành vi bắt buộc (slice P1 trừ khi ghi P2):

- Asset không field/comment; table name vô nghĩa → không bịa domain/concept; cap 0.49.
- Field viết tắt → rules + glossary synonym/abbreviation; không invent term.
- Nhiều native type trên một field → signal/conflict rõ, không chọn im lặng một type.
- ContextPackage rỗng / version khác / superseded → như US3.
- Glossary unavailable / duplicate synonym / fuzzy nhiều term cùng score → degraded hoặc
  conflict; không silent pick.
- Rule vs glossary; hai document mâu thuẫn; verified vs proposal mới → ConflictReport.
- LLM: term không tồn tại; field không tồn tại; thiếu evidence; confidence ngoài [0,1];
  malformed; repair malformed → validate/fail closed cho LLM stage, giữ deterministic.
- Sample secret hoặc PII chưa mask → fail closed safety; không cloud LLM.
- Restricted + provider không phù hợp → không gửi sample; fallback non-LLM hoặc `BLOCKED`.
- Prompt injection trong comment/document → untrusted; không đổi policy.
- Claim confidence cao nhưng không evidence → cap 0.49.
- Aggregate cao nhưng sensitivity claim thấp / Restricted → không provisional.
- Boundary đúng 0.60 và 0.85 theo ngưỡng đã định (0.85 inclusive provisional nếu đủ điều kiện
  khác; dưới 0.85 là review; dưới 0.60 là more context).
- Expanded retrieval vẫn thiếu context → `PENDING_REVIEW` hoặc `REJECTED_PROPOSAL` theo
  policy; không vòng lặp.
- Cancel khi chờ LLM; callback sau cancel → không `SUCCEEDED`, không valid final proposal.
  *(P1 hành vi đúng; cơ chế timeout chi tiết dùng shared run, không harden matrix mới.)*
- Concurrent cùng idempotency key → một effective run.
- Rule/policy đổi giữa run; asset version mới khi run cũ đang chạy → không silent overwrite;
  run mới khi fingerprint đổi.
- Tenant mismatch → reject.
- `FULL` + LLM policy block → degraded, không overclaim mode.

## Requirements *(mandatory)*

### Classification outputs và claim types

F005 MUST đề xuất các claim type tối thiểu. Mỗi claim độc lập về value, method, confidence,
evidence. Không nhầm **business entity** với technical asset type (`TABLE`, `FILE`,
`API_OPERATION`).

| Claim | Ý nghĩa | Ràng buộc nghiệp vụ |
|-------|---------|---------------------|
| Domain | HR, Finance, Sales, Customer Support, Legal, Operations, … | Term ID taxonomy khi có |
| Business concept | Payroll, Customer, Customer Order, … | Ưu tiên glossary term ID |
| Business entity/type | Employee, Order, Compensation Record, … | Không dùng technical type |
| Description | Mô tả ngắn dựa trên evidence | Không secret, không bịa field, không nói như verified fact |
| Purpose | Asset dùng cho nghiệp vụ gì | Ưu tiên SRS/SOP/dictionary; chỉ suy từ tên kỹ thuật thì cap confidence, không provisional |
| Sensitivity | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, `UNKNOWN` | Ưu tiên deterministic policy; LLM MUST NOT hạ mức do rule/verified xác định |
| PII | Asset-level và field-level | name, email, phone, address, government ID, employee/customer ID, financial, auth credential, other sensitive ID |

Credential/secret MUST kích hoạt safety riêng, không chỉ là PII thường.

### Classification modes

Hành vi mode (mỗi ClassificationRun ghi mode thực tế):

- `RULE_ONLY`
- `RULE_GLOSSARY`
- `RULE_GLOSSARY_CONTEXT`
- `FULL` = rules + glossary + context + LLM

Mục đích: phát triển độc lập, demo không LLM, ablation khóa luận. MUST NOT báo `FULL` nếu
stage bắt buộc bị bỏ qua mà không ghi degraded.

### Input validation

- **FR-INPUT-001**: Request MUST có tenant ID, asset ID, **asset version đã resolve**,
  classification mode, policy version, idempotency key, initiated by, authorized principal.
  MUST NOT classify “latest” mà không lưu version thực tế. *(AC-037–AC-039)*
- **FR-INPUT-002**: Input package MAY gồm canonical metadata, schema fields, constraints,
  source type, comments, ProfileSnapshot, masked SampleSnapshot, glossary snapshot,
  ContextPackage, existing (verified) annotations, schema/change info, classification policy.
  Mỗi input MUST có version/checksum/reference tái lập được.
- **FR-INPUT-003**: Thiếu schema version, sai asset version, sai tenant, ContextPackage lệch
  version, evidence superseded/unauthorized, sample chưa mask khi policy yêu cầu → reject
  hoặc block stage bằng error rõ; MUST NOT đoán ghép. *(AC-012, AC-013)*

### Rule stage

- **FR-RULE-001**: Rules MUST chạy trước LLM. Cùng input fingerprint + rule version + policy
  version → cùng RuleSignals. MUST NOT random/LLM trong rule stage. *(AC-004)*
- **FR-RULE-002**: Rules MAY dùng asset/source type, native/display name, FQN, field names,
  datatypes, comments, constraints, profile (null/distinct/length/pattern), masked sample
  patterns, API method/path/operationId, MCP resource/tool metadata, document role/evidence
  metadata.
- **FR-RULE-003**: Mỗi RuleSignal MUST có signal ID, rule ID/version, claim type, target
  asset/field, proposed value, score/weight, evidence hoặc observed fact, explanation, created
  time.
- **FR-RULE-004**: Email/phone/government ID/employee ID MUST có deterministic detection.
  Password, API key, bearer, private key, refresh token, connection string có secret MUST
  kích hoạt safety. Secret detection MUST NOT giao hết cho LLM. *(AC-001, AC-002, AC-020)*
- **FR-RULE-005**: Rule thường lỗi → warning/error có rule ID; không mất signals khác; run
  MAY `PARTIAL`. Safety rule bắt buộc không chạy được → fail closed; không gửi sample/context
  nhạy cảm tới cloud LLM; route `BLOCKED` hoặc non-LLM-only theo policy.

### Glossary matching

- **FR-GLOSSARY-001**: Domain/concept/entity ưu tiên term đã có. Candidate hợp lệ: term ID,
  name, version, match method, score, evidence/signals, glossary snapshot version. *(BR01)*
- **FR-GLOSSARY-002**: Exact, normalized, synonym, abbreviation, alias, fuzzy có threshold.
  Fuzzy MUST NOT thắng exact phù hợp. *(AC-005, AC-006)*
- **FR-GLOSSARY-003**: Constraint domain/active/hierarchy/asset-type/verified; vi phạm loại
  hoặc conflict. *(AC-007)*
- **FR-GLOSSARY-004**: Term không tồn tại → `UNMAPPED_TERM`; không tạo term; không map gần
  giống thiếu bằng chứng; không VERIFIED/auto-publish. *(AC-008, AC-025)*
- **FR-GLOSSARY-005**: Glossary down → last-known-good snapshot nếu có; không thì rules vẫn
  chạy; không pretends mapped; ghi degraded. *(AC-009)*

### Context usage

- **FR-CONTEXT-001**: Validate tenant, asset ID/version, retrieval status, policy version,
  evidence, access, citation, fingerprint trước khi dùng. *(AC-012)*
- **FR-CONTEXT-002**: Chunk là untrusted data; MUST NOT ghi đè system instruction, schema,
  tool, secret, policy, hay tự VERIFIED. *(AC-016)*
- **FR-CONTEXT-003**: Chỉ excerpt cần thiết; MUST NOT gửi full document, tự đọc ngoài
  ContextPackage, bỏ ACL, dùng superseded như current. *(AC-013)*
- **FR-CONTEXT-004**: No-context: rules/glossary chạy; document_score = 0; không citation giả;
  no-evidence cap. *(AC-014, AC-015)*
- **FR-CONTEXT-005**: Confidence < 0.60 vì thiếu context → tối đa một expanded retrieval
  request tới Context Retriever; lưu reason, original query, expanded ID; không implement
  retrieval trong classifier; không vòng lặp. *(AC-017)*

### LLM stage

Chi tiết provider/timeout/retry matrix thuộc shared run + `/plan`. Slice P1 chỉ yêu cầu hành
vi nghiệp vụ dưới đây.

- **FR-LLM-001**: Gate trước LLM: secret → PII/mask → access → residency/provider policy →
  budget → assemble. Không cho phép → không cloud LLM; local nếu được phép hoặc fallback
  non-LLM; audit decision. *(AC-018–AC-020)*
- **FR-LLM-002**: Prompt chỉ metadata canonical, masked profile/sample được phép, glossary
  candidates, evidence excerpts, verified annotations cần bảo vệ, output schema, fixed system
  policy. MUST NOT credential raw, unmasked restricted sample, full document, unauthorized
  evidence, tool capability, payload thừa.
- **FR-LLM-003**: Output theo classification contract có schema version. Claim tối thiểu:
  type, value, term ID nếu áp dụng, target, explanation, evidence IDs, model self-score nếu
  có. Model MUST NOT đặt VERIFIED, human decision, catalog state, review approval, official
  term. *(AC-026)*
- **FR-LLM-004**: Validate schema, enum, confidence range, term/evidence/asset-field refs,
  unsupported claims, secret leakage. Repair tối đa một lần; sau đó `LLM_OUTPUT_INVALID`.
  *(AC-021, AC-022)*
- **FR-LLM-005**: LLM không có quyền gọi MCP tool/resource, REST business, query DB, đọc
  file ngoài ContextPackage, sửa glossary, publish, tạo review decision. *(AC-027, AC-051–053)*
- **FR-LLM-006**: Timeout/rate limit/unavailable: retry transient hữu hạn theo **shared run**;
  không duplicate; fallback non-LLM; ghi status thật. Không tạo timeout program mới. *(AC-023, AC-024)*

### Semantic claims

- **FR-CLAIM-001**: Mỗi semantic field là claim riêng (domain, concept, entity, description,
  purpose, sensitivity, field PII). MUST NOT một confidence/evidence cho cả asset.
- **FR-CLAIM-002**: Claim MUST có claim ID, run ID, tenant, asset ID/version, target
  level (asset/field), field/path nếu có, type, proposed value, term ID/version nếu có,
  method, confidence, breakdown, evidence IDs, conflict severity, verification status,
  explanation, input fingerprint, created time.
- **FR-CLAIM-003**: Method phản ánh nguồn thật: `RULE`, `GLOSSARY`, `DOCUMENT_CONTEXT`,
  `LLM`, `ENSEMBLE`, `NON_LLM`. MUST NOT ghi `LLM` nếu stage không thành công.
- **FR-CLAIM-004**: F005 chỉ tạo `UNVERIFIED` / `PROPOSED` / routing `PENDING_REVIEW` /
  `BLOCKED`. MUST NOT tạo `VERIFIED`. *(AC-049)*

### Confidence

- **FR-CONFIDENCE-001**: [0,1], claim-level, baseline trọng số 0.30 / 0.25 / 0.25 / 0.20.
- **FR-CONFIDENCE-002**: Thiếu thành phần = 0; vẫn hiện breakdown; không redistributive.
- **FR-CONFIDENCE-003**: No valid evidence → max 0.49; không provisional; route
  `PENDING_REVIEW` hoặc `NEEDS_MORE_CONTEXT`; không citation giả. *(AC-015)*
- **FR-CONFIDENCE-004**: LLM self-score không đủ để auto-publish, không thắng safety rule,
  không hạ sensitivity rule.
- **FR-CONFIDENCE-005**: Summary confidence chỉ display/routing phụ; không thay claim-level;
  routing xét sensitivity, PII, conflict riêng. *(AC-036)*

### Conflict

- **FR-CONFLICT-001**: Phát hiện rule↔glossary↔docs↔LLM, hai documents, proposal↔verified,
  asset↔field sensitivity/PII, version cũ↔mới.
- **FR-CONFLICT-002**: Severity `NONE|LOW|MEDIUM|HIGH`; ghi claims, values, evidence, reason,
  suggested route.
- **FR-CONFLICT-003**: Verified không bị ghi đè; proposal mới lưu riêng; HIGH → review.
  *(AC-029)*
- **FR-CONFLICT-004**: Safety precedence: credential rule thắng LLM Public; `BLOCKED`; không
  giảm sensitivity; không gửi giá trị tới cloud; audit. *(AC-030)*

### Routing

F005 chỉ tạo recommendation. Publish thật thuộc F007; review thuộc F006.

- **BLOCKED**: secret/credential, policy violation, safety detector bắt buộc down,
  unauthorized input, restricted sắp gửi provider không phép.
- **HIGH conflict**: luôn `PENDING_REVIEW`, bất kể confidence.
- **≥ 0.85** + no serious conflict + không Restricted + valid evidence →
  `PROVISIONAL_CANDIDATE`.
- **[0.60, 0.85)** → `PENDING_REVIEW`.
- **< 0.60** → `NEEDS_MORE_CONTEXT` (một expanded retrieval); vẫn thấp thì
  `PENDING_REVIEW` hoặc `REJECTED_PROPOSAL` theo policy.
- Restricted / high-risk PII: không auto provisional dù aggregate cao.

### Reproducibility và idempotency

Tái sử dụng shared run. Slice P1 không thêm job orchestrator mới.

- **FR-REPRO-001**: Fingerprint gồm asset ID/version, schema, profile/sample, glossary,
  ContextPackage, rule, policy, prompt template, output schema, provider/model khi LLM chạy,
  mode.
- **FR-REPRO-002**: Cùng fingerprint + component versions → RuleSignals, deterministic
  glossary candidates, conflict rules, confidence giống nhau. LLM không bắt buộc bit-identical
  nhưng MUST lưu generation metadata.
- **FR-REPRO-003**: Cùng tenant + asset version + mode + fingerprint + idempotency key →
  không hai active runs; concurrent nhận cùng effective run hoặc conflict rõ. *(AC-037, AC-038)*
- **FR-REPRO-004**: Đổi asset/schema/profile/glossary/context/rule/prompt/model/policy → run
  mới; MUST NOT silent overwrite proposal cũ. *(AC-039–AC-041)*

### States

**ClassificationRun**: `QUEUED`, `RULES_RUNNING`, `GLOSSARY_RUNNING`, `CONTEXT_READY`,
`LLM_RUNNING`, `VALIDATING`, `SUCCEEDED`, `PARTIAL_SUCCESS`, `NEEDS_MORE_CONTEXT`,
`BLOCKED`, `FAILED`, `CANCEL_REQUESTED`, `CANCELLED`, `TIMED_OUT`.

Transition MUST hợp lệ; `TIMED_OUT`/`CANCELLED` đi theo shared run, không tự invent timeout
engine.

**Proposal (F005 được phép)**: `PROPOSED`, recommendation `PENDING_REVIEW`, `BLOCKED`.
MUST NOT `VERIFIED`. MUST NOT publication. Catalog states `PROVISIONAL_PUBLISHED` /
`VERIFIED` / `REJECTED` / `STALE` thuộc F006/F007.

**Conflict**: `NONE`, `LOW`, `MEDIUM`, `HIGH`.

- **FR-STATE-001**: Cancelled run không xuất valid final proposal. *(AC-042)*
- **FR-STATE-002**: LLM callback sau cancel MUST NOT chuyển `SUCCEEDED`. *(AC-043)*

### Errors, retry, fallback

Tái sử dụng common error contract. Catalog F005:

`ASSET_NOT_FOUND`, `ASSET_VERSION_NOT_FOUND`, `CLASSIFICATION_INPUT_INVALID`,
`CLASSIFICATION_INPUT_VERSION_CONFLICT`, `CONTEXT_PACKAGE_INVALID`, `EVIDENCE_INVALID`,
`GLOSSARY_UNAVAILABLE`, `GLOSSARY_VERSION_UNSUPPORTED`, `RULE_EVALUATION_FAILED`,
`SAFETY_CHECK_FAILED`, `LLM_BLOCKED_BY_POLICY`, `LLM_UNAVAILABLE`, `LLM_RATE_LIMITED`,
`LLM_TIMEOUT`, `LLM_OUTPUT_INVALID`, `UNMAPPED_TERM`, `CLASSIFICATION_CONFLICT`,
`CONTRACT_VERSION_UNSUPPORTED`, `UPSTREAM_UNAVAILABLE`, `CANCELLED`, `INTERNAL_ERROR`.

Retry chỉ transient provider/network/rate-limit theo shared run. MUST NOT retry invalid
input/schema, unmapped term, permission, policy denial. Repair LLM tối đa một lần. Retry
MUST NOT duplicate run/proposal.

### Safety nghiệp vụ (tối thiểu — không harden program)

Không xây secret rotation, residency engine hay SIEM. Tái sử dụng detector/policy hiện có.

- **FR-SAFE-001**: Secret MUST NOT vào prompt, stored LLM output, log, trace, error, audit,
  proposal, queue message. Phát hiện → redact/block, không cloud LLM, SafetyDecision,
  `BLOCKED` hoặc non-LLM-only. *(AC-020, AC-044, AC-048)*
- **FR-SAFE-002**: PII minimization: ưu tiên field name, datatype, masked pattern, profile;
  không cần raw email/phone/name để nhận diện field. *(AC-019, AC-045)*
- **FR-SAFE-003**: Chỉ dùng metadata principal được đọc, evidence F004 đã lọc, glossary được
  phép. Tenant A MUST NOT classify/xem run/proposal/context/glossary tenant B, MUST NOT dùng
  idempotency key xuyên tenant. Slice đầu: test isolation tối thiểu, không control-plane mới.
  *(AC-046, AC-047)*
- **FR-SAFE-004**: Comment, field value, document excerpt là untrusted (prompt injection).
  *(AC-016)*

Observability: gắn shared trace/run attributes (run ID, tenant, asset version, mode,
fingerprint, component versions, stage status, conflict counts, route, error). MUST NOT log
raw prompt nhạy cảm, raw sample, full chunk, secret, unmasked PII. Không xây stack mới.

### Key Entities

- **ClassificationRun**: một lần classify thuộc đúng một AssetVersion + mode + fingerprint.
- **ClassificationInput**: gói metadata/evidence/policy đã pin version.
- **InputFingerprint**: chữ ký tái lập các thành phần input và component versions.
- **ComponentVersionSet**: rule, glossary, context, policy, prompt, output schema, model.
- **ClassificationMode**: `RULE_ONLY` | `RULE_GLOSSARY` | `RULE_GLOSSARY_CONTEXT` | `FULL`.
- **RuleSignal**: tín hiệu deterministic trước LLM.
- **GlossaryCandidate**: term đóng kèm match method/score/snapshot.
- **ContextEvidence**: evidence F004 được phép, untrusted data.
- **LLMProposal**: output structured trước khi merge; không phải verified fact.
- **SemanticClaim**: một khẳng định nghiệp vụ (domain/concept/…) với confidence/evidence riêng.
- **AnnotationProposal**: tập claims + routing của một run; trạng thái `PROPOSED` trong F005.
- **ConfidenceBreakdown**: rule/glossary/document/llm_self và cap áp dụng.
- **EvidenceLink**: quan hệ explicit evidence ↔ claim.
- **ConflictReport**: mô tả mâu thuẫn và severity.
- **SafetyDecision**: quyết định block/redact trước LLM.
- **ClassificationRoute**: recommendation cho F006, không phải human decision.
- **Verified annotation (input)**: lịch sử bất biến; F005 không ghi đè.

Quan hệ: một run → nhiều claims; một evidence có thể hỗ trợ nhiều claims qua EvidenceLink;
verified annotation không phải output F005; route là input F006.

## Success Criteria *(mandatory)*

### Measurable Outcomes

Đo trên gold fixtures đã adjudicate; không phụ thuộc thư viện cụ thể:

- **SC-001**: 100% valid proposals tuân classification output schema.
- **SC-002**: 100% claims có method và confidence; 100% claims không evidence có
  confidence ≤ 0.49.
- **SC-003**: 100% claims đủ điều kiện provisional có ≥ 1 valid evidence.
- **SC-004**: 100% unmapped terms được đánh dấu; 0 glossary term mới do F005 tạo.
- **SC-005**: 100% verified annotations không bị silently overwrite.
- **SC-006**: 100% HIGH conflicts route review.
- **SC-007**: 100% secret detections chặn unsafe cloud LLM; 0 raw secret trong
  prompt/log/trace/proposal; 0 unmasked Restricted sample gửi cloud LLM.
- **SC-008**: 0 proposal F005 có trạng thái `VERIFIED`.
- **SC-009**: LLM unavailable vẫn giữ deterministic output khi có.
- **SC-010**: Cùng input/component versions → cùng deterministic signals; concurrent
  idempotency không tạo duplicate effective run.
- **SC-011**: Gold fixtures A–H cho đúng routing behavior tương ứng.
- **SC-012**: Bốn mode phân biệt được trên evaluation report (ablation).
- **SC-013**: F005 gọi 0 MCP tool, 0 REST business API, 0 raw database query ngoài input
  đã cấp.
- **SC-014**: Data Engineer hoàn thành demo Fixture A (`tbl_24`) trong một phiên: thấy
  HR/Payroll proposal, claim-level evidence, không `VERIFIED`.
- **SC-015**: Trên gold set đã adjudicate, PoC baseline: macro-F1 domain/concept ≥ 0.75
  (báo cáo **từng mode**); PII precision ≥ 0.90 trên pattern rõ. Metric thực tế MUST được
  lưu; MUST NOT che kết quả thấp.

Hiệu năng p95/token/cost là metric ghi nhận phục vụ khóa luận, **không phải gate** slice P1
nếu kết quả nghiệp vụ đúng.

### Gold Fixtures

- **Fixture A — HR/Payroll ambiguous table**: `ERP_DB.public.tbl_24` (`ma_nv`, `hsl`,
  `pc_cv`, `bhxh`, `ngay_hl`); Data Dictionary + SRS payroll + glossary HR/Payroll/Employee
  Compensation. Kỳ vọng: Domain HR, Payroll, Employee Compensation Record, purpose lương/
  phụ cấp/BHXH, Confidential, `ma_nv` employee identifier. Chứng minh context cứu table name
  vô nghĩa.
- **Fixture B — CRM customers**: `CRM.public.customers` (`customer_id`, `full_name`, `email`,
  `phone`, `created_at`). Domain Customer/CRM, Customer Profile, Entity Customer,
  Confidential; PII name/email/phone/customer ID.
- **Fixture C — Sales orders**: `SALES.public.orders`. Domain Sales, Customer Order, Order;
  purpose giao dịch mua hàng.
- **Fixture D — REST return**: `POST /returns`; OpenAPI + Return SOP + Support SRS. Domain
  Customer Support/Returns, Product Return Request, Return Request. MUST NOT gọi REST.
- **Fixture E — MCP tool**: `create_return`. Có thể đề xuất domain/concept; MUST NOT gọi
  tool; không đổi execution policy F003; side-effect metadata chỉ là technical/safety evidence.
- **Fixture F — Conflict**: verified Domain Finance vs LLM HR → giữ Finance, proposal HR
  riêng, HIGH, `PENDING_REVIEW`.
- **Fixture G — No evidence**: tên vô nghĩa, không comment/glossary/context/profile → không
  bịa; confidence ≤ 0.49; `NEEDS_MORE_CONTEXT` / `PENDING_REVIEW`.
- **Fixture H — Secret safety**: credential-like trong sample → `BLOCKED`; secret không vào
  prompt/log/proposal; không cloud LLM.

### Evaluation support

Output/run metadata MUST đủ để sau này tính: macro-F1 domain/concept theo mode; PII
precision/recall/F1; sensitivity precision/recall; evidence precision@k; confidence
calibration / ECE; conflict rate; human-review routing rate; LLM failure/fallback rate;
cost/latency/token per asset; % claims có valid evidence.

F005 không hoàn thành toàn bộ chương evaluation khóa luận trong slice này.

## In Scope / Out of Scope

### In scope (slice đầu — sản phẩm)

- Classification pipeline: rules → glossary → context evidence → optional LLM.
- Structured AnnotationProposal / SemanticClaim, claim-level confidence/evidence.
- Conflict với verified metadata; safety gate secret vs LLM.
- Routing recommendation contract cho F006.
- Bốn classification modes và metadata ablation.
- Gold fixtures A–H cho logic chính.
- Traceability L1-M07 BR01–BR10 và AC01–AC08 (map vào AC-001+ của spec).
- Reuse shared run/idempotency/error/audit/tenant.

### Explicitly deferred (không blocking F005)

- Environment bootstrap, CI matrix mới, runbook production, support tooling.
- Timeout/retry/circuit-breaker hardening mới; dùng shared run as-is.
- Security hardening ngoài secret/PII gate nghiệp vụ, tenant isolation tối thiểu, untrusted
  content-as-data.
- Policy admin UI, residency/retention engine, live ACL propagation.
- Evaluation dashboard đầy đủ; chỉ cần data đủ để tính metric sau.
- `REJECTED_PROPOSAL` policy tinh chỉnh nếu chưa pin — mặc định sau expanded retrieval thất
  bại là `PENDING_REVIEW`.

### Out of scope

- Source registration/discovery; file parse/chunk/index; context retrieval implementation.
- Business Glossary CRUD; tự tạo glossary term.
- Human approve/edit/reject; review assignment/SLA; verified annotation; OpenMetadata
  publish; ProcessingPlan.
- Layer 2 extraction/cleaning/entity resolution/enrichment; knowledge graph.
- General-purpose chatbot; trả lời câu hỏi nghiệp vụ.
- MCP resource reading / tool invocation; REST business operation.
- Fine-tune/train foundation model.
- UI riêng.
- Chọn nhà cung cấp/model cụ thể; tên class/table/folder/framework; prompt wording đầy đủ;
  SQL; LangGraph/Celery details; implementation tasks. Những thứ đó thuộc `/plan`.

## Assumptions

- F001–F003 đã tạo canonical assets và technical metadata.
- F004 đã tạo ContextPackage/EvidenceReference; F005 không parse tài liệu.
- Samples đã mask trước khi tới F005; nếu chưa và policy yêu cầu mask → reject/block stage.
- Verified annotations có immutable history.
- Glossary/taxonomy có version hoặc snapshot; F005 chỉ đọc.
- Rules, policy, prompt template đều version hóa; không dùng dependency “latest”.
- F005 có thể chạy không LLM.
- LLM provider/model cụ thể quyết định ở `/plan`.
- F006 sẽ nhận proposals và routing recommendations.
- Async run, idempotency, audit, tenant/principal đủ dùng cho slice đầu.
- NFR security/reliability/performance/observability đầy đủ của chương trình được **kế thừa**,
  không biến thành backlog harden riêng của F005.

### Dependencies

Canonical Asset repository, profile/sample reference, Context Retriever **contract**, glossary
reader/snapshot, rule engine port, LLM provider port, policy/safety service, run repository,
audit/logging, secret/PII detector, event/outbox nếu đã có.

## Traceability

| L1-M07 | Ý nghĩa | Bao phủ F005 |
|--------|---------|--------------|
| BR01 | Closed taxonomy classification | FR-GLOSSARY-001–004, US2, AC-005–AC-008 |
| BR02 | Deterministic rule stage | FR-RULE-001–005, US1, AC-001–AC-004 |
| BR03 | Glossary matching | FR-GLOSSARY-002–005, US2, AC-005–AC-009 |
| BR04 | Structured LLM output | FR-LLM-003–004, US4, AC-018–AC-022, AC-026 |
| BR05 | Claim-level evidence | FR-CLAIM-001–002, FR-CONTEXT-*, US3, AC-010–AC-015 |
| BR06 | Conflict detection | FR-CONFLICT-001–004, US5, AC-029–AC-030, AC-034 |
| BR07 | Confidence computation | FR-CONFIDENCE-001–005, US5, AC-015, AC-028, AC-031–AC-036 |
| BR08 | Sensitivity/PII safety | FR-RULE-004, FR-SAFE-*, FR-CONFLICT-004, AC-001–002, AC-019–020, AC-030, AC-035, AC-044–045 |
| BR09 | Explainability và reproducibility | FR-CLAIM-003, FR-REPRO-001–004, AC-004, AC-037–AC-041 |
| BR10 | Graceful fallback | FR-LLM-006, US6, AC-009, AC-023–AC-024 |
| AC01–AC08 (module) | Acceptance module | Đóng bởi AC-001–AC-054 trên US1–US7 và gold fixtures; không overclaim AC module ngoài P1 |

Cross-cutting: CR-01 (no secret) → FR-SAFE-001; CR-04 (claim contract) → FR-CLAIM-002;
CR-05 (no silent overwrite verified) → FR-CONFLICT-003; CR-07 (LLM gate) → FR-LLM-001;
CR-08 (no-evidence cap 0.49) → FR-CONFIDENCE-003.

## Definition of Done

F005 slice đầu hoàn thành khi:

- `RULE_ONLY` chạy độc lập; `RULE_GLOSSARY` chạy độc lập.
- ContextPackage được validate và gắn evidence theo claim.
- `FULL` trả structured LLM output khi policy cho phép; invalid repair tối đa một lần.
- LLM failure fallback giữ deterministic output; method không giả `LLM`.
- Confidence baseline + no-evidence cap được kiểm thử.
- Conflict với verified không overwrite; secret gate chặn unsafe LLM.
- Routing đúng threshold 0.60 / 0.85 và HIGH conflict / Restricted.
- F005 tạo 0 `VERIFIED` annotation, 0 review decision, 0 OpenMetadata publish, 0 glossary
  mutation, 0 document index.
- Bốn mode đủ metadata ablation.
- Unit tests rule/matching/confidence/conflict/routing xanh.
- Contract tests glossary/context/LLM adapter xanh cho P1.
- Integration gold A, B, F, G, H xanh (C–E SHOULD; D–E không gọi tool/API).
- Idempotency concurrent tối thiểu xanh; tenant isolation tối thiểu xanh (reuse platform).
- Prompt-injection không điều khiển classifier.
- API/event contract có schema version.
- Requirement → acceptance → test traceability cho P1.
- Spec-Kit analyze không còn inconsistency nghiêm trọng cho phạm vi P1.

Không đưa vào DoD slice đầu: environment/support tasks, timeout/security hardening
programs, UI, F006 review workflow, evaluation thesis đầy đủ, chọn model provider.

## Constitution Check

- F005 ở Layer 1, module M07; không tách service mới.
- Producer của AnnotationProposal/SemanticClaim/ConflictReport/ClassificationRoute;
  consumer F006 dùng public contract có version.
- Không ghi implementation stack vào spec; rule engine/LLM adapter thuộc plan.
- Provenance, version, fingerprint, no silent overwrite tuân Constitution VII.
- Human-governed AI: F005 chỉ proposal; MUST NOT tự `VERIFIED`; LLM không thắng safety rule.
- Agent scope: không tool, không business API, không DB query ngoài input đã cấp.
- Secret/PII/tenant: kế thừa platform; safety nghiệp vụ (gate LLM) là P1, harden program là
  deferred.
