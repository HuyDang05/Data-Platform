<!--
Sync Impact Report
- Version change: Chưa phê chuẩn (template) → 1.0.0
- Modified principles:
  - Năm principle placeholder → 15 nguyên tắc bắt buộc áp dụng cho toàn bộ năm layer
- Added sections:
  - Phạm vi và kiến trúc năm layer
  - Ràng buộc kiến trúc và vận hành toàn hệ thống
  - Quy trình phát triển và quality gates
  - Definition of Done chung
  - Quy trình sửa đổi, quản trị phiên bản và kiểm tra tuân thủ
- Removed sections: Không có
- Follow-up TODOs: Không có
- Downstream impact:
  - Mọi feature spec và plan mới phải có Constitution Check theo tài liệu này
  - Spec, plan, tasks và code hiện hữu phải được rà soát khi chúng được sửa lần tiếp theo
  - Không sửa các template phiên bản hóa; Spec Kit đọc constitution này tại runtime
-->

# Project Constitution — Data Platform Multi-Agent cho dữ liệu doanh nghiệp

Constitution này quản trị toàn bộ dự án “Ứng dụng thiết kế Multi-Agent vào việc trích xuất
và làm giàu dữ liệu doanh nghiệp”, áp dụng đồng nhất cho cả năm layer, mọi module, public
contract, worker, agent, adapter, kho dữ liệu và control plane.

Các từ khóa chuẩn được hiểu như sau: **MUST** là bắt buộc; **MUST NOT** là bị cấm;
**SHOULD** là nghĩa vụ mặc định và mọi trường hợp không tuân theo phải được giải thích;
**MAY** là tùy chọn theo nhu cầu của feature.

## Core Principles

### I. Modular Monolith First

**Quy tắc.** Hệ thống MUST bắt đầu dưới dạng modular monolith trong một repository. Các
layer và module MUST có boundary rõ ràng dù dùng chung deployment unit. Việc tách một
boundary thành service riêng chỉ MAY thực hiện khi có bằng chứng đo được về tải, security
boundary, ownership hoặc release cadence, và MUST kèm ADR cùng impact analysis. Domain
logic MUST giữ nguyên khả năng sử dụng khi boundary được tách; đề xuất khiến domain phải
viết lại là dấu hiệu boundary hoặc dependency direction sai.

**Lý do.** Một modular monolith giảm chi phí vận hành và distributed transaction trong phạm
vi khóa luận, trong khi boundary và port rõ ràng vẫn giữ đường tách service về sau.

**Kiểm tra.** Spec và plan MUST nêu boundary sở hữu feature. Architecture review kiểm tra
dependency graph, composition root và ADR của mọi đề xuất tách service. Pull request MUST
không tạo service mới chỉ vì một module logic mới xuất hiện.

### II. Layer và Module Boundary Bắt Buộc

**Quy tắc.** Mỗi layer SHOULD phân tách `domain`, `application`, `infrastructure`,
`contracts`, và chỉ thêm `api` hoặc `workers` khi cần. Dependency MUST đi theo hướng
`api/workers → application → domain`; infrastructure MUST triển khai port hoặc contract do
application/domain sở hữu. Domain MUST NOT import FastAPI, SQLAlchemy, Celery, Airbyte,
OpenMetadata, LLM SDK hoặc thư viện hạ tầng tương đương. Application MUST giao tiếp với
infrastructure qua port/interface. External platform MUST nằm sau adapter. Chỉ composition
root `bootstrap.py` MAY lắp implementation cụ thể vào port. Business rule MUST NOT nằm
trong API route, worker task hoặc connector adapter.

**Lý do.** Dependency direction ổn định giúp domain độc lập framework, dễ kiểm thử và cho
phép thay adapter mà không viết lại nghiệp vụ.

**Kiểm tra.** Plan MUST liệt kê package bị tác động, port và adapter. Static import check hoặc
architecture test MUST chặn import ngược. Code review MUST yêu cầu chuyển business rule ra
khỏi route, task và adapter trước khi merge.

### III. Không Phụ Thuộc Trực Tiếp Giữa Các Layer

**Quy tắc.** Một layer MUST NOT import ORM model, repository, infrastructure class hoặc
internal domain entity của layer khác. Giao tiếp liên layer chỉ được thực hiện bằng public API,
event, contract hoặc read model có version. Layer 5 MUST quan sát các layer còn lại qua public
API, event, audit và metrics. `shared` MUST chỉ chứa khái niệm thật sự ổn định và dùng chung,
như ID, clock, correlation ID, contract envelope, base error và observability utility; `shared`
MUST NOT chứa business logic không có owner rõ ràng.

