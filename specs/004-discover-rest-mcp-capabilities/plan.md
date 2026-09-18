# Implementation Plan: F003 — Discover REST API and MCP Capabilities

**Branch**: `main` (Spec Kit context: `004-discover-rest-mcp-capabilities`) | **Date**:
2026-09-18 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from
`specs/004-discover-rest-mcp-capabilities/spec.md`

## Summary

F003 mở rộng vertical slice Layer 1 hiện có để Data Engineer đăng ký và khám phá metadata từ
OpenAPI 3.1.1 hoặc MCP 2025-11-25, chuẩn hóa operation/resource/template/tool vào canonical
DataAsset, đánh version/diff và công bố snapshot hoàn chỉnh. REST và MCP là hai subflow độc
lập nhưng dùng chung source, run, asset, issue, provenance và publication contracts.

Giải pháp triển khai tuần tự: shared v3 extension → F003A REST/OpenAPI → F003B MCP. OpenAPI
adapter dùng `openapi-spec-validator` và bounded reference graph; MCP adapter dùng official
SDK 1.x đúng revision 2025-11-25. Tool policy là deterministic metadata
classification; application không có port để gọi business operation, đọc resource hay gọi
tool. API v1/v2 và queue message v1.0 giữ tương thích.

## Technical Context

**Language/Version**: CPython `3.12.11`.

**Primary Dependencies**: Giữ FastAPI `0.141.1`, Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
psycopg `[binary]` `3.3.5`, Alembic `1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`,
jsonschema `4.25.1`; chuyển `PyYAML==6.0.3` sang runtime và thêm `httpx==0.28.1`,
`openapi-spec-validator==0.8.5`, `referencing==0.37.0`, `rfc8785==0.1.4` cùng official
`mcp==1.29.0` không CLI extras. Không thêm crawler, OpenAPI runtime request client, policy
engine hay LLM dependency.

**Storage**: Operational PostgreSQL tiếp tục giữ Layer 1 state trong `layer1_catalog`; Redis
chỉ làm broker. Managed OpenAPI documents và MCP fixture output là external metadata sources;
queue/database configuration chỉ giữ references và closed metadata, không giữ credential hay
business/resource payload.

**Testing**: pytest `9.1.1`, pytest-cov `7.1.0`, HTTPX test transport, jsonschema, Ruff, mypy,
detect-secrets; static OpenAPI fixtures, fake approved document fetcher, local MCP SDK fixture
server với forbidden-operation counters, contract v1/v2/v3 regression, migration/repository
integration và hai independent E2E flows.

**Target Platform**: Linux container; local Linux hoặc Windows qua WSL2 + Docker Desktop; một
API process và một Celery worker trong modular monolith. Trusted stdio MCP chỉ là local/test
configuration đã allowlist.

**Project Type**: Python web service với background worker, operational catalog và external
metadata adapters cho PostgreSQL, PDF collection, REST/OpenAPI và MCP.

**Performance Goals**: Không đặt production throughput SLO. API submit chỉ tạo durable run và
trả reference. Mỗi gold subflow hoàn tất walkthrough dưới 10 phút. Gold REST catalog có 5
in-scope operations; gold MCP catalog có 2 resources, 1 template và 4 tools. Unchanged rerun
tạo 0 version.

**Constraints**: Metadata-only; OpenAPI `3.1.1`; MCP `2025-11-25`; no REST business call, MCP
resource read, prompt expansion hoặc tool invocation; one effective active discovery/source;
complete snapshot trước missing; atomic publication; credential reference-only; tenant scope.
PoC defaults: OpenAPI document 5 MiB, tối đa 20 documents/25 MiB tổng và reference depth 32;
MCP tối đa 100 pages/10,000 items và 5 MiB mỗi response. Các giá trị là configurable finite
budget, không phải production SLO.

