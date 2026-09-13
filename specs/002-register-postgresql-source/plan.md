# Implementation Plan: F001 — Register and Discover PostgreSQL CRM Source

**Branch**: `main` (Spec Kit context: `002-register-postgresql-source`) | **Date**: 2026-09-13 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/002-register-postgresql-source/spec.md`

## Summary

F001 bổ sung vertical slice Layer 1 cho PostgreSQL CRM: đăng ký source bằng credential
reference, connection-test gate, scope allow/deny, discovery bất đồng bộ, thu metadata qua
`pg_catalog`, chuẩn hóa thành DataAsset/MetadataVersion, đọc kết quả, rerun không duplicate
và phát hiện schema drift.

Giải pháp dùng direct psycopg adapter và stack F000 hiện có, không thêm dependency. Layer 1
sở hữu domain, schema `layer1_catalog`, migration namespace và queue task riêng. Collection
chạy read-only trong một source transaction; canonical publication chạy trong một operational
transaction để partial result không bao giờ thành current result. Metadata version dùng closed
JSONB document để giảm số table và thời gian triển khai.

## Technical Context

**Language/Version**: CPython `3.12.11`.

**Primary Dependencies**: FastAPI `0.141.1`, Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
psycopg `[binary]` `3.3.5`, Alembic `1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`;
không thêm runtime dependency.

**Storage**: Operational PostgreSQL `17.11` giữ Layer 1 state trong schema
`layer1_catalog`; CRM PostgreSQL `17.11` là external read-only metadata source; Redis chỉ là
broker, không là nguồn truth/result backend.

**Testing**: pytest `9.1.1`, pytest-cov `7.1.0`, HTTPX `0.28.1`, jsonschema `4.25.1`,
Ruff `0.16.6`, mypy `2.3.1`, detect-secrets `1.5.0`; unit, contract, architecture,
integration, security và E2E theo AC/FR.

**Target Platform**: Linux containers; local Linux hoặc Windows qua WSL2 + Docker Desktop;
một API process và một Celery worker process trong modular monolith.

**Project Type**: Python web service với background worker và hai PostgreSQL database tách
biệt (operational/source).

**Performance Goals**: Không có production throughput SLO. Với fixture mục tiêu ≤100
relations và ≤2,000 columns, API submit chỉ tạo durable run rồi trả; connection test hoàn tất
trong deadline 30 giây và discovery trong 120 giây trên môi trường demo.

**Constraints**: Metadata-only; không query source records; source transaction
`REPEATABLE READ, READ ONLY`; một active run/source/operation; exact contract v1.0;
credential resolve chỉ trong worker; canonical publish atomic; timeout/retry hữu hạn; không
Airbyte, UI, scheduler, Vault/Keycloak hay OpenTelemetry backend.

**Scale/Scope**: Một PostgreSQL source type, một demo CRM, một local tenant context mỗi
runtime profile; persistent/query invariants vẫn hỗ trợ nhiều tenant. Khoảng 5–10 demo assets,
<100 fields trong gold fixture; không HA, autoscaling, recurring discovery hoặc load test.

## Constitution Check

*GATE: đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Principle | Gate F001 | Result |
| --- | --- | --- |
| I. Modular Monolith | Một repo/image, API/worker là process; không tạo service mới | PASS |
| II. Boundary | `layer1.api/workers/infrastructure → application → domain`; wiring ở bootstrap | PASS |
| III. Cross-layer imports | Layer 1 dùng shared/public contracts hoặc injected ports, không import Foundation internals | PASS |
| IV. Data ownership | Layer 1 sở hữu schema và Alembic version table riêng; CRM không nhận migration | PASS |
| V. Contract first | OpenAPI + queue JSON Schema v1.0 trước code; reference-only message | PASS |
| VI. Handoff | F001 công bố DataAsset/MetadataVersion + discovery Evidence trong Layer 1; chưa kích hoạt Layer 2/ProcessingPlan handoff và không tuyên bố Layer 1 hoàn chỉnh | PASS (chưa áp dụng handoff) |
| VII. Provenance/version | Stable asset ID, fingerprint, immutable version và source/run provenance | PASS |
| VIII–IX. AI/agent | Không có LLM/agent trong F001; Celery task không được gọi là agent | PASS (không áp dụng AI) |
| X. Security/isolation | Credential reference-only, worker resolve, read-only, tenant-scoped query/FK | PASS |
| XI. Recoverability | Durable run, finite deadline/retry, idempotency, CAS, atomic publish | PASS |
| XII. Testable | Domain fake + contract + real PostgreSQL integration + vertical E2E | PASS |
| XIII. Observable | Reuse correlation/log/redaction/audit; không thêm dashboard/backend | PASS |
| XIV. Spec-first/vertical | Specify → plan → tasks; one demonstrable register-to-drift flow | PASS |
| XV. Smallest slice | Direct adapter, seven tables, JSON canonical document, no extra platform | PASS |

Không có ngoại lệ Constitution hoặc ADR bắt buộc trước implementation.

### Kiểm tra lại sau thiết kế Phase 1

| Evidence | Result |
| --- | --- |
| [research.md](./research.md) chốt adapter/catalog/scope/identity/persistence/workflow; không còn unknown | PASS |
| [data-model.md](./data-model.md) có owner, seven-table model, state/tenant/atomic invariants | PASS |
| [OpenAPI](./contracts/openapi.yaml) và [queue schema](./contracts/operation-task.schema.json) là contract v1.0, không mang secret/config payload | PASS |
| [quickstart.md](./quickstart.md) chứng minh register → test → discover → view → unchanged → drift | PASS |
| ProcessingPlan/Layer 2 không có consumer trong F001 và được ghi rõ deferred, không bị tuyên bố hoàn thành | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/002-register-postgresql-source/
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
└── tasks.md                       # do $speckit-tasks tạo, không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── alembic-layer1.ini
├── infra/
│   └── fixtures/crm/
│       ├── v1-schema.sql
│       ├── v2-add-loyalty-tier.sql
│       └── gold-metadata-v1.json
├── migrations/
│   └── layer1/
│       ├── env.py
│       ├── script.py.mako
│       └── versions/f001_0001_source_catalog.py
├── scripts/
│   ├── dev.py                     # thêm command fixture/demo/verify scenario nhỏ
│   └── verify_contracts.py        # validate thêm F001 contracts, không phá F000
├── src/data_platform/
│   ├── bootstrap.py               # composition root duy nhất
│   ├── shared/
│   │   └── contracts/access.py    # neutral access context cho Foundation + Layer 1
│   └── layer1/
│       ├── domain/
│       │   ├── source.py
│       │   ├── scope.py
│       │   ├── operation.py
│       │   └── metadata.py
│       ├── application/
│       │   ├── ports/
│       │   │   ├── catalog.py
│       │   │   ├── connector.py
│       │   │   ├── credentials.py
│       │   │   ├── operation_publisher.py
│       │   │   └── audit.py
│       │   └── use_cases/
│       │       ├── register_source.py
│       │       ├── update_source.py
│       │       ├── start_operation.py
│       │       ├── execute_operation.py
│       │       └── queries.py
│       ├── contracts/
│       │   ├── sources.py
│       │   ├── operations.py
│       │   └── assets.py
│       ├── infrastructure/
│       │   ├── db/{base.py,models.py,repository.py,migrations.py}
│       │   ├── postgres/{connector.py,credentials.py}
│       │   └── queue/publisher.py
│       ├── api/router.py
│       └── workers/operation_task.py
└── tests/
    ├── architecture/              # mở rộng rule cho layer1 + fixtures
    ├── contract/                  # OpenAPI và operation message
    ├── integration/layer1/        # migration/repository/catalog/worker/E2E
    ├── security/                  # secret canary, tenant, read-only
    └── unit/layer1/{domain,application}/
```