**Lý do.** Layer độc lập ownership có thể thay đổi và phát hành mà không tạo coupling ẩn qua
database hoặc class nội bộ.

**Kiểm tra.** Spec MUST xác định producer, consumer và public contract. Architecture test
MUST phát hiện import chéo. Pull request thêm nội dung vào `shared` MUST chỉ ra ít nhất hai
consumer thực tế và owner duy trì.

### IV. Data Ownership Theo Layer

**Quy tắc.** Mỗi layer MUST sở hữu dữ liệu và workflow state do layer đó tạo. Trong PoC,
các layer MAY dùng chung một PostgreSQL instance, nhưng MUST có database schema và
migration namespace riêng. Chỉ layer sở hữu MAY ghi trực tiếp vào bảng của mình. Layer khác
MUST nhận dữ liệu qua API, event, public contract hoặc read model. Cross-layer database join
MUST NOT trở thành dependency kiến trúc lâu dài.

**Lý do.** Ownership rõ ngăn ghi đè ngoài ý muốn, migration xung đột và sự phụ thuộc vào
schema triển khai nội bộ.

**Kiểm tra.** Data model trong plan MUST ghi owner cho mỗi entity, schema và migration.
Database permission hoặc repository boundary SHOULD thực thi quyền ghi. Review MUST từ
chối mutation hoặc join xuyên layer không có public contract và kế hoạch loại bỏ có thời hạn.

### V. Contract First và Versioned Integration

**Quy tắc.** API, event và dữ liệu bàn giao liên layer MUST có contract trước implementation.
Mỗi public contract MUST khai báo các trường áp dụng trong số: `schema_version`, `producer`,
`tenant_id`, `correlation_id`, `idempotency_key`, `timestamp`, `source_reference`,
`payload_reference`, `checksum`, `provenance` và `error_code`; trường nào không áp dụng
MUST được giải thích trong spec. Contract SHOULD dùng OpenAPI, Pydantic schema, JSON
Schema hoặc định dạng máy kiểm tra được tương đương. Thay đổi SHOULD backward-compatible;
breaking change MUST tạo version mới và có migration/compatibility plan. Producer và
consumer MUST có contract test. Payload lớn MUST được lưu trong database hoặc object store;
event và task message chỉ mang ID, reference, checksum và metadata cần thiết.

**Lý do.** Contract ổn định ngăn các layer ghép nối bằng giả định ngầm và giúp nâng version
có kiểm soát.

**Kiểm tra.** Plan MUST chứa hoặc liên kết contract và compatibility strategy. CI MUST
validate schema và chạy producer-consumer contract tests. Review MUST chặn raw payload lớn
trong queue/event và breaking change không có version mới.

### VI. Handoff Rõ Ràng Giữa Năm Layer

**Quy tắc.** Layer 1 MUST công bố `DataAsset`, `MetadataVersion`, `Evidence` và
`ProcessingPlan`. Layer 2 MUST sở hữu extraction result, cleaned data, resolved entity và
enrichment result. Layer 3 MUST quản lý raw/curated storage, vector, graph, evidence và
physical lineage. Layer 4 MUST trả retrieval/query response kèm policy decision và evidence.
Layer 5 MUST quản lý workflow, SLA, access control, monitoring và audit ở vai trò control
plane. Consumer MUST kiểm tra version, idempotency và tính hợp lệ của contract trước xử lý.

**Lý do.** Handoff có tên và owner cụ thể giữ ranh giới trách nhiệm, tránh việc một layer âm
thầm làm thay hoặc truy cập trạng thái riêng của layer khác.

**Kiểm tra.** Mỗi cross-layer feature MUST có sequence hoặc data-flow trong plan, ghi rõ
producer, consumer, owner và failure handling. Integration test MUST chứng minh consumer từ
chối contract sai version hoặc không hợp lệ và xử lý replay idempotently.

### VII. Provenance, Evidence, Lineage và Versioning

