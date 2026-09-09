# Implementation Plan: F000 — Project Bootstrap & Development Foundation

**Branch**: `main` (Spec Kit context: `001-project-bootstrap`) | **Date**: 2026-09-09 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-project-bootstrap/spec.md`

## Summary

F000 tạo một modular monolith khởi động được từ checkout sạch, gồm FastAPI, Celery worker,
PostgreSQL vận hành, PostgreSQL CRM demo và Redis. Feature cung cấp health/readiness,
baseline migration, smoke workflow bất đồng bộ có trạng thái bền vững và idempotency,
cấu hình local an toàn, contract OpenAPI/JSON Schema, quality gate dùng chung ở local/CI
và tài liệu vận hành đã kiểm chứng. F000 không tạo entity hay hành vi nghiệp vụ Layer 1.

Một application image chạy hai process role API/worker. PostgreSQL vận hành là nguồn sự thật
cho smoke run và audit; Redis chỉ làm broker. API commit durable dispatch intent trước khi
publish. Duplicate transport được xử lý bằng unique key, atomic claim và compare-and-set.

## Technical Context

**Language/Version**: CPython `3.12.11`, khóa bằng `.python-version`.

**Primary Dependencies**: `uv 0.12.7`; FastAPI `0.141.1`; Uvicorn `0.52.4`;
Pydantic `2.13.5`; pydantic-settings `2.15.0`; SQLAlchemy `2.0.52`; psycopg
`3.3.5`; Alembic `1.19.2`; Celery `[redis]` `5.6.3`; redis-py `6.4.0`. Dependency trực
tiếp pin exact trong `pyproject.toml`; dependency bắc cầu khóa bằng `uv.lock`.

**Storage**: Hai service/volume PostgreSQL `17.11-bookworm` độc lập cho operational và
CRM demo; chỉ operational nhận migration. Redis `7.4.11-bookworm` chỉ làm broker; application
image build từ `python:3.12.11-slim-bookworm`. Compose/Dockerfile pin tag đầy đủ và manifest
digest được kiểm tra; cấm `latest`.

**Testing**: pytest `9.1.1`, pytest-cov `7.1.0`, HTTPX `0.28.1`, Ruff `0.16.6`,
mypy `2.3.1`, detect-secrets `1.5.0`; unit, contract, integration/smoke, security
và architecture checks. Tổng line và branch coverage của `src/data_platform` ≥85%.

**Target Platform**: Linux x86-64 và Windows qua WSL2 + Docker Desktop; Linux containers;
GitHub Actions Linux CI. Không hỗ trợ Celery chạy trực tiếp trên native Windows.

**Project Type**: Python web service dạng modular monolith; một codebase/image, API và
worker là process riêng trong Docker Compose.

**Performance Goals**: Trên máy tham chiếu 4 CPU/8 GiB cho Docker, stack đã cache image/
dependency sẵn sàng trong 120 giây; health ≤5 giây; smoke deadline 60 giây. Đây là budget
nghiệm thu local, không phải SLO production.

**Constraints**: SQLAlchemy/psycopg đồng bộ; mọi wait/retry hữu hạn; API chỉ bind
`127.0.0.1`; PostgreSQL/Redis không publish ra host; không gọi Internet API nghiệp vụ sau
khi tải dependency/image; không dùng Airbyte, OpenMetadata, LLM, MCP, MinIO, Neo4j,
pgvector, Keycloak hoặc Vault.

**Scale/Scope**: Một Developer hoặc CI job; vài chục smoke run tổng hợp; một API, một
worker, hai PostgreSQL và một Redis. Không có throughput, HA, autoscaling, backup production
hoặc dữ liệu doanh nghiệp.

## Constitution Check

*GATE: phải đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Nguyên tắc | Gate thiết kế F000 | Kết quả |
| --- | --- | --- |
| I. Modular Monolith First | Một repository/image; API/worker chỉ là process role | PASS |
| II. Boundary | `foundation.api/workers/infrastructure → application → shared`; framework không vào application/kernel | PASS |
| III. Không import nội bộ xuyên layer | Chỉ foundation contract; architecture fixture kiểm tra layer tương lai, không tạo layer giả | PASS |
| IV. Data ownership | `platform_core` sở hữu smoke/audit; CRM là DB riêng, không nhận migration | PASS |
| V. Contract first | OpenAPI 3.1 và JSON Schema trước code, version `1.0` | PASS |
| VI. Handoff | Chỉ bàn giao convention/runtime cho F001; chưa có DataAsset/Evidence/ProcessingPlan | PASS |
| VII. Provenance/version | Build/revision, fingerprint, fixture version và logical task được giữ | PASS |
| VIII–IX. AI/agent | Không có AI/agent; smoke task không được gọi là agent | PASS (không áp dụng AI) |
| X. Security/isolation | Runtime secret file, local identity, tenant/environment check, localhost, redaction, audit | PASS |
| XI. Recoverability | Durable row, scoped key, bounded retries/deadline, terminal CAS | PASS |
| XII. Testable | FR/AC ánh xạ unit/contract/integration/security/architecture/walkthrough | PASS |
| XIII. Observable | Correlation/task ID, state, attempt, duration, error và dependency status | PASS |
| XIV. Spec-first | Spec → plan → tasks → analyze → implement; quickstart chứng minh vertical flow | PASS |
| XV. Smallest slice | Không có platform nặng, connector, UI, generic workflow hay entity tương lai | PASS |

Không có ngoại lệ constitution hoặc ADR bắt buộc trước implementation.

### Kiểm tra lại sau thiết kế Phase 1

| Bằng chứng | Kết quả |
| --- | --- |
| [research.md](./research.md) chốt dependency, budget, security, migration/recovery; không còn clarification | PASS |
| [data-model.md](./data-model.md) có owner, invariant, unique key, state transition; không có schema nghiệp vụ | PASS |
| [OpenAPI](./contracts/openapi.yaml) và [queue schema](./contracts/smoke-task.schema.json) version `1.0`, loại secret khỏi queue | PASS |
| [quickstart.md](./quickstart.md) bao phủ clean bootstrap, fault, isolation, restart và gates | PASS |
| Durable smoke row làm dispatch intent có replay cùng key; không tuyên bố exactly-once transport | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/001-project-bootstrap/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml
│   └── smoke-task.schema.json
├── checklists/requirements.md
└── tasks.md                       # do $speckit-tasks tạo, không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── .github/workflows/quality.yml
├── docs/
│   ├── architecture/boundaries.md
│   ├── runbooks/local-development.md
│   └── version-matrix.md
├── infra/compose.yml
├── migrations/
│   ├── env.py
│   └── versions/f000_0001_foundation.py
├── scripts/
│   ├── dev.py
│   ├── check_architecture.py
│   └── verify_contracts.py
├── src/data_platform/
│   ├── bootstrap.py
│   ├── shared/
│   │   ├── kernel/
│   │   ├── contracts/
│   │   └── observability/
│   └── foundation/
│       ├── api/
│       ├── application/{ports,use_cases}/
│       ├── contracts/
│       ├── infrastructure/{configuration,db,queue}/
│       └── workers/
└── tests/{architecture,contract,integration,security,unit}/
```

