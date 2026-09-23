# Implementation Plan: F007 — Publish Metadata Catalog & Handoff

**Branch**: `008-publish-catalog-handoff` | **Date**: 2026-09-23 | **Spec**:
[spec.md](./spec.md)

**Input**: Feature specification from `specs/008-publish-catalog-handoff/spec.md`

## Summary

F007 triển khai L1-M09: nhận metadata VERIFIED từ F006, enqueue publication cho đúng
`asset_version`, chiếu SQL TABLE/VIEW sang catalog (fake P1), upsert idempotent, lưu
ETag/reference, tạo `ProcessingPlan v1` READY chỉ sau catalog xác nhận, và phát
`layer1.asset.published` qua transactional outbox — không thực thi Layer 2.

Giải pháp: `/api/v7` schema `7.0`; HTTP enqueue `202`; worker `catalog_publish` riêng
(không OperationType mới); port `ExternalCatalog` + `catalog.fake.v1`; mapping/policy
file; 0 runtime library mới. Reconciliation đầy đủ, OM live, PDF/REST/MCP là P2/P3.

## Technical Context

**Language/Version**: CPython `3.12.11`.

**Primary Dependencies**: Giữ FastAPI `0.141.1`, Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
psycopg `[binary]` `3.3.5`, Alembic `1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`,
HTTPX `0.28.1`, jsonschema `4.25.1`, RFC 8785 canonical JSON `0.1.4`. **Không** thêm
OpenMetadata SDK, Kafka, IAM library, hay catalog UI.

**Storage**: Operational PostgreSQL `layer1_catalog` giữ Publication, attempts,
projections, catalog references, ProcessingPlan, publication outbox, conflict reports.
F006/F005 tables read-only. Redis chỉ broker worker, không phải source of truth.

**Testing**: pytest `9.1.1`, pytest-cov `7.1.0`, jsonschema, Ruff, mypy, detect-secrets;
gold A/B/F/G; contract v1–v6 + task v1/v2/v3 regression và v7/plan/events/task;
unit eligibility/state/idempotency/plan validation/secret exclusion; fake catalog 503
and ETag; tenant concealment.

**Target Platform**: Linux container; local Linux hoặc Windows qua WSL2 + Docker Desktop;
modular monolith (API + existing worker process thêm task `catalog_publish`).

**Project Type**: Python web service với operational catalog.

**Performance Goals**: Không production SLO. Walkthrough Fixture A dưới 10 phút. p95
enqueue 500 ms không phải gate P1.

**Constraints**: F007 không classify, không HITL decide, không LLM, không invoke MCP/REST
nguồn, không thực thi ProcessingPlan, không hard-delete catalog, không silent overwrite
ETag. v1–v6 HTTP và task v1–v3 unchanged. Shared timeout only. Fake catalog default.

**Scale/Scope**: Bốn gold P1 (A, B, F, G); một tenant demo; SQL TABLE/VIEW only. Không HA,
không OM compose, không full reconciliation engine.

## Constitution Check

*GATE: đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Principle | Gate F007 | Result |
| --- | --- | --- |
| I. Modular Monolith | Publication trong repo/image hiện có; không service mới | PASS |
| II. Boundary | FastAPI/SQLAlchemy/HTTPX/Celery ở api/infrastructure; eligibility/state ở domain | PASS |
| III. Cross-layer | Toàn bộ F007 thuộc Layer 1; Layer 2 chỉ public contract | PASS |
| IV. Data ownership | M09 tables trong `layer1_catalog`; không ghi schema layer khác | PASS |
| V. Contract first | `/api/v7`, plan v1, events, publication task trước code | PASS |
| VI. Handoff | `ProcessingPlan` + `layer1.asset.published`; không execute Layer 2 | PASS |
| VII. Provenance | Versioned projection/plan; fingerprints; no silent overwrite | PASS |
| VIII. Human-governed AI | Chỉ VERIFIED F006 publish như trusted; F007 không tự verify | PASS |
| IX. Agent side effects | Worker chỉ catalog upsert + outbox; 0 MCP/REST invoke | PASS |
| X. Security/isolation | Tenant FQN + no-secret + publish scope; harden IAM/OM creds defer | PASS |
| XI. Recoverability | Catalog write async; idempotency; outbox; retryable vs permanent | PASS |
| XII. Testable | Gold A/B/F/G, contract consumer Layer 2, secret scan | PASS |
| XIII. Observable | Shared correlation/audit; no secret in logs; metrics program defer | PASS |
| XIV. Spec-first/vertical | Specify → plan; demo publish `tbl_24` | PASS |
| XV. Smallest slice | 0 runtime library mới; fake catalog; v7 only where v6 is closed | PASS |