**Quy tắc.** Mọi dữ liệu hoặc metadata được tạo MUST truy ngược được về nguồn. Kết quả có
ảnh hưởng nghiệp vụ MUST lưu method, source, version, timestamp và evidence. Transformation
liên layer MUST ghi lineage. Hệ thống MUST NOT ghi đè âm thầm lên phiên bản đã công bố.
Schema, metadata, classification và `ProcessingPlan` quan trọng MUST có version hoặc
fingerprint. Rerun cùng logical input MUST không tạo duplicate ngoài ý muốn. Synthetic data
MUST được gắn nhãn rõ và MUST NOT được trình bày như dữ liệu doanh nghiệp thật. Gold
dataset chỉ được coi là ground truth khi nhãn đã được kiểm tra hoặc adjudicate.

**Lý do.** Khả năng truy vết và tái lập là điều kiện để người dùng tin kết quả, sửa sai và đánh
giá khoa học hệ thống.

**Kiểm tra.** Data contract và migration MUST giữ source reference, version/fingerprint và
lineage cần thiết. Tests MUST bao phủ replay, immutable version và provenance. Báo cáo thực
nghiệm MUST mô tả nguồn, version, cách gán nhãn và tách synthetic/gold data.

### VIII. Human-Governed AI

**Quy tắc.** LLM và agent chỉ tạo proposal; output MUST NOT tự trở thành sự thật có thẩm
quyền. Output AI có ảnh hưởng nghiệp vụ MUST lưu component/agent, model/provider cùng
version hoặc deployment ID, prompt/template version, input reference, confidence, evidence,
timestamp và review status. Quyết định rủi ro cao về sensitivity, PII, business concept, owner,
policy hoặc catalog publication MUST qua deterministic rule/policy và Human-in-the-loop khi
confidence hoặc evidence dưới ngưỡng. Reviewer có thẩm quyền MUST có thể approve, edit hoặc
reject; mọi decision và correction MUST được audit. Trạng thái `PROPOSED`, `VERIFIED`,
`REJECTED` và `STALE` MUST được phân biệt. Khi evidence có impact thay đổi, kết quả đã xác
minh MUST được đánh dấu `STALE` hoặc đưa qua policy re-review tương đương.

**Lý do.** Mô hình có thể sai hoặc thiếu context; quyền xác nhận và bằng chứng phải thuộc về
quy trình quản trị, không thuộc về confidence tự khai báo của mô hình.

**Kiểm tra.** Spec MUST định nghĩa threshold, reviewer role và state transitions. Tests MUST
bao phủ low-confidence, conflict, edit/reject và stale evidence. Review MUST chặn code tự gán
`VERIFIED` từ output LLM hoặc bỏ audit trail.

### IX. Agent Có Phạm Vi và Side Effect Rõ Ràng

**Quy tắc.** Mỗi agent MUST có một trách nhiệm chính, input/output schema, tool allowlist,
timeout, retry policy, error contract, completion condition, side-effect limit và trace context.
Agent MUST NOT tự mở rộng nhiệm vụ, thực hiện write/delete ngoài allowlist, che lỗi bằng output
có vẻ hợp lý, tự xác minh dữ liệu, hoặc truyền credential/PII không cần thiết cho LLM.
Orchestrator MUST quản lý workflow state bền vững và MUST NOT phụ thuộc hoàn toàn vào lịch
sử hội thoại của agent.

**Lý do.** Agent không bị giới hạn tạo ra hành vi khó tái lập, khó audit và có thể gây thay đổi
dữ liệu ngoài ý muốn.

**Kiểm tra.** Agent spec MUST liệt kê tool và side effect. Contract tests MUST kiểm tra input,
output, timeout và lỗi. Security tests MUST chứng minh tool ngoài allowlist bị chặn và workflow
có thể khôi phục từ persisted state.

### X. Secure by Design, Privacy và Tenant Isolation

**Quy tắc.** Credential và secret MUST NOT xuất hiện plaintext trong database, source code,
log, trace, event, prompt hoặc API response. Database chỉ MAY lưu `secret_ref`; secret MUST
được resolve tại runtime. Connector SHOULD dùng read-only credential và least privilege.
Tool có side effect MUST bị deny mặc định, chỉ được bật qua allowlist/policy và approval phù
hợp. PII MUST được phát hiện, phân loại, hạn chế truy cập và redact/mask trong log, prompt và
sample theo policy. Mọi tài nguyên tenant-specific MUST có `tenant_id` hoặc isolation
mechanism tương đương. Query và mutation MUST kiểm tra authentication, authorization và
tenant boundary. Hành động quản trị, review, publish và truy cập dữ liệu nhạy cảm MUST có
audit trail. Dữ liệu development SHOULD là synthetic hoặc đã ẩn danh.

