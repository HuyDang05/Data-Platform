# Phase 0 Research — F000 Project Bootstrap

**Date**: 2026-09-09

**Status**: Complete — mọi câu hỏi kỹ thuật đã được chốt

Tài liệu này chốt các lựa chọn triển khai còn mở trong spec. Các nguồn dự án ưu tiên là
[Project Constitution](../../.specify/memory/constitution.md), tab “Thiết kế chi tiết Layer 1”
và tab “Quy trình phát triển layer 1” đã dẫn trong [spec.md](./spec.md). Phiên bản package
được kiểm tra lại trên nguồn chính thức tại ngày lập plan.

## R01 — Kiến trúc và module owner

**Decision**: Dùng modular monolith, một repository và một application image. API và Celery
worker là hai process role. Module `data_platform.foundation` sở hữu F000; `shared` chỉ
giữ ID, clock, base error, foundation contract và observability mà API/worker cùng dùng.
`bootstrap.py` là composition root. Chưa tạo `layer1` đến khi F001 có use case thật.

**Rationale**: Giữ boundary và hướng dependency theo constitution, đồng thời tránh các
package/entity rỗng cho Layer 1–5. API và worker là hai consumer thực tế của phần shared.

**Alternatives considered**:

- Microservices riêng API/worker: tăng vận hành và không có ownership/load khác biệt.
- Đặt smoke vào Layer 1: biến diagnostic nền thành domain của connectivity.
- Tạo trước đủ năm layer: tạo abstraction không có use case và làm quality gate xanh giả.

## R02 — Python và dependency management

**Decision**: CPython `3.12.11`, uv `0.12.7`, `pyproject.toml`, `.python-version` và
`uv.lock`. Direct dependency pin exact; local/CI dùng `uv sync --frozen`. Chỉ nâng
version qua thay đổi có chủ đích, regenerate lock và chạy lại full gate.

**Rationale**: Project playbook chọn Python 3.12 và uv. uv mô tả `uv.lock` là lockfile
xuyên platform lưu exact resolution; `--frozen` dùng lockfile mà không tự cập nhật.

**Alternatives considered**:

- requirements.txt không có lock graph chuẩn: khó giữ cùng resolution xuyên môi trường.
- Chỉ khóa major/minor: resolver có thể đổi behavior vào ngày demo.
- Tự động lấy latest ở CI: phá reproducibility và che drift.

**Primary sources**:

