# Quickstart Validation — F009 Structured Processing

Guide này là acceptance/run validation sau implementation. Không thay
[spec](./spec.md), [data model](./data-model.md) hoặc
[contracts](./contracts/README.md). Không phải runbook production.

Feature ID: **F009**. Thư mục: `specs/010-postgresql-extraction-quality`.

## 1. Prerequisites

- F000–F008 quality gates pass. F008 gold SQL/customer path tạo `ProcessingRun`
  `QUEUED` + pending `enqueue_structured_extraction`.
- Layer 2 head sau migrate: `f009_0002`. Foundation `f000_0001`, Layer 1 `f007_0007`.
- `uv sync --frozen --all-groups` (**không** Polars/Pandera).
- API + worker (queues `layer2.intake.v1` **và** `layer2.structured.v1`) + operational
  PostgreSQL + CRM PostgreSQL + Redis + MinIO profile `pdf` (hoặc staging tương đương).
- Binding Layer 2 + role `layer2_customer_reader` đã GRANT SELECT `public.customer`.
- 0 Kafka; 0 OpenMetadata live bắt buộc; 0 LLM.

## 2. Automated Acceptance Path

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py f009-fixtures verify --set p1
uv run --frozen python scripts/dev.py f009-demo --fixture valid-customer-batches
uv run --frozen python scripts/dev.py f007-demo --fixture A
uv run --frozen python scripts/dev.py f008-demo --flow e2e-from-f007
uv run --frozen python scripts/dev.py f009-demo --flow e2e-from-f007
```

Expected:

- Contracts: task v1.0 reference-only; completed event không chứa records; OpenAPI v1
  additive.
- Gold 10 rows → 4 batches, batch_size 3; 9 accepted/warning path; 1 quarantine name;
  dataset `PASS_WITH_WARNINGS`; run `READY_FOR_ENTITY_RESOLUTION`; step
  `SUCCEEDED_WITH_WARNINGS` (hoặc `SUCCEEDED` nếu policy không đếm warning là with-warnings
  — gold kỳ vọng `SUCCEEDED_WITH_WARNINGS`).
- 0 `SELECT *`; 0 mutation CRM; 0 đọc `audit_log`.
- Crash/redelivery fixtures: 0 duplicate normalized record.
- `quality-threshold-fail`: `FAIL`, không completed event, không
  `READY_FOR_ENTITY_RESOLUTION`.
- Secret canary không rò; cross-tenant GET 404.
- `layer2_processing` không chứa full row payloads.
- Architecture: 0 import nội bộ xuyên layer.
- F008 e2e vẫn `QUEUED` trước F009; F009 e2e **một** run xuyên F007→F009.

## 3. Gold Fixtures

Đặt dưới `infra/fixtures/structured/` (kỳ vọng `gold-expectations.json`). Không sửa im
lặng `infra/fixtures/intake/` F008.

| ID | Story / AC |
| --- | --- |
| valid-customer-batches | US2 / AC-006, AC-003 |
| duplicate-structured-task | US1 / AC-002 |
| outbox-crash-after-publish | US1 / AC-002 |
| worker-crash-after-batch-2 | US3 / AC-008 |
| redelivery-after-completion | US3 / AC-009 |
| denied-audit-log | US2 / AC-004 |
| projection-minimization | US2 / AC-007 |
| source-binding-missing | access catalog |
| source-auth-denied | `L2_SOURCE_AUTH_DENIED` |
| source-permission-denied | `L2_SOURCE_PERMISSION_DENIED` |
| source-temporary-unavailable | retry |
| required-column-missing | AC-011 |
| incompatible-column-type | AC-011 |
| optional-column-added | AC-012 |
| stable-cursor-missing | `L2_STABLE_CURSOR_REQUIRED` |
| batch-checksum-mismatch | `L2_BATCH_CHECKSUM_MISMATCH` |
| artifact-write-transient | AC-019 |
| artifact-checksum-mismatch | `L2_ARTIFACT_CHECKSUM_MISMATCH` |
| normalization-unicode-whitespace | AC-013/014 |
| email-null-invalid | AC-015 |
| phone-region-known-unknown | AC-015 |
| invalid-required-name | AC-016 |
| quality-pass-with-warnings | US5 gold |
| quality-threshold-fail | AC-017 |
| cross-tenant-quality-status | AC-021 |
| secret-canary | AC-022 |
| f007-f008-f009-e2e | AC-024 |

```bash
uv run --frozen python scripts/dev.py f009-fixtures verify --set p1
```

## 4. Status and quality (after processing)

```bash
curl -sS "http://127.0.0.1:8000/api/v1/layer2/runs/${RUN_ID}" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "X-Actor-ID: engineer-hr"

curl -sS "http://127.0.0.1:8000/api/v1/layer2/runs/${RUN_ID}/quality-report" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "X-Actor-ID: engineer-hr"
```

Expect `200`, `status=READY_FOR_ENTITY_RESOLUTION`, optional progress/quality fields,
`schema_version=1.0`, no password/DSN/raw rows. Wrong tenant → `404`. Quality GET:
counts/disposition/references only.

## 5. Explicit non-goals during validation

- Không gán run `SUCCEEDED`.
- Không entity resolution / Layer 3.
- Không POST create-run.
- Không Polars/Pandera/LLM.
- Không tuyên bố CDC hoặc hỗ trợ mọi PostgreSQL table.