**Lý do.** PoC vẫn xử lý credential và dữ liệu có thể nhạy cảm; trì hoãn các kiểm soát nền có
thể gây rò rỉ không thể khắc phục bằng hardening sau này.

**Kiểm tra.** Threat review và security impact MUST xuất hiện trong spec/plan. Automated
tests MUST quét secret leakage, tenant isolation, RBAC và redaction. Pull request MUST không
được merge khi fixture chứa dữ liệu thật không được phép hoặc credential có quyền rộng hơn
scope mà không có giải trình.

### XI. Idempotent and Recoverable Workflows

**Quy tắc.** Discovery, extraction, parsing, enrichment, embedding, indexing, publishing và
tác vụ dài tương tự MUST chạy ngoài HTTP request. Workflow quan trọng MUST có state machine
hợp lệ, idempotency key, attempt count, timeout, retry hữu hạn, error code chuẩn hóa,
correlation/trace ID, cơ chế resume hoặc rerun an toàn và terminal state rõ ràng. Retry MUST
phân biệt lỗi transient với permanent; timeout hoặc dependency unavailable MAY retry, còn
invalid configuration, authentication failure và permission denied MUST NOT bị retry mù.
Event gắn với commit quan trọng SHOULD dùng transactional outbox hoặc cơ chế có bảo đảm
tương đương.

**Lý do.** Công việc bất đồng bộ chịu crash, duplicate delivery và dependency outage; state
và idempotency rõ ràng bảo vệ tính đúng đắn của dữ liệu.

**Kiểm tra.** Plan MUST mô tả state transitions, idempotency boundary và retry matrix. Tests
MUST bao phủ duplicate delivery, worker crash, timeout, retry exhaustion và invalid transition.
Review MUST chặn task dài chạy trực tiếp trong request handler.

### XII. Testable by Construction

**Quy tắc.** Mỗi requirement và acceptance criterion MUST ánh xạ tới ít nhất một automated
test hoặc verification step có lý do rõ nếu không thể tự động hóa. Chiến lược MUST dùng mức
phù hợp: unit test cho domain rule và transformation; contract test cho API, connector, event
và handoff; integration test cho database/adapter đại diện; end-to-end test cho vertical flow;
security test cho secret, PII, permission và tenant isolation; data-quality test cho tính đầy đủ,
nhất quán và duplicate; evaluation test cho classification, retrieval và AI output. Fixture MUST
tái lập được. External dependency SHOULD dùng fake/mock ở unit level và container hoặc
sandbox ở integration level. Manual demo MUST NOT thay thế automated tests.

**Lý do.** Hệ thống nhiều nguồn và nhiều bước có thể tạo lỗi ở boundary; traceable tests cung
cấp bằng chứng hoàn thành và ngăn regression.

**Kiểm tra.** Spec/tasks MUST có traceability từ acceptance criteria đến test. CI MUST chạy
quality gates tương ứng với phạm vi thay đổi. Pull request MUST nêu test đã chạy và mọi bước
manual còn lại.

### XIII. Observable by Default

**Quy tắc.** API request, worker job, agent execution và cross-layer event MUST truyền
correlation/trace context. Structured log SHOULD chứa các ID áp dụng trong số `tenant_id`,
`source_id`, `asset_id`, `run_id`, `agent_id`, `correlation_id`, cùng operation, state, duration
và `error_code`. Log MUST NOT chứa secret, access token hoặc PII không cần thiết. Workflow
quan trọng SHOULD có metrics, structured logs, trace, health/degraded status, SLA hoặc thời
gian kỳ vọng và audit event cho hành động quan trọng.

**Lý do.** Một pipeline phân tán qua worker, agent và external platform không thể chẩn đoán
đáng tin nếu thiếu context xuyên suốt.

**Kiểm tra.** Plan MUST nêu telemetry và redaction. Integration/E2E tests SHOULD xác nhận
correlation ID đi xuyên boundary. Operational review MUST kiểm tra dashboard hoặc truy vấn
log có thể phân biệt thành công, degraded và failure mà không lộ dữ liệu nhạy cảm.

### XIV. Specification Before Implementation, Vertical Delivery