**Structure Decision**: `foundation` sở hữu health, local access, migration và diagnostic
smoke. `shared` chỉ có primitive/contract/observability mà API và worker cùng dùng.
`bootstrap.py` là composition root duy nhất. `layer1` được tạo ở F001 khi có hành vi thật;
layer2–5 chỉ xuất hiện cùng feature tương ứng. Layer về sau chỉ dùng public contract, không
import persistence/task nội bộ của foundation.

## Complexity Tracking

Không có vi phạm constitution. Hai process dùng chung code/image vẫn là modular monolith.
Hai PostgreSQL service là yêu cầu tách nguồn CRM khỏi operational state, không phải service
business riêng.

## Design Decisions

### Bootstrap và cấu hình

`scripts/dev.py` là điểm vào đa nền tảng cho `bootstrap/up/down/restart/migrate/health/
smoke/quality/verify/logs/doctor`. Script chỉ điều phối uv, Docker và HTTP. `bootstrap`
validate prerequisite, tạo config/secret local bị ignore khi thiếu, kiểm tra port và hai DB
identity, render Compose, start dependency, migrate có lock, start API/worker rồi probe hữu
hạn. Chạy lại giữ secret, volume và revision; không reset state.

Settings dùng Pydantic strict. Environment, `environment_id`, `tenant_id`, budget, build
và resource identity là bắt buộc. Password và dev bearer token đọc từ file mount
`.secrets/<compose-project>/`; `.env.example` chỉ có giá trị không nhạy cảm và đường dẫn
mẫu. Identity DB là tuple canonical host/port/database; trùng identity bị từ chối trước
migration.

