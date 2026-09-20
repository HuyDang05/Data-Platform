# Research — F005 Semantic Metadata Classification

Mọi mục Technical Context đã khóa. Không còn `NEEDS CLARIFICATION`.

## 1. API surface: `/api/v5` bên cạnh v4 đóng

**Decision**: Classification HTTP dùng schema `5.0` tại `/api/v5`. `/api/v1`–`/api/v4` và
task v1/v2 không đổi.

**Rationale**: v4 đã khóa Index Document + Retrieve Context. Thêm classify vào v4 sẽ phá
tuyên bố tương thích F004. Pattern F003→F004 (v3 đóng → v4) lặp lại.

**Alternatives considered**: Mở rộng v4 (nhanh hơn nhưng phá freeze). GraphQL/event-only
(không khớp vertical slice hiện có).

## 2. Async run: `classify_asset` + ClassificationRun

**Decision**: Thêm `OperationType.CLASSIFY_ASSET`. Dùng shared `OperationRun` cho queue,
idempotency, cancel, timeout. Aggregate M07 `ClassificationRun` giữ **stage** nghiệp vụ
(`RULES_RUNNING`, `LLM_RUNNING`, `BLOCKED`, …) và fingerprint.

`BLOCKED` / `NEEDS_MORE_CONTEXT` là **kết quả nghiệp vụ hoàn tất**, map OperationRun sang
`succeeded` hoặc `partial_success`, không `failed`. `failed` chỉ lỗi kỹ thuật. Cancelled
run không publish proposal hợp lệ.

**Rationale**: Constitution XI cấm long work trong HTTP. Spec yêu cầu reuse async run, không
engine mới. Stage chi tiết không được phá state machine OperationRun dùng chung F001–F004.

**Alternatives considered**: Sync classify cho RULE_ONLY (vi phạm XI khi FULL/LLM). State
machine OperationRun riêng cho M07 (phá shared cancel/timeout).

## 3. Queue payload: task v3 sibling

**Decision**: Schema `Layer1OperationTaskV3` `schema_version: "3.0"`, `operation:
classify_asset`. Message chỉ ID/reference/checksum/policy/mode. Không sample, chunk, prompt,
secret. Task v1 (discovery) và v2 (`index_document`) không sửa.

**Rationale**: Task v2 `operation` là `const: index_document`. Mở enum sẽ breaking.

**Alternatives considered**: Một schema đa operation (phá freeze v2). Nhét payload lớn vào
Redis (vi phạm contract-first payload-by-reference).

## 4. Rule engine: first-party, deterministic

**Decision**: Domain rule engine `rules-f005-v1`. Không Drools/JDM. Rules đọc asset type,
tên/FQN, field, datatype, comment, constraint, masked profile/pattern, API path/operationId,
MCP tool metadata. Cùng fingerprint + rule version → cùng RuleSignals. Không random, không
LLM trong rule stage.

PII/secret patterns (email, phone, government-like ID, employee ID, password/key/token/
connection-string) nằm ở rule layer này.

**Rationale**: Spec bắt rules trước LLM và independent `RULE_ONLY`. Thêm rule engine ngoài
là abstraction chưa có biến thể thật (Constitution XV).

**Alternatives considered**: LLM-as-rules (không deterministic). OpenPolicyAgent (thừa cho
PoC).

## 5. Glossary: snapshot file, read-only

**Decision**: Không glossary CRUD/service. P1 đọc **GlossarySnapshot** version hóa
(`glossary-f005-v1`) từ fixture/catalog JSON: term ID, name, domain, synonyms,
abbreviations, aliases, parent, asset-type compatibility, active flag. Matching: exact →
normalized → synonym/abbrev/alias → fuzzy (threshold 0.88, không thắng exact). Snapshot
unavailable → last-known-good nếu có; không thì rules vẫn chạy, claims đóng không pretends
mapped.

**Rationale**: Spec cấm F005 tạo term. File snapshot đủ closed taxonomy + ablation.

**Alternatives considered**: Live glossary API (ngoài scope). Embeddings cho match (không
cần; fuzzy string đủ PoC).

## 6. Context: consume F004, một expanded retrieval