**Quy tắc.** Feature làm thay đổi hành vi MUST đi qua chuỗi governance tương ứng:
constitution → specify → clarify khi cần → plan → tasks → analyze → implement → verify.
Feature spec MUST nêu business outcome, layer/module owner, in-scope, out-of-scope,
input/output contract, acceptance criteria, failure cases, security/privacy impact, data
ownership, observability, test strategy và dependency liên feature/layer. Source code MUST tổ
chức theo module/layer; kế hoạch và bàn giao MUST tổ chức theo vertical feature. Mỗi iteration
SHOULD kết thúc bằng một luồng end-to-end quan sát và kiểm thử được.

**Lý do.** Vertical delivery chứng minh giá trị sớm, trong khi boundary module giữ code dễ duy
trì và ngăn nhiều module cùng ở trạng thái dang dở.

**Kiểm tra.** Không bắt đầu implementation khi thiếu spec/plan/tasks phù hợp hoặc còn mâu
thuẫn nghiêm trọng trong analyze. Pull request MUST liên kết acceptance criteria và chỉ ra
vertical outcome. Constitution Check MUST xuất hiện trong mọi plan.

### XV. Build the Smallest Complete Slice

**Quy tắc.** Feature MUST chọn giải pháp đơn giản nhất vẫn giữ đúng boundary, contract và
các bất biến nền. Abstraction MUST NOT được tạo khi chưa có use case hoặc biến thể thực tế.
Dependency/platform chỉ được thêm khi feature cần. Direct adapter MAY phục vụ vertical slice
đầu tiên nhưng MUST NOT được dùng làm bằng chứng rằng external platform tương ứng đã hoàn
thành. PoC MAY giảm độ rộng nguồn dữ liệu, nhưng MUST giữ idempotency, versioning,
evidence, secret protection và error normalization. Hệ thống MUST NOT tuyên bố hỗ trợ toàn bộ
connector hoặc loại dữ liệu chỉ vì Airbyte hay một platform có connector tương ứng.

**Lý do.** Phạm vi khóa luận cần ưu tiên một lát cắt hoàn chỉnh, đánh giá được và demo được,
thay vì mô phỏng một platform enterprise quá rộng để hoàn thành.

**Kiểm tra.** Spec MUST liệt kê out-of-scope và tiêu chí tuyên bố hỗ trợ. Plan MUST giải thích
mọi abstraction, dependency hoặc platform mới. Demo và tài liệu MUST phân biệt rõ capability
đã tích hợp, adapter tạm và capability chỉ tồn tại ở upstream catalog.

## Ràng Buộc Kiến Trúc và Vận Hành Toàn Hệ Thống

### Phạm vi sản phẩm và năm layer

Data Platform hướng tới kết nối và hiểu các nguồn dữ liệu doanh nghiệp; thu thập, chuẩn hóa và
quản trị metadata; trích xuất, làm sạch, liên kết và làm giàu dữ liệu; lưu raw/curated data,
vector, knowledge graph, evidence và lineage; cung cấp truy xuất tri thức có policy; phối hợp
Multi-Agent có khả năng kiểm chứng và Human-in-the-loop; và cung cấp control plane cho quản
lý, giám sát, phân quyền và audit.

Kiến trúc logic gồm:

1. Layer 1 — Connectivity & Metadata Intelligence.
2. Layer 2 — Extraction, Cleaning & Enrichment.
3. Layer 3 — Storage & Knowledge Representation.
4. Layer 4 — Governed Knowledge & Data Access.
5. Layer 5 — Management & Monitoring Control Plane.

PoC ưu tiên ba nhóm nguồn đại diện: file/PDF; REST API, website và MCP; ứng dụng doanh
nghiệp/CRM với PostgreSQL CRM là nguồn đầu tiên. Đây là phạm vi ưu tiên, không phải tuyên bố
hỗ trợ mọi connector. Thay đổi phạm vi cụ thể MUST được quyết định trong feature spec hoặc
ADR và không được làm yếu các nguyên tắc của constitution.

### Cấu trúc và quyền sở hữu định hướng

Cấu trúc nền tảng định hướng là:

```text
src/data_platform/
├── shared/
├── layer1/
├── layer2/
├── layer3/
├── layer4/
├── layer5/
└── bootstrap.py
```