**Scale/Scope**: Hai source types (`REST_API`, `MCP`), ba canonical asset types mới
(`API_OPERATION`, `MCP_RESOURCE`, `MCP_TOOL`), một REST fixture và một MCP fixture. Một tenant
demo nhưng persistent invariants hỗ trợ multi-tenant. Không HA, scheduler, broad provider
matrix, full OAuth, dashboard, load tuning hay advanced hardening.

## Constitution Check

*GATE: đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Principle | Gate F003 | Result |
| --- | --- | --- |
| I. Modular Monolith | Hai adapters trong repo/image hiện có; không tạo service | PASS |
| II. Boundary | Protocol SDK/fetch ở infrastructure; policy/canonical rules ở domain/application; bootstrap wiring | PASS |
| III. Cross-layer imports | Toàn bộ F003 thuộc Layer 1; external systems sau ports | PASS |
| IV. Data ownership | Layer 1 tiếp tục sở hữu `layer1_catalog`; upstream chỉ được đọc metadata | PASS |
| V. Contract first | Shared `/api/v3` và task-v1 compatibility được thiết kế trước implementation | PASS |
| VI. Handoff | Layer 1 công bố DataAsset/MetadataVersion/provenance; không business/resource payload | PASS |
| VII. Provenance/version | Stable identities, canonical fingerprints, immutable versions, complete snapshots | PASS |
| VIII. Human-governed AI | Không dùng AI/LLM; tool state không tự cấp quyền thực thi | PASS |
| IX. Agent side effects | Không có autonomous agent; MCP adapter không có invocation port | PASS |
| X. Security/isolation | Reference-only credential, tenant scope, default-deny tool policy; hardening ngoài scope | PASS |
| XI. Recoverability | Shared async run, idempotency, finite retry/deadline/cancel and atomic publish | PASS |
| XII. Testable | Gold fixtures, counters, domain/contract/integration/E2E evidence | PASS |
| XIII. Observable | Shared correlation/safe error/run summary/issues; không thêm telemetry backend | PASS |
| XIV. Spec-first/vertical | Specify → plan → tasks; independent REST/MCP vertical outcomes | PASS |
| XV. Smallest slice | Ba direct dependencies, two adapters, one shared migration; no platform rewrite | PASS |

Không có Constitution violation hoặc ADR ngoại lệ bắt buộc.

### Kiểm tra lại sau thiết kế Phase 1