**Structure Decision**: Layer 1 giữ business rule và public contract của F001. Direct
PostgreSQL connector, SQL persistence và Celery publisher là adapters. Bootstrap đưa existing
Engine/session factory, Celery app, local access dependency và audit bridge vào Layer 1;
không có import `layer1 → foundation`. `shared.contracts.access` được biện minh vì Foundation
smoke và Layer 1 đều dùng cùng neutral context.

## Complexity Tracking

Không có Constitution violation. Schema/migration Layer 1 thứ hai là ownership bắt buộc,
không phải service mới. Seven-table model là mức nhỏ nhất vẫn giữ config/scope history,
idempotency alias, atomic run state, stable asset và metadata version.

## Design Decisions

### Source registry và version gate

Registration transaction tạo source + config v1 + scope v1. Source name và endpoint
fingerprint unique theo tenant. Config body chỉ nhận host, port, exact database,
`credential_ref`, `ssl_mode`; arbitrary options và mọi password/token key bị từ chối.

Config version mới đưa source về `DRAFT/UNKNOWN`; name/description không tạo config version.
Scope-only version không vô hiệu connection test. Discovery eligibility dùng latest completed
test của current config và yêu cầu health `HEALTHY`; completion của stale config chỉ cập nhật
run history, không cập nhật source.

### Scope, source identity và canonical identity

Scope grammar là case-sensitive glob `*`/`?` với backslash escape trên schema/object name,
có object types `TABLE|VIEW`; deny thắng allow. Catalog raw name không lowercase.

External identity là structured database/schema/object. Stable asset UUIDv5 dùng canonical
tenant/source/external tuple và không chứa asset type; table↔view tạo metadata version thay vì
asset mới. Logical endpoint hash canonical lowercase host + explicit port + exact database.

### Connection test và catalog discovery

Connection test resolve credential runtime, kết nối configured database, xác nhận current DB,
catalog access và basic scope privilege; không thu full metadata. Discovery recheck privilege
vì scope có thể đổi sau test.

