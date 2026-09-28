# Implementation Plan: F008 — Layer 2 Intake Bootstrap

**Branch**: `009-layer2-intake-bootstrap` | **Date**: 2026-09-28 | **Spec**:
[spec.md](./spec.md)

**Input**: Feature specification from `specs/009-layer2-intake-bootstrap/spec.md`

## Summary

F008 triển khai L2-M01: nhận public event `layer1.asset.published` schema `1.0`, đọc
`ProcessingPlan` schema `1.0` đúng version qua public DTO, fail closed, deduplicate
hai lớp, định tuyến `STRUCTURED_EXTRACTION` cho SQL TABLE/VIEW PostgreSQL VERIFIED, tạo
`ProcessingRun` `QUEUED` + snapshot bất biến — **không** extraction, **không** đọc nguồn.

Giải pháp: sibling `data_platform.layer2`; schema `layer2_processing`; queue
`layer2.intake.v1`; GET `/api/v1/layer2/runs/{run_id}`; wire F007
`DispatchPublicationOutbox` + Celery sink tại composition root; 0 runtime library mới.

## Technical Context

**Language/Version**: CPython `3.12.11`.

**Primary Dependencies**: FastAPI `0.141.1`, Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
psycopg `[binary]` `3.3.5`, Alembic `1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`,
HTTPX `0.28.1` (không dùng loopback P1), jsonschema `4.25.1`, RFC 8785 canonical JSON
`0.1.4`. **Không** LangGraph, Polars, Pandera, Docling, OCR, RapidFuzz,
sentence-transformers, OpenLineage, Kafka.

**Storage**: Operational PostgreSQL schema `layer2_processing` (inbox, runs, snapshots,
step_runs tùy slice, layer2 outbox). Layer 1 `layer1_catalog` read-only qua use case
Layer 1 ở bootstrap. Redis chỉ broker.

**Testing**: pytest `9.1.1`, pytest-cov, jsonschema, Ruff, mypy, detect-secrets; gold
22 fixtures spec; contract F007 producer ↔ F008 consumer; architecture ARCH005;
integration concurrent unique; E2E F007 publication → Celery → QUEUED run.

**Target Platform**: Linux container; local Linux hoặc Windows + Docker Desktop; cùng
image, process role `api` | `worker` | `migrate` | `migration-status`.

**Project Type**: Modular monolith, Layer 2 intake vertical slice.

**Performance Goals**: Không SLO. Demo F007→F008 từ clean checkout. Latency chỉ đo
baseline, không gate.

**Constraints**: 0 source adapter/extractor; 0 LLM/MCP; 0 import nội bộ xuyên layer;
event v1.0 không thêm field; không HTTP loopback plan P1; không POST create-run P1;
không nối Alembic Layer 2 vào chain Layer 1.

**Scale/Scope**: P1 SQL TABLE/VIEW + POSTGRESQL; một queue intake; demo một tenant.
PDF/REST/MCP route = BLOCKED unsupported.

## Constitution Check

*GATE: đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Principle | Gate F008 | Result |
| --- | --- | --- |
| I. Modular Monolith | `layer2` sibling; không service mới | PASS |
| II. Boundary | FastAPI/SQLAlchemy/Celery ở api/infra/workers; intake rules ở domain | PASS |
| III. Cross-layer | Layer 2 chỉ `layer1.contracts`; bootstrap wiring | PASS |
| IV. Data ownership | `layer2_processing` + Alembic riêng | PASS |
| V. Contract first | OpenAPI layer2, event/plan consumer, intake task trước code | PASS |
| VI. Handoff | Consume plan+event; không execute Layer 2 extraction | PASS |
| VII. Provenance | Snapshot immutable; fingerprint persist; không chọn plan mới hơn | PASS |
| VIII. Human-governed AI | Không LLM; chỉ queue VERIFIED | PASS |
| IX. Agent side effects | Worker chỉ intake; 0 tool | PASS |
| X. Security | Tenant conceal, forbidden-key, no secret_ref usable | PASS |
| XI. Recoverability | Inbox+semantic unique; retry plan read; outbox L1→Celery | PASS |
| XII. Testable | 22 fixtures, E2E boundary, architecture | PASS |
| XIII. Observable | correlation xuyên; metrics intake; redact | PASS |
| XIV. Spec-first | Specify → plan; demo queued run | PASS |
| XV. Smallest slice | 0 lib mới; không package extraction rỗng | PASS |