Layer chưa phát triển MAY chưa có thư mục rỗng, nhưng namespace, public contract và
dependency direction MUST được bảo toàn. Mỗi layer SHOULD dùng cấu trúc sau khi các thành
phần tương ứng xuất hiện:

```text
layerN/
├── domain/
├── application/
├── infrastructure/
├── contracts/
├── api/          # khi layer cung cấp API
└── workers/      # khi layer có background job
```

Operational database dùng chung trong PoC MUST tách biệt khỏi database nguồn dùng cho demo
discovery. Migration MUST thuộc namespace của layer sở hữu; thay đổi database ngoài migration
bị cấm.

### Reproducibility và dependency management

Runtime, package dependency và Docker image MUST được pin version; môi trường demo và CI
MUST NOT dùng tag `latest`. Python dependency MUST có lock file. Repository MUST cung cấp
`.env.example`, hướng dẫn bootstrap local và version matrix. Local environment SHOULD khởi
động bằng lệnh rõ ràng với healthcheck. Fixture, synthetic dataset và gold dataset MUST có
version cùng mô tả nguồn gốc.

Baseline công nghệ hiện tại gồm Python 3.12; FastAPI và Pydantic v2; SQLAlchemy 2, psycopg
và Alembic; PostgreSQL; Celery và Redis; Docker Compose; Airbyte và OpenMetadata qua
adapter; MinIO/S3-compatible storage; pgvector và Neo4j khi Layer 3 yêu cầu; Keycloak/OIDC
và OpenTelemetry khi hardening yêu cầu. Baseline này không cho phép domain phụ thuộc
framework. Thay đổi công nghệ quan trọng MUST có ADR và impact analysis.

### Data, AI và security governance

Mỗi data product, model output và catalog publication MUST giữ đủ provenance, evidence,
lineage, trust/review state và access context theo mức rủi ro. Chính sách sampling, retention,
masking, model/provider và Human-in-the-loop MUST được định nghĩa ở spec/plan hoặc policy có
version; constitution không khóa cứng threshold riêng của từng use case.

Security nền tảng gồm secret protection, least privilege, tenant isolation, PII redaction,
side-effect control và audit MUST tồn tại từ vertical slice đầu tiên có liên quan. Một feature
MAY hoãn hardening nâng cao, nhưng MUST ghi rõ risk, owner và deadline trong ADR; feature
MUST NOT hoãn các bất biến có thể gây rò credential, ghi sai tenant hoặc thay đổi dữ liệu ngoài
scope.

## Quy Trình Phát Triển và Quality Gates

### Spec Kit và Constitution Check

Constitution là đầu vào bắt buộc của quy trình Spec Kit. Mỗi feature MUST được xác định dưới
dạng một vertical outcome có owner, boundary và Definition of Done. Clarification được thực
hiện khi một câu trả lời khác sẽ làm thay đổi contract, data ownership, security, workflow hoặc
acceptance criteria. Plan MUST ghi rõ Constitution Check trước thiết kế và kiểm tra lại sau thiết
kế. Tasks MUST đủ nhỏ, có dependency rõ và truy vết đến requirement/acceptance criterion.
Analyze MUST xử lý mâu thuẫn nghiêm trọng trước implementation.

### Quality gates theo rủi ro

Mọi thay đổi MUST qua formatting/lint/type checks được cấu hình cho repository và các test phù
hợp với rủi ro. Thay đổi domain rule hoặc state MUST có unit tests. Thay đổi public contract
MUST có schema validation và contract tests. Thay đổi persistence MUST có migration được
review và integration test. Thay đổi cross-layer flow MUST có integration hoặc end-to-end test.
Thay đổi liên quan credential, tenant, PII, agent tool hoặc quyền MUST có security tests. Thay
đổi AI/classification/retrieval MUST nêu evaluation dataset và metrics phù hợp; kết quả demo
không thay thế evaluation.

CI MUST chạy các gates có thể tự động hóa. Gate chưa thể tự động hóa MUST có verification
step, owner và evidence trong pull request. Test failure, contract incompatibility, secret leak,
tenant isolation failure hoặc Constitution Check không đạt là điều kiện chặn merge.

### Review và tài liệu

Pull request MUST mô tả business outcome, phạm vi, layer/module owner, contract thay đổi,
migration, security impact, tests đã chạy và tài liệu bị ảnh hưởng. API docs, ADR, runbook,
version matrix và data documentation MUST được cập nhật trong cùng thay đổi khi hành vi tương
ứng đổi. Complexity vượt mức của Principle XV MUST có lý do và phương án đơn giản hơn đã
được đánh giá.