Discovery mở một psycopg transaction `REPEATABLE READ, READ ONLY` và chạy ba bounded
catalog query: relations, fields/types, PK/FK. Candidate object được scope trước detailed
queries. Composite constraints dùng ordinality; OID chỉ join trong run. FK target ngoài scope
được giữ structured identity/columns với `EXTERNAL`, không tạo target asset.

### Normalize, fingerprint và diff

Normalizer tạo closed canonical document và family datatype quy định trong research. Hash
chỉ core schema semantics, không gồm OID, raw order, comment/default/timestamp hay constraint
name. Asset mới tạo version 1; current fingerprint bằng thì chỉ cập nhật last observation;
khác thì insert immutable next version cùng structured diff. A→B→A tạo version 3.

### Operation workflow và atomic publish

API transaction lock source, xử lý OperationRequest idempotency, active-run guard, tạo durable
run rồi publish reference-only message. Worker validate v1 message, tenant-preserving load,
claim CAS và gọi connection/discovery handler. Một active run/source/operation; duplicate
delivery no-op sau terminal.

Canonical candidates chỉ publish trong một operational transaction lock source/run. Version,
asset status/source pointer và run success commit cùng nhau. Lỗi rollback rồi mark run failure
riêng; current result cũ giữ nguyên. Missing object chỉ thành `NOT_OBSERVED` nếu external
identity vẫn match pinned scope của complete run.

### Minimal security, timeout và observability

Local resolver map allowlisted `local://crm-demo` tới CRM secret file; worker là process duy
nhất mount file đó. Fixture tạo role đọc metadata/SELECT, không dùng owner/superuser. Queue,
DB business state, API và log không mang secret/DSN. Reuse F000 bearer/environment/tenant,
correlation/error/redaction/audit qua injected contract.

Connection-test deadline 30 giây, discovery 120 giây, tối đa hai execution attempts cho lỗi
connectivity transient; auth/config/permission không retry. Đây là bounded safety, không mở
rộng thành SLA/dashboard/runbook.

## Contract and Compatibility Strategy

- [OpenAPI 3.1](./contracts/openapi.yaml) bổ sung paths F001 mà không đổi F000 path semantics.
- [Operation message](./contracts/operation-task.schema.json) dùng JSON Schema 2020-12,
  `additionalProperties: false`, exact v1.0, producer API → Layer 1 worker.
- Queue chỉ chứa reference/context/version/checksum/time; worker reload source config/scope và
  resolve secret. Không có metadata payload hoặc connection detail.
- HTTP body và message reject unknown field/version. Cross-tenant resource lookup là 404.
- Additive compatible changes cập nhật reviewed/runtime contract và producer-consumer tests;
  breaking change tạo major contract version mới.
- `scripts/verify_contracts.py` tiếp tục xác nhận F000; F001 check so generated assembled-app
  schema với reviewed F001 subset và validate positive/negative message fixtures.

## Verification Strategy and Traceability

| Evidence | Scope | AC / FR |
| --- | --- | --- |
| Source/config domain + application unit | validation, duplicate, version gate, stale completion | AC-001–007,012; FR-001–008,011 |
| Scope unit | exact/glob, quoted names, deny, empty scope, version pin | AC-008–010,016; FR-009–010,013 |
| Run/idempotency unit + DB race | state, same/different key, active alias, duplicate claim | AC-011–014,017; FR-012–016 |
| Normalization unit/gold | datatype, order, PK/FK, external target, fingerprint/diff | AC-015–016,020–022; FR-017–026 |
| OpenAPI/queue contract | closed v1 schema, status/error/context, reference-only message | FR-004–006,012–013,020,025,027–030 |
| PostgreSQL adapter integration | auth/permission, read-only, catalog accuracy | AC-005–007,015–016 |
| Persistence integration | migration, uniqueness, tenant FK, A→B→A, atomic rollback | AC-003,017,020–022 |
| Security | nested secret canary, worker-only secret, cross-tenant concealment | AC-002,004,019; SC-012–013 |
| E2E | register → test → discover → view → unchanged → drift → missing object | AC-001–022; SC-001–011 |

Coverage gate hiện có ≥85%, Ruff/mypy/architecture/contract/security gates tiếp tục áp dụng.
Không cần benchmark production hoặc manual operations suite riêng cho F001.

## Delivery Order for `$speckit-tasks`

1. Layer 1 skeleton, neutral access contract, domain values/state/scope/metadata rules.
2. Reviewed HTTP/queue contracts và contract tests.
3. Layer 1 migration + SQL repository cho source/config/scope/run/assets/versions.
4. Registration/query/config/scope use cases và API routes.
5. Credential resolver + direct PostgreSQL connection test/catalog adapter.
6. Operation publisher/worker, claim/idempotency và atomic canonical publication.
7. Versioned CRM fixture/gold expectation; integration/security/E2E rerun và drift.
8. Bootstrap wiring, migration compatibility, verifier/architecture gate updates, final quickstart.

Mỗi task phải liên kết FR/AC và giữ implementation theo story slice khi có thể. Không thêm UI,
Airbyte, scheduler, ProcessingPlan, production IAM/secret manager hoặc Layer 2 logic.
