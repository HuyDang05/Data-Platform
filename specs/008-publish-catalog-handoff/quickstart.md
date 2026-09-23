# Quickstart Validation — F007 Publish Metadata Catalog & Handoff

Guide này là acceptance/run validation sau implementation. Nó không thay
[spec](./spec.md), [data model](./data-model.md) hoặc
[contracts](./contracts/README.md). Không phải runbook production hay hardening.

Feature ID: **F007**. Thư mục: `specs/008-publish-catalog-handoff`.

## 1. Prerequisites

- F000–F006 quality gates đang pass (Fixture A F006 `tbl_24` VERIFIED + publish-eligible).
- `docs/version-matrix.md` pin API schema `7.0`, `publication-policy-f007-v1`,
  `catalog-mapping-f007-v1`, `catalog.fake.v1`.
- `uv sync --frozen --all-groups` (không thêm runtime library mới).
- API, PostgreSQL, Redis (worker `catalog_publish`) của environment hiện có.
- Catalog **fake** mặc định; không yêu cầu OpenMetadata container.
- Fixture synthetic; không secret/PII thật trong projection/plan/event.

## 2. Automated Acceptance Path

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py f007-fixtures verify
uv run --frozen python scripts/dev.py f007-demo --fixture A
uv run --frozen python scripts/dev.py f007-demo --fixture F
uv run --frozen python scripts/dev.py f007-demo --fixture G
```

Expected:

- `/api/v1`–`/api/v6` và task v1/v2/v3 regression pass unchanged.
- `/api/v7` OpenAPI, publication task, ProcessingPlan v1, publication events validate.
- Migration head is `f007_0007_catalog_publication`.
- Fake catalog has one Table for `tbl_24` FQN; retry same idempotency key does not duplicate.
- ProcessingPlan `status=READY`, `recommended_processors` includes `STRUCTURED_EXTRACTION`.
- `layer1.asset.published` exists once; 0 secrets in plan/event/projection.
- Fixture G: catalog 503 → RETRYING; verified annotations unchanged; no published event yet.
- Fixture F: ETag conflict → CONFLICT; no overwrite.

## 3. Gold Fixtures

Đặt dưới `infra/fixtures/publication/` (kỳ vọng trong `gold-expectations.json`):

| ID | Story | P1 |
| --- | --- | --- |
| A | Payroll `ERP_DB.public.tbl_24` VERIFIED → Table + plan | yes |
| B | CRM customers PII tags + quality gates; no samples | yes |
| F | External ETag changed → CONFLICT + report | yes |
| G | Catalog unavailable → RETRYING, no fake success | yes |
| C | PDF document mapping | P3 |
| D | REST `POST /returns` | P3 |
| E | MCP `create_return` no auto-invoke | P3 |

```bash
uv run --frozen python scripts/dev.py f007-fixtures verify --set p1
```

## 4. Demo happy path (Fixture A)

1. Ensure F006 verified annotation + publish-eligibility for `tbl_24`.
2. Enqueue publish:

```bash
curl -sS -X POST "http://127.0.0.1:8000/api/v7/assets/${ASSET_ID}:publish" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "X-Actor-ID: steward-hr" \
  -H "Idempotency-Key: f007-publish-a-0001" \
  -H "Content-Type: application/json" \
  -d '{"schema_version":"7.0","asset_version":1}'
```

Expect `202` with `status=PENDING` (or `200` on replay).

3. Worker processes `catalog_publish` (or `f007-demo` waits until SUCCEEDED).
4. `GET /api/v7/publications/{publication_id}` — SUCCEEDED, catalog_ref, plan id.
5. `GET /api/v7/processing-plans/{plan_id}` — schema `1.0`, READY, no credential fields.
6. Assert outbox: `catalog.publication_succeeded` then one effective
   `layer1.asset.published`.

Replay cùng idempotency key → cùng `publication_id`.

## 5. Safety checks (must fail closed)

- Publish without `asset_version` → 422.
- BLOCKED/REJECTED asset → `PUBLICATION_NOT_ELIGIBLE`.
- Actor without `catalog:publish` → 403.
- Other tenant GET → 404 concealment.
- Catalog 503 → no `layer1.asset.published`.
- detect-secrets / fixture scan: 0 credential in stored projection, plan, events.

## 6. Out of this guide

OpenMetadata live cluster, timeout SLO, reconciliation job UI, Layer 2 execution,
PDF/REST/MCP mapping, provisional publication.