Không có Constitution violation. Fake catalog là adapter tạm (XV): demo/CI không tuyên bố
OpenMetadata production. Timeout/security/observability programs là P2 có chủ đích.

### Kiểm tra lại sau thiết kế Phase 1

| Evidence | Result |
| --- | --- |
| [research.md](./research.md) khóa v7, worker riêng, fake catalog, outbox | PASS |
| [data-model.md](./data-model.md) M09 aggregates; không asset/review engine mới | PASS |
| [OpenAPI v7](./contracts/openapi.yaml), [task](./contracts/catalog-publication-task.schema.json), [plan](./contracts/processing-plan.schema.json), [events](./contracts/publication-events.schema.json) | PASS |
| [quickstart.md](./quickstart.md) Fixture A/F/G; cấm Layer 2 execute | PASS |
| v1–v6 và task v1–v3 khóa regression | PASS |
| Safety nghiệp vụ P1; timeout/security/OM-live programs defer | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/008-publish-catalog-handoff/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml
│   ├── catalog-publication-task.schema.json
│   ├── processing-plan.schema.json
│   └── publication-events.schema.json
├── checklists/requirements.md
└── tasks.md                       # do $speckit-tasks tạo; không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── docs/version-matrix.md         # + F007 profiles (v7, mapping, fake catalog)
├── infra/fixtures/publication/
│   ├── publication-policy-f007-v1.json
│   ├── catalog-mapping-f007-v1.json
│   ├── publishers-f007-v1.json
│   └── gold-expectations.json     # A, B, F, G
├── migrations/layer1/versions/
│   └── f007_0007_catalog_publication.py
├── scripts/
│   ├── dev.py                     # f007-fixtures / f007-demo
│   └── verify_contracts.py        # + v7 / plan / events / task; v1–v6 regression
├── src/data_platform/
│   ├── bootstrap.py               # catalog port + v7 routes + worker handler
│   └── layer1/
│       ├── domain/
│       │   ├── publication.py
│       │   ├── publication_eligibility.py
│       │   ├── publication_states.py
│       │   ├── catalog_projection.py
│       │   └── processing_plan.py
│       ├── application/
│       │   ├── ports/
│       │   │   ├── external_catalog.py
│       │   │   ├── publication_store.py
│       │   │   └── publication_outbox.py
│       │   └── use_cases/
│       │       ├── enqueue_publication.py
│       │       ├── execute_publication.py
│       │       ├── get_publication.py
│       │       ├── retry_publication.py
│       │       └── get_processing_plan.py
│       ├── contracts/v7/{common.py,publication.py,processing_plan.py}
│       ├── infrastructure/
│       │   ├── catalog/{fake.py,openmetadata_rest.py}
│       │   └── db/{models.py,repository.py}
│       ├── api/v7/{router.py,publication.py}
│       └── workers/catalog_publish_task.py
└── tests/
    ├── contract/                  # v7 + plan + events + task; v1–v6 regression
    ├── integration/layer1/
    ├── unit/layer1/               # eligibility, states, idempotency, secrets
    ├── security/                  # secret scan on plan/event/projection
    └── e2e/                       # gold A/B; F conflict; G outage
```

**Structure Decision**: Không tạo layer/service mới. F007 thêm module M09 trong Layer 1.
Domain không import FastAPI/SQLAlchemy/HTTPX/Celery. `bootstrap.py` lắp fake catalog
mặc định. Worker mới song song `classify_asset` / `index_document`, không sửa schema
task v1–v3.

## Complexity Tracking

Không có Constitution violation. `/api/v7` bắt buộc vì v6 đóng. Fake catalog bắt buộc vì
OM compose deferred; REST adapter optional cùng port. Bảng outbox mới bắt buộc vì review
outbox gắn review_task.

## Design Decisions

### Enqueue HTTP, write catalog trên worker

`enqueue_publication`: auth scope → re-check eligibility → build projection → insert
PENDING + dispatch task. Không gọi ExternalCatalog trong request.

`execute_publication`: re-check eligibility → PUBLISHING → upsert by FQN/ETag → on
success persist reference, READY plan, outbox succeeded + published. Transient →
RETRYING. ETag mismatch → CONFLICT + report.

### Atomic unit of work (success path)

Catalog confirm (adapter) **then** one DB transaction: publication SUCCEEDED, catalog
reference, plan READY, outbox rows, audit. Nếu plan invalid: không published event;
publication không giả SUCCEEDED hands-off.

### Fake catalog semantics

In-process store keyed by `catalog_fqn`: create/update, etag increment, inject 503,
inject stale etag. Tests MUST NOT require network.

### Verification emphasis

Ưu tiên Fixture A (SQL mapping + plan + event), B (PII/quality no sample), F (ETag),
G (outage). C–E P3.