Development dùng Compose project `data-platform-dev`. Test/CI dùng project name và suffix
từ random run ID, không đọc `.env.local`; validator từ chối identity/name thuộc development.
Cleanup dùng đúng project name đã tạo, không dùng wildcard.

### API, access context và health

`GET /health`, `/docs`, `/openapi.json` là các endpoint anonymous duy nhất và chỉ được
publish trên localhost. Health không lộ host, DSN, credential hoặc raw exception. Nó kiểm tra
operational DB, Alembic compatibility và Redis PING; worker/CRM được ghi rõ ngoài scope.
Broker down trong khi DB/migration tốt là `degraded`; DB down hoặc revision sai là
`unhealthy`; chỉ tất cả check pass mới `healthy`. HTTP là 200/503 tương ứng.

Smoke API dùng bearer token sinh lúc bootstrap, ánh xạ server-side tới actor. Request phải có
đúng `X-Environment-ID` và `X-Tenant-ID`; token so sánh constant-time. Context sai bị từ
chối trước query. Token không vào log/task/DB/response. Correlation UUID hợp lệ được tiếp nối;
nếu thiếu API sinh mới và trả ở header/body.

### Smoke workflow, idempotency và recovery

POST tính SHA-256 từ canonical JSON payload rồi insert/fetch `platform_core.smoke_runs`
theo unique `(environment_id, tenant_id, actor_id, idempotency_key)`. Cùng key/fingerprint
trả cùng run; key cũ với fingerprint khác trả 409. Row được commit `QUEUED/PENDING` trước
khi publish message chỉ chứa ID/reference/context.

Mỗi submit có publish budget 5 giây, tối đa ba lần thử (initial + hai retry, delay 1/2 giây,
không vượt deadline). Ack chuyển dispatch sang `PUBLISHED`; ack mơ hồ hoặc hết budget
chuyển `UNCONFIRMED` và trả 503 kèm run ID/status URL. Retry cùng key có thể publish lại
khi run còn queued và chưa deadline. Duplicate message được phép.

API luôn đặt Celery transport task ID bằng logical run UUID. Worker validate message `1.0`,
nạp row theo context/deadline và atomic claim. Delivery đầu đặt `RUNNING` với execution token;
redelivery cùng token được tăng attempt, token khác thoát.
Transient failure tối đa ba execution attempt với delay 1/2 giây; contract/config/auth/
permission không retry. Soft/hard limit 5/10 giây; Redis visibility timeout 30 giây.
PostgreSQL, không phải Celery result backend, giữ kết quả có thẩm quyền.

Worker ghi terminal bằng CAS. GET hoặc startup reconciliation chuyển run chưa terminal quá
deadline thành `TIMED_OUT`: `DISPATCH_UNCONFIRMED` nếu chưa xác nhận publish, hoặc
`WORKER_DEADLINE_EXCEEDED` nếu đã publish/running. Callback muộn không đổi terminal state.
State và idempotency được giữ ít nhất 24 giờ; chưa có scheduler cleanup hay workflow engine.

Durable row là dispatch intent có thể tìm/replay theo same key và luôn kết thúc hữu hạn. Đây
là guarantee tương đương đủ cho diagnostic F000; không phải transactional outbox và không
được tái dùng cho business event/catalog publication của F001+.

### Migration

Alembic dùng custom version table `public.alembic_version_foundation`, head `f000_0001`;
baseline revision tạo schema `platform_core`, `smoke_runs`, `audit_events`, không tạo
DataSource/DataAsset/SchemaField. Runner lấy
PostgreSQL session advisory lock dành cho operational DB, poll ≤10 giây, unlock trong
`finally`; toàn upgrade ≤60 giây. Không lấy được lock thì trả controlled error.

Startup/readiness so sánh current heads với revision build hỗ trợ. Sai/nhiều head chặn
readiness/task. Recovery chỉ sửa config, restore volume copy/backup hoặc chạy migration hỗ
trợ; không tự stamp, downgrade, drop schema/xóa volume. CRM không nhận Alembic URL/command.

### Security, audit và observability