Không Constitution violation. Additive Layer 1 (get plan by version + wire dispatcher)
là hoàn thiện handoff F007, không tách service.

### Kiểm tra lại sau thiết kế Phase 1

| Evidence | Result |
| --- | --- |
| [research.md](./research.md) khóa DTO reader, Celery bridge, txn sequence | PASS |
| [data-model.md](./data-model.md) inbox/run/snapshot; không extraction tables | PASS |
| [contracts/](./contracts/README.md) OpenAPI + event/plan/task consumer | PASS |
| [quickstart.md](./quickstart.md) F007 gold → F008 QUEUED; 0 extractor | PASS |
| F007 event/plan schema không thêm field | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/009-layer2-intake-bootstrap/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml
│   ├── layer1-asset-published.schema.json
│   ├── processing-plan-view.schema.json
│   └── layer2-intake-task.schema.json
├── checklists/requirements.md
└── tasks.md                       # $speckit-tasks; không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── alembic-layer2.ini
├── docs/version-matrix.md            # + F008 profiles
├── infra/fixtures/intake/
│   ├── intake-policy-f008-v1.json
│   ├── readers-f008-v1.json
│   └── gold-expectations.json
├── migrations/layer2/versions/
│   └── f008_0001_layer2_intake.py
├── scripts/dev.py                    # migrate layer2; f008-fixtures/demo
├── src/data_platform/
│   ├── bootstrap.py                  # plan reader + outbox sink + v1 layer2 + worker
│   └── layer2/
│       ├── domain/                   # run, inbox, route, states, snapshot rules
│       ├── application/ports/
│       ├── application/use_cases/    # ingest_published_asset, get_run
│       ├── contracts/                # errors, v1 run view
│       ├── infrastructure/db/
│       ├── infrastructure/layer1/    # map ProcessingPlanView → L2 document
│       ├── infrastructure/messaging/
│       ├── api/v1/
│       └── workers/intake_task.py
└── tests/
    ├── architecture/                 # layer2 allowed; layer3–5 still absent
    ├── contract/
    ├── integration/layer2/
    ├── unit/layer2/
    ├── security/
    └── e2e/                          # F007 publish → intake QUEUED
```

**Structure Decision**: Tạo Layer 2 lần đầu, chỉ khu vực intake. Domain/application
framework-free. Composition root là nơi duy nhất gọi `GetProcessingPlan` và lắp Celery
sink. Worker Layer 1 `catalog_publish` gọi dispatcher sau success — vẫn không import
`data_platform.layer2`.

## Complexity Tracking

Không có Constitution violation.

| Choice | Why needed | Simpler rejected |
| --- | --- | --- |
| Additive L1 get-by-version | Latest-only phá AC version | Dùng latest (sai spec) |
| Wire F007 dispatcher | E2E public boundary | Chỉ unit-call intake |
| `migration_namespaces` additive | Không phá F000 heads | Thay health heads bằng f008 |

## Design Decisions

### Intake HTTP vs event

Production entry: Celery `layer2.intake` chứa event public. GET status cho Data Engineer.
Không POST runs P1.

### Plan access

Bootstrap: `AccessContext` tenant = event.tenant_id, actor `layer2-intake`. Map View →
Layer 2 owned dataclass. `raw_reference` persist opaque trên snapshot metadata **không**
dereference.

### Layer 1 changes allowed

- Repository get plan by version.
- `CatalogPublishTaskHandler` sau SUCCEEDED gọi `DispatchPublicationOutbox`.
- Không đổi JSON event v1.0, không đổi ProcessingPlanView fields.

### Verification emphasis

`valid-sql-ready` + E2E AC-015; redelivery AC-002/003/004/005/016; fail closed US3;
plan-read-transient; secret-canary; architecture zero internal import.