- [uv locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/)
- [uv project layout and lockfile](https://docs.astral.sh/uv/concepts/projects/layout/)
- [uv Python versions](https://docs.astral.sh/uv/concepts/python-versions/)

## R03 — Dependency baseline

**Decision**: Runtime pin FastAPI `0.141.1`, Uvicorn `0.52.4`, Pydantic `2.13.5`,
pydantic-settings `2.15.0`, SQLAlchemy `2.0.52`, psycopg `3.3.5`, Alembic
`1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`. Dev pin pytest `9.1.1`,
pytest-cov `7.1.0`, HTTPX `0.28.1`, Ruff `0.16.6`, mypy `2.3.1` và
detect-secrets `1.5.0`. Transitive versions nằm trong `uv.lock`.

**Rationale**: Đây là các stable release kiểm tra được và hỗ trợ Python 3.12; redis-py 6.4.0
nằm trong constraint `redis<6.5` của Kombu 5.6 Redis extra và hỗ trợ Redis 7.4. Chọn sync DB
access phù hợp Celery worker và playbook, tránh trộn async/sync trong PoC.

**Alternatives considered**:

- Async SQLAlchemy: không có concurrent workload yêu cầu và làm transaction/recovery phức tạp.
- Structlog/Tenacity/import-linter: stdlib logging, bounded retry rõ và AST checker đáp ứng
  F000 với ít dependency hơn.
- FastAPI `BackgroundTasks`: không có durable broker/worker process, không đáp ứng crash test.

**Primary package records**:

- [FastAPI on PyPI](https://pypi.org/project/fastapi/)
- [Pydantic on PyPI](https://pypi.org/project/pydantic/)
- [SQLAlchemy on PyPI](https://pypi.org/project/SQLAlchemy/)
- [psycopg on PyPI](https://pypi.org/project/psycopg/)
- [Alembic on PyPI](https://pypi.org/project/alembic/)
- [Celery on PyPI](https://pypi.org/project/celery/)
- [Kombu 5.6.2 package metadata](https://pypi.org/pypi/kombu/5.6.2/json)
- [redis-py 6.4.0 on PyPI](https://pypi.org/project/redis/6.4.0/)
- [pytest on PyPI](https://pypi.org/project/pytest/)
- [Ruff on PyPI](https://pypi.org/project/ruff/)

## R04 — Container services và network

**Decision**: Docker Compose chạy API, worker, operational PostgreSQL, CRM PostgreSQL và
Redis. Hai DB dùng service, database name, user, secret và volume riêng. API nối edge network
để bind `127.0.0.1`; API/worker/dependencies cùng core internal network. PostgreSQL/Redis
không publish host port. Application base dùng `python:3.12.11-slim-bookworm`; service image
dùng `postgres:17.11-bookworm` và `redis:7.4.11-bookworm`, kèm multi-arch manifest digest
được ghi ở implementation.

**Rationale**: Hai database identity độc lập ngăn migration platform chạm CRM. Compose
project name tạo namespace resource tự nhiên cho dev/test/CI. Localhost binding thu hẹp
surface, còn internal service DNS vẫn hỗ trợ F001.

**Alternatives considered**:

- Hai database trong cùng PostgreSQL instance: logic tách được nhưng blast radius và credential
  vẫn dùng chung service.
- Publish mọi port ra host: không cần cho quickstart, tăng surface.
- Kubernetes: vượt phạm vi bootstrap khóa luận.

**Primary sources**:

- [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/)
- [PostgreSQL official image tags](https://hub.docker.com/_/postgres)
- [Redis official image tags](https://hub.docker.com/_/redis)

## R05 — Secret và local identity

**Decision**: Bootstrap sinh random operational/CRM password và development bearer token
vào `.secrets/<compose-project>/`, bị ignore. Compose mount theo service; Postgres dùng
`POSTGRES_PASSWORD_FILE`, application dùng `*_FILE` settings. `.env.example` không có
secret. Bearer token map server-side tới một local actor; smoke request phải có đúng
environment/tenant header. Health/docs anonymous nhưng localhost-only và sanitized.

**Rationale**: File secret tránh secret trong Compose, environment dump và URL. Runtime
identity/context đủ để test auth, isolation và audit mà không kéo production IdP vào F000.

**Alternatives considered**:

- Credential mặc định commit trong Compose: vi phạm FR-008/constitution.
- Token/DSN trong env: dễ xuất hiện trong inspect, debug log hoặc exception.
- Keycloak/OIDC: là production IAM đã out of scope.
- Anonymous smoke endpoint: không kiểm chứng được access/context/audit.

**Primary sources**:

- [Docker Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [FastAPI security tools](https://fastapi.tiangolo.com/reference/security/)

## R06 — Health semantics

**Decision**: Health kiểm operational DB query, migration compatibility và Redis PING song
song với timeout 2 giây/check, overall 5 giây. Worker và CRM ngoài scope được khai báo trong
response. Kết quả:

| Điều kiện | Overall | HTTP |
| --- | --- | --- |
| DB + migration + broker pass | `healthy` | 200 |
| DB/migration pass, broker fail | `degraded` | 503 |
| DB fail hoặc migration incompatible/unknown do DB fail | `unhealthy` | 503 |

**Rationale**: API có thể phục vụ status read khi broker down nhưng không nhận smoke mới;
DB/migration sai làm nguồn sự thật không an toàn. Status không suy diễn worker health.

**Alternatives considered**:

- Chỉ process liveness: có thể xanh khi dependency hỏng.
- Health gọi worker ping: Celery inspect có timing không ổn định và trộn readiness với US4.
- Bao gồm CRM: F000 chỉ provision CRM, source connection test thuộc F001.

## R07 — Durable smoke state và idempotency

**Decision**: PostgreSQL giữ một `smoke_runs` row trước publish. Unique key có scope
environment/tenant/actor; canonical payload SHA-256 phát hiện key reuse sai. Celery message
chỉ mang run reference/context/checksum. DB state là nguồn truth; Celery result backend bị
tắt/ignore. Atomic claim và optimistic version/CAS bảo đảm một effective result.

**Rationale**: Celery `AsyncResult(PENDING)` không phân biệt unknown task với queued task,
và broker không giữ audit/idempotency business state. Durable row sống qua API/worker restart.
Exactly-once transport không thực tế; idempotent effect là guarantee cần thiết.

**Alternatives considered**:

- Chỉ dùng Celery result backend: không đủ context/audit/conflict detection.
- Khóa Redis idempotency: mất cùng broker/reset và tạo hai source of truth.
- Generic workflow engine: vượt F000.

## R08 — Publish gap và recovery

**Decision**: Row commit ở `QUEUED/PENDING`, sau đó publish có budget 5 giây và tối đa ba
lần thử với delay 1/2 giây. Publish ack → `PUBLISHED`; ack mơ hồ/hết budget →
`UNCONFIRMED` + 503 có run ID. Same-key retry có thể publish lại trước deadline. Mọi publish
dùng Celery task ID bằng logical run UUID để retry/redelivery giữ một execution token ổn định.
GET/startup reconciliation materialize timeout; không background replay hàng loạt.

**Rationale**: Crash giữa commit/publish vẫn để lại intent; client retry cùng key tiếp tục
được. Nếu không retry, deadline tạo terminal state rõ. Duplicate publish vô hại nhờ DB claim.
Điều này đủ cho diagnostic F000 và giải trình nghĩa vụ “outbox hoặc tương đương” của
constitution.

**Alternatives considered**:

- Publish trước DB commit: worker có thể không tìm thấy run.
- Full transactional outbox dispatcher/scheduler: cần lifecycle/lease/monitoring vượt feature.
- Báo publish timeout là “chưa gửi”: sai khi broker ack bị mất.

## R09 — Worker retry, crash và deadline

**Decision**: Trạng thái `QUEUED → RUNNING → SUCCEEDED|FAILED`; `QUEUED|RUNNING →
TIMED_OUT`. Worker soft/hard limit 5/10 giây, global deadline 60 giây. Transient execution
có tối đa ba attempt, delay 1/2 giây. Redis visibility timeout 30 giây. Atomic claim lưu
execution token; same-token redelivery được tiếp tục trong DB attempt budget, token khác thoát.
Late completion không đổi terminal state.

**Rationale**: Celery khuyến nghị idempotent task khi dùng late acknowledgement; time limit
là guard cuối, không thay timeout của I/O. DB attempt budget ngăn broker redelivery loop.
Spec cho phép crash kết thúc failed/timed_out nên không cần lease/resume engine.

**Alternatives considered**:

- Retry vô hạn/default: khó demo, có thể loop.
- Mark success theo broker ack: success giả.
- Tự reset `RUNNING` ngay startup: có thể cạnh tranh worker cũ; deadline an toàn hơn.

**Primary sources**:

- [Celery task guide](https://docs.celeryq.dev/en/stable/userguide/tasks.html)
- [Celery configuration](https://docs.celeryq.dev/en/stable/userguide/configuration.html)

## R10 — Migration concurrency và compatibility

**Decision**: Custom version table `public.alembic_version_foundation` tách migration
namespace. Baseline `f000_0001` tạo schema `platform_core`, `smoke_runs`, `audit_events`.
Runner dùng PostgreSQL session advisory lock
riêng cho operational DB, poll tối đa 10 giây, unlock trong `finally`; total upgrade 60 giây.
Readiness so sánh exact current heads với build-supported heads. Không tự reset/stamp/drop.

**Rationale**: Session advisory lock sống qua transaction commit của nhiều revision và được
DB giải phóng khi session chết. Exact head check phát hiện old volume hoặc incompatible build.

**Alternatives considered**:

- Chạy concurrent Alembic không lock: race version/schema.
- Transaction-scoped lock: có thể hết hiệu lực giữa các transaction revision.
- Auto-drop/reset khi mismatch: mất dữ liệu và che lỗi.

**Primary source**: [PostgreSQL advisory locks](https://www.postgresql.org/docs/17/explicit-locking.html#ADVISORY-LOCKS)

## R11 — Contract version và error mapping

**Decision**: OpenAPI 3.1 cho HTTP, JSON Schema 2020-12 cho queue; exact
`schema_version=1.0`, `additionalProperties: false` ở message và body. Generated FastAPI
schema được semantic compare với reviewed contract. Validation được map về common error.
HTTP: 200 health/reused/result, 202 accepted, 400 malformed/version, 401 token,
403 context, 404 inaccessible run, 409 idempotency conflict, 422 semantic validation,
503 dependency/publish/readiness.

**Rationale**: Machine-readable contract và producer/consumer test giữ docs/runtime đồng bộ.
404 cho run ngoài context không tiết lộ tồn tại. Exact 1.0 là compatibility policy nhỏ nhất.

**Alternatives considered**:

- Chấp nhận unknown fields/version: consumer có thể xử lý sai.
- Trả raw framework validation/error: envelope không nhất quán.
- Tạo catalog error taxonomy Layer 1: ngoài F000.

## R12 — Quality gate và CI

**Decision**: `scripts/dev.py quality` chạy cùng command local/GitHub Actions: frozen lock,
Ruff format/check, mypy strict, unit/contract/security/architecture + coverage line/branch
≥85%, Compose config và detect-secrets. `verify` chạy isolated Compose integration. CI pin
action theo commit SHA và lưu coverage/test evidence. Architecture check dùng stdlib `ast`.

**Rationale**: Một command tránh local/CI drift. 85% đủ mạnh cho core nhỏ, nhưng test bắt buộc
theo risk/AC ngăn coverage bị “game”. AST checker đáp ứng rule cụ thể với ít dependency.

**Alternatives considered**:

- Hai script local/CI: dễ bỏ gate.
- Coverage 100%: khuyến khích test implementation trivia.
- Chỉ lint/test unit: không chứng minh DB/broker/migration/worker.

## R13 — Test/CI isolation

**Decision**: Mỗi integration run sinh UUID, Compose project name, environment ID, DB names,
volume/network và secret directory riêng. CI/test không đọc `.env.local`. Config guard từ
chối suffix/name development trước mutation. Cleanup nhận exact project ID từ run manifest.

**Rationale**: Compose project names namespace resource; explicit identity guard bảo vệ ngay
cả khi operator truyền nhầm file. Exact cleanup tránh xóa state run khác.

**Alternatives considered**:

- Static test resource: parallel runs race.
- Cleanup theo wildcard/label scan: có thể chạm development hoặc run khác.
- Mock toàn bộ integration: không chứng minh core dependency.

## R14 — Budgets và retention

**Decision**:

| Hoạt động | Budget |
| --- | --- |
| Cached core bootstrap readiness | 120 giây |
| Health dependency / overall | 2 giây mỗi check / 5 giây |
| Migration lock / toàn upgrade | 10 giây / 60 giây |
| API publish operation | 5 giây, tối đa 3 try, delay 1/2 giây |
| Worker soft / hard limit | 5 / 10 giây |
| Redis visibility timeout | 30 giây |
| Logical smoke deadline | 60 giây từ DB UTC submit time |
| Graceful shutdown | 30 giây |
| Idempotency/result availability | tối thiểu 24 giờ |

Budget thiếu, không dương hoặc không hữu hạn làm startup validation lỗi. I/O phải có timeout
riêng; Celery hard limit chỉ là guard. Download cold-start không thuộc cached readiness và
được ghi riêng trong walkthrough.

**Rationale**: Các con số đủ rộng cho probe tổng hợp trên profile PoC, nhưng đủ ngắn để fault
test hữu hạn. Visibility lớn hơn hard limit + retry countdown, còn deadline bao trùm luồng.

**Alternatives considered**:

- Default vô hạn: vi phạm NFR-006.
- Production latency/throughput SLO: không có workload hoặc user scale tương ứng.

## Resolution Summary

Tất cả unknown trong Technical Context đã được giải quyết. Các digest image và commit SHA
của GitHub Action không phải lựa chọn mở: implementation bắt buộc resolve, ghi vào
`docs/version-matrix.md` và bị quality gate từ chối nếu chỉ có mutable tag/ref. Không có
quyết định nào cần người dùng trả lời trước bước `$speckit-tasks`.
