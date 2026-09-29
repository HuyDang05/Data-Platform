# Implementation Plan: F009 — PostgreSQL Extraction Normalization and Quality

**Branch**: `010-postgresql-extraction-quality` | **Date**: 2026-09-29 | **Spec**:
[spec.md](./spec.md)

**Input**: Feature specification from `specs/010-postgresql-extraction-quality/spec.md`

## Summary

F009 hoàn thiện L2-M02 trên run F008 `QUEUED`: dispatch outbox
`enqueue_structured_extraction`, đọc PostgreSQL CRM read-only theo profile
`public.customer`, keyset batch + checkpoint, chuẩn hóa xác định, quality/quarantine,
artifact MinIO, run `READY_FOR_ENTITY_RESOLUTION` — **không** `SUCCEEDED` toàn run,
**không** entity resolution/Layer 3, **không** Polars/Pandera/Kafka.

Giải pháp: mở rộng `data_platform.layer2`; migration `f009_0002`; queue
`layer2.structured.v1`; cổng access + staging; GET status additive + quality-report;
0 runtime library mới.

## Technical Context

**Language/Version**: CPython `3.12.11`.

**Primary Dependencies**: FastAPI `0.141.1`, Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
psycopg `[binary]` `3.3.5`, Alembic `1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`,
boto3 `1.43.93`, jsonschema `4.25.1`. **Không** LangGraph, Polars, Pandera, Docling,
OCR, RapidFuzz, sentence-transformers, OpenLineage, Kafka, `phonenumbers`.

**Storage**: Operational schema `layer2_processing` (F008 tables + F009 additive). CRM
DB read-only qua Layer 2 binding. MinIO prefix `layer2/structured/...`. Redis broker
only.

**Testing**: pytest `9.1.1`, pytest-cov, jsonschema, Ruff, mypy, detect-secrets; 27 gold
fixtures; contract task/manifest/event; architecture ARCH005; integration checkpoint/
CRM grants; E2E F007→F008→F009; security canary + tenant conceal.

**Target Platform**: Linux container; local Linux hoặc Windows + Docker Desktop; cùng
image, process role `api` | `worker` | `migrate` | `migration-status`. Worker consume
`layer2.intake.v1` và `layer2.structured.v1`.

**Project Type**: Modular monolith, Layer 2 structured-processing vertical slice.

**Performance Goals**: Không SLO production. Đo baseline rows/s, bytes/s, batch
duration, memory trong demo; không gate.

**Constraints**: 0 import nội bộ xuyên layer; 0 credential Layer 1; 0 `SELECT *` / OFFSET
với cursor; 0 raw rows operational JSONB/Celery; 0 run `SUCCEEDED`; không sửa
`f008_0001`; không nối Alembic Layer 1; không service mới.

**Scale/Scope**: P1 một TABLE `public.customer`, 10 gold rows, batch_size 3. VIEW/object
không profile → `BLOCKED`.

## Constitution Check

*GATE: đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Principle | Gate F009 | Result |
| --- | --- | --- |
| I. Modular Monolith | Cùng image/worker; queue mới không phải service | PASS |
| II. Boundary | Access/staging adapters; rules ở domain | PASS |
| III. Cross-layer | Không internals Layer 1; binding Layer 2 | PASS |
| IV. Data ownership | Additive `layer2_processing` only | PASS |
| V. Contract first | Task/manifest/event/OpenAPI trước code | PASS |
| VI. Handoff | Consume F008; event F012 persist PENDING | PASS |
| VII. Provenance | Field provenance, checksum, snapshot marker | PASS |
| VIII. Human-governed AI | 0 LLM | PASS |
| IX. Agent side effects | 0 arbitrary SQL tool | PASS |
| X. Security | Least-privilege role, conceal, no secret in DB | PASS |
| XI. Recoverable | Outbox claim, checkpoint, retry matrix | PASS |
| XII. Testable | 27 fixtures + E2E | PASS |
| XIII. Observable | Correlation + processing metrics | PASS |
| XIV. Spec-first | Specify → plan | PASS |
| XV. Smallest slice | 0 lib mới; một gold table | PASS |