Threats chính: secret trong URL/log; token/context spoof; đọc run tenant khác; queue message
giả; duplicate; test trỏ nhầm development; diagnostic lộ topology. Controls: per-service
secret file, log/error allowlist, constant-time token, server-side actor, predicate tenant/
environment ở mọi query/update, schema validation, CAS/unique key, config guard và sanitized
health.

Mọi POST/GET smoke thành công hoặc bị từ chối tạo audit actor/action/target/environment/
tenant/correlation/result/error/time. Audit DB append-only và structured log cùng correlation.
Payload, token, password, DSN, raw exception/header không được lưu. Fixture chỉ có UUID và
`ping`.

JSON log dùng stdlib logging với UTC timestamp và allowlist: `service`, `build_version`,
`operation`, `state`, `duration_ms`, `correlation_id`, `environment_id`,
`tenant_id`, `task_id`, `attempt`, `error_code`. Redactor xử lý URL/password/token
trước sink. Dashboard/OpenTelemetry backend ở ngoài scope.

### Quality gate và CI

`scripts/dev.py quality` là command chung local/GitHub Actions: lock consistency → Ruff
format/check → mypy strict → unit/contract/security/architecture + coverage ≥85% → Compose
config validation → detect-secrets. `verify` thêm isolated Compose, migration, API/worker
integration và fault scenarios. CI dùng `uv sync --frozen`, run ID/resource riêng, ephemeral
secret files và cleanup đúng project. GitHub Action dependency pin commit SHA; version matrix
ghi tên release.

Architecture check dùng Python `ast`: cấm FastAPI/SQLAlchemy/Celery trong kernel/application,
cấm application import infrastructure, cấm layer import internal layer khác, chỉ
`bootstrap.py` wiring implementation. Positive/negative fixtures chứng minh rule khi chưa
có layer thật.

## Contract and Compatibility Strategy

- [OpenAPI 3.1](./contracts/openapi.yaml) là contract review; generated OpenAPI phải
  semantic-diff khớp trong test.
- [Queue JSON Schema](./contracts/smoke-task.schema.json) đặt `additionalProperties: false`;
  worker từ chối message sai trước mutation.
- F000 hỗ trợ exact `schema_version=1.0`. Bản additive sau phải cập nhật producer/consumer/
  tests; breaking change tăng major.
- Producer/correlation/environment/tenant/time áp dụng cho contract nền; idempotency cho
  mutation/task. Health không có idempotency/source/payload reference vì là observation.
  Queue có payload checksum nhưng không có payload/credential.

## Verification Strategy and Traceability

| Phạm vi | Automated evidence | AC/SC |
| --- | --- | --- |
| Bootstrap/restart | isolated Compose + independent walkthrough | AC-001,013,015,023; SC-001 |
| Health/error/version | schema contract + dependency faults | AC-002,003,016,017,022; SC-002,011 |
| Migration | blank/repeat/concurrent/incompatible tests | AC-004,005,017; SC-003 |
| Worker/recovery | real Redis/Postgres, duplicate/concurrent, kill/restart, timeout | AC-006,007,018,019,025; SC-004 |
| Quality/CI | intentional failing fixtures + clean GitHub run | AC-010,011,014; SC-005 |
| Security/isolation | canary across files/DB/log/message/API; wrong context; parallel runs | AC-008,012,020,024,026; SC-006–009 |
| Architecture | positive/negative AST fixtures + F001 extension review | AC-021; SC-010 |

Manual walkthrough ghi date, platform, version, commit, elapsed time và can thiệp. Nó chỉ
chứng minh docs/onboarding, không thay automated test.

## Delivery Order for `$speckit-tasks`

1. Khóa toolchain/version, skeleton, config model và safe dev command.
2. Compose networks/secrets, hai database identity, migration và concurrency lock.
3. Shared error/context/logging; health/readiness và OpenAPI checks.
4. Durable smoke repository/use cases; queue contract, worker và recovery.
5. Local access, audit, redaction và isolation guards.
6. Unit/contract/architecture/security, rồi integration fault/restart/concurrency tests.
7. GitHub Actions gọi cùng quality/verify; runbook/version matrix và walkthrough evidence.

Mỗi task phải liên kết FR/AC và kết thúc bằng test độc lập. Không thêm F001, Airbyte/
OpenMetadata hoặc business-layer skeleton trong F000.