| Evidence | Result |
| --- | --- |
| [research.md](./research.md) khóa dependencies, profiles, acquisition, reference graph, identity, MCP lifecycle và policy; không còn unknown | PASS |
| [data-model.md](./data-model.md) mở rộng shared polymorphic rows/documents; không tạo REST/MCP catalog song song | PASS |
| [OpenAPI v3](./contracts/openapi.yaml) là shared multi-source contract; [task schema v1](./contracts/operation-task.schema.json) giữ reference-only | PASS |
| [quickstart.md](./quickstart.md) chứng minh hai subflow độc lập, unchanged/drift/missing và zero forbidden calls | PASS |
| v1/v2 source/run/asset projections và PostgreSQL/PDF identities/fingerprints được khóa bằng regression tests | PASS |
| Chỉ direct invariant tests cho credential, tenant, approved reference và zero action; environment/operations hardening được defer | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/004-discover-rest-mcp-capabilities/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml
│   └── operation-task.schema.json
├── checklists/requirements.md
└── tasks.md                       # do $speckit-tasks tạo; không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── docs/
│   └── version-matrix.md                   # pin OAS/MCP/adapter dependency versions
├── infra/
│   └── fixtures/
│       ├── openapi/
│       │   ├── v1/                         # gold Customer 360/Returns contract
│       │   ├── v2/                         # schema/policy/removal variants
│       │   └── external/                   # allowed/blocked/unresolved refs
│       └── mcp/
│           └── server.py                   # resources/templates/tools + counters
├── migrations/layer1/versions/
│   └── f003_0003_rest_mcp_capabilities.py
├── scripts/
│   ├── dev.py                              # rest-fixture/mcp-fixture/F003 demo commands
│   └── verify_contracts.py                 # v1/v2 regression + v3/task validation
├── src/data_platform/
│   ├── bootstrap.py                        # adapter/resolver registry wiring
│   └── layer1/
│       ├── domain/
│       │   ├── source.py                   # REST/MCP configuration branches
│       │   ├── scope.py                    # operation/capability scopes
│       │   ├── operation.py                # shared complete state machine
│       │   ├── metadata.py                 # protocol identities/metadata/diffs
│       │   └── tool_policy.py              # deterministic risk/policy decision
│       ├── application/
│       │   ├── ports/
│       │   │   ├── catalog.py              # generic atomic snapshot publication
│       │   │   ├── connector.py            # REST/MCP connector protocols/scans
│       │   │   ├── credentials.py          # ephemeral HTTP/MCP credential branches
│       │   │   ├── metadata_document.py    # approved managed/HTTPS fetch boundary
│       │   │   └── server_definition.py    # trusted stdio definition resolver
│       │   └── use_cases/
│       │       ├── register_source.py
│       │       ├── update_source.py
│       │       ├── execute_operation.py    # shared dispatch + REST/MCP execution
│       │       └── queries.py
│       ├── contracts/
│       │   ├── v3/{common.py,sources.py,operations.py,assets.py}
│       │   └── errors.py
│       ├── infrastructure/
│       │   ├── db/{models.py,repository.py}
│       │   ├── openapi/
│       │   │   ├── connector.py            # document-to-operation observations
│       │   │   ├── fetcher.py              # managed/approved HTTPS bytes
│       │   │   └── references.py           # bounded URI/JSON Pointer graph
│       │   └── mcp/
│       │       ├── connector.py             # initialization + list only
│       │       ├── credentials.py
│       │       └── server_definitions.py
│       ├── api/
│       │   └── v3/{router.py,sources.py,operations.py,assets.py}
│       └── workers/operation_task.py        # registry dispatch by source type
└── tests/
    ├── contract/                            # shared v3 + exact v1/v2/task v1
    ├── integration/layer1/                  # migration/repository/adapter/atomic publish
    ├── security/                            # direct F003 invariants only
    ├── unit/layer1/                         # identity/scope/ref/policy/fingerprint/diff
    └── e2e/                                 # independent REST and MCP gold flows