Không Constitution violation.

### Kiểm tra lại sau thiết kế Phase 1

| Evidence | Result |
| --- | --- |
| [research.md](./research.md) khóa no-Polars, dispatcher, binding, `f009_0002` | PASS |
| [data-model.md](./data-model.md) additive tables; không full rows | PASS |
| [contracts/](./contracts/README.md) task/event/manifest/OpenAPI | PASS |
| [quickstart.md](./quickstart.md) F007→F009; không run `SUCCEEDED` | PASS |
| F007/F008 public schemas không thêm field bắt buộc | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/010-postgresql-extraction-quality/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml
│   ├── layer2-structured-processing-task.schema.json
│   ├── normalized-customer-record.schema.json
│   ├── structured-processing-manifest.schema.json
│   ├── layer2-structured-processing-completed.schema.json
│   └── quality-report.schema.json
├── checklists/requirements.md
└── tasks.md                       # $speckit-tasks; không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── docs/version-matrix.md                 # + F009 profiles
├── infra/fixtures/structured/             # gold F009; không sửa im lặng F008 intake
├── infra/fixtures/crm/                    # additive GRANT layer2_customer_reader
├── migrations/layer2/versions/
│   ├── f008_0001_layer2_intake.py         # immutable
│   └── f009_0002_structured_processing.py
├── scripts/dev.py                         # f009-fixtures/demo
├── src/data_platform/
│   ├── bootstrap.py                       # binding, staging, dispatch, structured worker
│   ├── foundation/infrastructure/queue/celery_app.py  # route structured queue
│   └── layer2/
│       ├── domain/                        # states, normalize, quality, checkpoint rules
│       ├── application/ports/             # access, staging, processing store
│       ├── application/use_cases/         # dispatch, process_structured, get quality
│       ├── contracts/                     # task, run view additive, errors
│       ├── infrastructure/db/
│       ├── infrastructure/postgres/       # ControlledDataAccess adapter
│       ├── infrastructure/staging/        # S3/MinIO + fake
│       ├── api/v1/                        # status + quality-report
│       └── workers/
│           ├── intake_task.py             # after ingest → dispatch (F009)
│           ├── dispatch_outbox_task.py
│           └── structured_processing_task.py
└── tests/
    ├── architecture/
    ├── contract/                          # F009 schemas
    ├── integration/layer2/
    ├── unit/layer2/
    ├── security/
    └── e2e/                               # f007-f008-f009-e2e
```

**Structure Decision**: Mở rộng Layer 2 hiện có; không package rỗng Layer 3. Domain
framework-free. Secret chỉ infrastructure. `IngestPublishedAsset` không gọi CRM;
dispatcher và structured worker là điểm thực thi F009.

## Complexity Tracking

Không có Constitution violation.

| Choice | Why needed | Simpler rejected |
| --- | --- | --- |
| Queue `layer2.structured.v1` | Tách job dài khỏi intake | Cùng queue intake |
| Role CRM riêng | Least privilege vs `crm_metadata_reader` | Tái sử dụng L1 role |
| Drop F008 `no_running` check via new revision | Cho phép `RUNNING` | Sửa `f008_0001` (cấm) |
| File profile + Python validators | 10-row gold | Polars/Pandera |
| Persist completed event PENDING | Contract F012 | Publish Celery ngay |

## Design Decisions

### Dispatch vs intake

Production extract entry: dispatcher → Celery structured task. GET chỉ quan sát.
Không POST runs P1. Intake use case F008 giữ 0 source access.

### Source access

Layer 2 binding file + dedicated DB role + read-only txn. `raw_reference` trên
snapshot chỉ để so profile, không nối SQL.

### Artifact

NDJSON + JSON trên MinIO; DB = manifest/checksum/counts.

### Verification emphasis

`valid-customer-batches` + `f007-f008-f009-e2e`; crash batch 2; quality fail
threshold; denied `audit_log`; secret-canary; architecture; migration head
`f009_0002`.