**Decision**: Classifier **không** parse/index. Validate ContextPackage v4 (tenant, asset
id/version, status, checksum, ACL, superseded). Evidence là untrusted data. Confidence <
0.60 vì thiếu context → tối đa **một** lần gọi use case `retrieve_context` F004 với reason +
expanded retrieval ID. Không vòng lặp. `CONTEXT_NOT_FOUND` → document_score = 0, không
citation giả.

**Rationale**: Boundary F004/F005 trong spec. Tái sử dụng retrieve sync đã có.

**Alternatives considered**: Classifier tự FTS (duplicate M06). Multi-hop agent retrieval
(cấm tool/side effect).

## 7. LLM: port + OpenAI-compatible HTTP, default disabled

**Decision**: Port `LlmClassifier`. Adapters:

- `llm.disabled.v1` — mặc định P1; `RULE_*` và khi không có credential/policy.
- `llm.fake-structured.v1` — tests/gold không mạng.
- `llm.openai-compatible.v1` — **httpx đã pin** (không LangChain, không SDK OpenAI). Chat
  Completions JSON object theo output schema `classification-output-f005.v1`. Model ID MUST
  pin trong settings/`docs/version-matrix.md` khi bật FULL; cấm tag `latest`.

Gate trước gọi: secret detect → mask/PII → access → provider policy → budget → assemble.
Repair invalid output tối đa một lần. Timeout/retry theo shared OperationRun, không matrix
mới. LLM không tool, không MCP, không REST business, không SQL.

**Rationale**: Spec cho phép chọn provider ở `/plan`. httpx đã có (F003). Thêm SDK là
dependency không bắt buộc. Default disabled giữ demo khi không có LLM.

**Alternatives considered**: LangGraph/LangChain (cấm trong spec, nặng). Local GGUF in-process
(P2). Structured-output library mới.

## 8. Confidence, conflict, routing

**Decision**: Domain functions, trọng số cố định:

`0.30×rule + 0.25×glossary + 0.25×document + 0.20×llm_self`

Thiếu thành phần = 0. No evidence → cap 0.49. LLM self-score không thắng safety, không hạ
sensitivity rule. HIGH conflict hoặc Restricted/high-risk PII → không `PROVISIONAL_CANDIDATE`.
Verified annotation là input immutable; proposal mới lưu riêng.

Routing: `BLOCKED` | `PROVISIONAL_CANDIDATE` | `PENDING_REVIEW` | `NEEDS_MORE_CONTEXT`.
Sau expanded retrieval vẫn thấp: mặc định `PENDING_REVIEW` (spec deferred
`REJECTED_PROPOSAL`). F005 không tạo ReviewTask/`VERIFIED`.

**Rationale**: Khóa số trong spec; không Redistribute. Default review thay reject để demo
không mất proposal.

## 9. Safety tối thiểu, harden defer

**Decision**: First-party secret/PII pattern + fail-closed khi detector bắt buộc lỗi.
Prompt/log/proposal/queue không chứa raw secret. Tenant header giống v1–v4. Prompt-injection:
document/comment là data. Không residency engine, secret rotation, SIEM, OAuth mới.

**Rationale**: Spec Delivery Focus + Constitution X (invariant) vs XV (smallest slice).

## 10. Persistence và evaluation

**Decision**: Bảng M07 trong `layer1_catalog`, migration `f005_0005_semantic_classification`
revises F004 head. Lưu run, signals, candidates, claims, conflicts, safety decision, route,
component versions, fingerprints. Không raw prompt đầy đủ nếu chứa sample; lưu prompt
template version + redacted hash.

Eval: script `f005-eval` so bốn mode trên gold A–H; ghi macro-F1/PII precision; không
dashboard.

**Rationale**: Ownership Layer 1. Đủ ablation khóa luận mà không evaluation product.

## 11. Dependencies

**Decision**: Không thêm package runtime bắt buộc. Dùng FastAPI/Pydantic/SQLAlchemy/Celery/
httpx/jsonschema đã pin. RapidFuzz **không** thêm: fuzzy match = stdlib `difflib.SequenceMatcher`
+ threshold 0.88 (đủ PoC; document limitation).

**Rationale**: Smallest slice; lock file không đổi trừ khi FULL adapter cần — không cần.