```

**Structure Decision**: Không tạo layer, service hoặc catalog mới. F003 thêm sibling types
trong cùng Layer 1 và generalize connector/snapshot/publication ports đã có. OpenAPI validator,
HTTP transport và MCP SDK chỉ xuất hiện sau infrastructure ports. Domain policy không import
SDK/framework; `bootstrap.py` là nơi duy nhất lắp concrete adapters.

## Complexity Tracking

Không có Constitution violation. `/api/v3` là version chung bắt buộc vì `/api/v2` có closed
source/asset/run/result enums; đây không phải REST/MCP endpoint family. Một migration expand
shared tables/documents là nhỏ hơn và đúng ownership hơn tạo protocol tables/catalog riêng.

## Design Decisions

### Shared compatibility trước protocol adapters

Giữ `/api/v1`, `/api/v2`, queue `Layer1OperationTaskV1`, PostgreSQL UUID/fingerprint và PDF
path/fingerprint byte-for-byte. Thêm v3 closed unions và source/asset discriminator branches.
Worker tiếp tục nhận only tenant/source/run/correlation references rồi load pinned state.

### Generic snapshot publication

`CompleteDiscoverySnapshot` đổi tên các counter/subject field file-specific thành
provider-neutral. Repository có một publication algorithm cho mọi canonical candidates:
validate pinned run, dedupe identity, create/update immutable version, persist issues, update
observation/lifecycle, perform missing transition, update source pointer và terminal run trong
một transaction. Existing adapters được adapted vào envelope, không rewrite.

Incomplete REST/MCP result chỉ complete run ở `PARTIAL_SUCCESS` với safe summary/issues; nó
không gọi publication. Failed/cancelled/timed-out run cũng không thay current catalog.

### Shared lifecycle extension

Domain/persistence thêm `STARTING`, `PARTIAL_SUCCESS`, `CANCEL_REQUESTED`, `CANCELLED`,
`TIMED_OUT`. Existing v1/v2 projection tiếp tục nhận vocabulary cũ cho flows cũ. Internal first
absence giữ `NOT_OBSERVED` để bảo toàn F002; v3 biểu diễn business lifecycle là `MISSING`.
`consecutive_missing_count` chỉ tăng từ complete snapshot và chuyển `DEPRECATED` theo policy
default 3.

### OpenAPI acquisition and references

Configuration chứa closed managed-reference/approved-HTTPS union, optional server selection/
override và credential reference. Fetch port trả immutable bytes/checksum/provenance. Parser
strict-safe-load JSON/YAML (reject duplicate/non-string keys, unsupported tags và non-finite
numbers), yêu cầu exact supported 3.1 profile và validate document. Reference graph resolve
local/relative/external URI qua cùng approved fetch port, phân biệt OAS Reference Object với
JSON Schema `$ref`, áp dụng `$id`/`$anchor`; visited node + edge/depth/document/byte budgets
ngăn cycle/unbounded expansion.

### REST operation normalization

Identity hash dùng `[tenant, source, "API_OPERATION", METHOD, normalized_path]`. Path giữ
case, percent encoding, repeated/trailing slash và template variable name; một collision key
riêng chặn `/users/{id}` cùng `/users/{name}`. `operationId` là alias. Scope rule có effect +
optional path/method/tags; tất cả selector populated phải match, deny thắng allow. Canonical
fingerprint F003 dùng RFC 8785/JCS `sha256-jcs-f003-v1`, sort unordered sets nhưng giữ
semantic arrays; loại run/time/raw reference. F001/F002 fingerprint giữ nguyên. Service
metadata ở run/snapshot result, operation metadata ở versioned asset.

### MCP adapter boundary

Official SDK 1.29.0 được profile-gate `2025-11-25`. Remote branch dùng Streamable HTTP; local branch
resolve `server_definition_ref` thành executable + fixed argv, không shell string. Adapter chỉ
expose initialize/capability-list methods. Prompts chỉ được ghi advertised summary. Không có
application port cho resource read, subscription, prompt get, sampling, elicitation hoặc
tool call.

### Tool policy

Domain evaluator chỉ dùng validated annotations + source allowlist + versioned internal policy:
side effect → `SIDE_EFFECTING`/approval-or-deny; thiếu/mâu thuẫn → `UNKNOWN`/deny; read-only
annotation + non-destructive + allowed internal policy → `READ_ONLY_CANDIDATE`/
`READ_ONLY_ALLOWED`. Name/description không là evidence. Policy result/version nằm trong
fingerprint để policy drift tạo asset version.

### Persistence and query

Migration expand source/config/scope/asset/run checks, thêm generic issue subject/location,
protocol/profile provenance, missing count và new metadata union branches. Không drop/rename
legacy columns hoặc rewrite IDs. v3 query thêm asset type/lifecycle/risk/policy filters và
version comparison; cross-tenant lookup vẫn conceal bằng not-found.

### Verification emphasis

Ưu tiên domain rules, contract/migration compatibility, adapter contract, atomic publication
và hai E2E gold flows. Fixture counters là acceptance evidence cho zero business call/resource
read/tool invocation. Chỉ security tests trực tiếp cho credential reference, tenant concealment,
approved reference boundary và no-action invariant; không thêm production OAuth, IAM/TLS,
load/HA, dashboard hoặc support workstream.