### Definition of Done chung

Một feature chỉ được coi là hoàn thành khi tất cả điều kiện áp dụng sau được đáp ứng:

- Spec và acceptance criteria đã được thực hiện và có traceability tới test/verification.
- Public contract đã được định nghĩa, validate và version phù hợp.
- Code tuân thủ dependency direction, layer ownership và adapter boundary.
- Migration đã được tạo và kiểm tra nếu data model thay đổi.
- Unit, contract, integration, end-to-end, security, data-quality hoặc evaluation tests phù hợp
  đã chạy thành công.
- Error mapping, timeout, retry, idempotency và failure/recovery path áp dụng đã được xử lý.
- Log, metric, trace, health/degraded state và audit cần thiết đã tồn tại.
- Không có secret, access token hoặc PII không được phép trong code, DB, log, prompt, event
  hoặc response.
- API docs, ADR, runbook, version matrix và data documentation liên quan đã được cập nhật.
- Feature chạy được từ môi trường sạch bằng dependency/version đã pin.
- Có vertical result end-to-end có thể quan sát, kiểm thử và demo.
- Không phá public contract của layer khác; mọi breaking change có version và migration plan.
- Mọi ngoại lệ constitution đã được phê duyệt theo Governance và chưa quá hạn.

## Governance

Constitution này có ưu tiên cao hơn feature spec, plan, tasks, code convention và quyết định
không được ghi nhận khi có mâu thuẫn. Tài liệu cấp dưới MUST được sửa để tuân theo constitution
hoặc phải có ngoại lệ được phê duyệt. Mọi spec và plan MUST có Constitution Check; mọi pull
request MUST kiểm tra các nguyên tắc áp dụng.

### Amendment process

Đề xuất sửa constitution MUST:

1. Mô tả vấn đề governance và thay đổi nguyên tắc cụ thể.
2. Ghi phiên bản cũ, phiên bản đề xuất, loại semantic-version bump và lý do.
3. Liệt kê spec, plan, tasks, contract, migration, code và tài liệu bị ảnh hưởng.
4. Nêu migration hoặc compliance action, owner và thời hạn.
5. Được project owner hoặc người có thẩm quyền được ủy quyền phê duyệt trước khi áp dụng.
6. Cập nhật Sync Impact Report, ngày `Last Amended` và constitution trong cùng thay đổi.

Ngày `Ratified` là ngày constitution được phê chuẩn lần đầu và MUST không đổi qua các lần sửa,
trừ khi có bằng chứng ngày ban đầu bị ghi sai. Ngày phải dùng ISO `YYYY-MM-DD`.

### Versioning policy

- **MAJOR**: loại bỏ hoặc định nghĩa lại không tương thích một nguyên tắc nền tảng, dependency
  direction, data ownership hoặc governance rule.
- **MINOR**: thêm nguyên tắc hoặc mở rộng đáng kể nghĩa vụ/quality gate hiện có.
- **PATCH**: làm rõ câu chữ, sửa lỗi hoặc tinh chỉnh không thay đổi nghĩa vụ.

Mỗi amendment MUST ghi version cũ và mới, ngày, lý do, tác động và compliance action trong
Sync Impact Report. Version trong footer MUST khớp report.

### Ngoại lệ và kiểm tra tuân thủ

Ngoại lệ MUST được ghi trong ADR với nguyên tắc bị ảnh hưởng, lý do, phương án đã cân nhắc,
rủi ro, phạm vi, owner, ngày hết hạn và kế hoạch đưa hệ thống trở lại tuân thủ. Comment hoặc
TODO không có owner và deadline không tạo thành ngoại lệ hợp lệ. Ngoại lệ hết hạn là điều
kiện chặn release cho phần bị ảnh hưởng.

Constitution compliance MUST được kiểm tra khi lập plan, khi review pull request và trước mỗi
mốc demo/release. Project owner MUST rà soát constitution định kỳ theo milestone hoặc khi thay
đổi kiến trúc, security posture, AI governance hay cross-layer contract. Kết quả rà soát MUST
được ghi trong plan, pull request, ADR hoặc release evidence phù hợp.

**Version**: 1.0.0 | **Ratified**: 2026-09-09 | **Last Amended**: 2026-09-09
