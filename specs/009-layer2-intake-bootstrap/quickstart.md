# Quickstart Validation — F008 Layer 2 Intake Bootstrap

Guide này là acceptance/run validation sau implementation. Không thay
[spec](./spec.md), [data model](./data-model.md) hoặc
[contracts](./contracts/README.md). Không phải runbook production.

Feature ID: **F008**. Thư mục: `specs/009-layer2-intake-bootstrap`.

## 1. Prerequisites

- F000–F007 quality gates pass (gold SQL F007 Fixture A: plan `READY`,
  `layer1.asset.published` có thể phát qua outbox).
- `docs/version-matrix.md` pin Layer 2 intake policy, task `1.0`, HTTP run status `1.0`.
- `uv sync --frozen --all-groups` (không runtime library mới).
- API + worker + PostgreSQL + Redis hiện có.
- Migration namespace: Foundation `f000_0001`, Layer 1 `f007_0007`, Layer 2 `f008_0001`.
- 0 OpenMetadata live; 0 CRM query từ F008.

## 2. Automated Acceptance Path

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py f008-fixtures verify --set p1
uv run --frozen python scripts/dev.py f008-demo --fixture valid-sql-ready
uv run --frozen python scripts/dev.py f007-demo --fixture A
uv run --frozen python scripts/dev.py f008-demo --flow e2e-from-f007
```

Expected:

- F007 producer schemas và F008 consumer schemas cùng validate `layer1.asset.published`.
- Event fixture không có `plan_fingerprint`.
- `/api/v1` sources và `/api/v7` regression unchanged.
- `GET /api/v1/layer2/runs/{run_id}` OpenAPI validates.
- Intake demo: đúng một run `QUEUED`, một snapshot, cùng `correlation_id`, 0 source adapter.
- E2E: F007 publication outbox → Celery `layer2.intake.v1` → F008 QUEUED; architecture
  gate 0 internal cross-layer import.
- Redelivery fixtures: 0 duplicate run/snapshot/outbox command.
- Secret canary bị chặn; không xuất hiện log/DB/API.

## 3. Gold Fixtures

Đặt dưới `infra/fixtures/intake/` (kỳ vọng `gold-expectations.json`). Schema event = F007.

| ID | Story / AC |
| --- | --- |
| valid-sql-ready | US1 / AC-001 |
| duplicate-redelivery | AC-002 |
| concurrent-redelivery | AC-003 |
| different-event-same-plan | AC-004 |
| same-event-different-payload | AC-005 |
| unsupported-event-version | AC-006 |
| unsupported-plan-version | AC-006 |
| tenant-mismatch | AC-007 |
| asset-id-mismatch | AC-007 |
| asset-version-mismatch | AC-007 |
| plan-version-mismatch | AC-007 |
| catalog-reference-mismatch | AC-007 |
| plan-blocked, plan-stale, plan-superseded | AC-008 |
| trust-provisional | AC-009 |
| unsupported-processor | AC-010 |
| plan-read-transient | AC-011 |
| plan-not-found | AC-012 |
| secret-canary | AC-014 |
| cross-tenant-status | AC-013 |
| crash-after-commit-before-ack | AC-016 |

```bash
uv run --frozen python scripts/dev.py f008-fixtures verify --set p1
```

## 4. Status check (after intake)

```bash
curl -sS "http://127.0.0.1:8000/api/v1/layer2/runs/${RUN_ID}" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "X-Actor-ID: engineer-hr"
```

Expect `200`, `status=QUEUED` (happy path), `schema_version=1.0`, no secret fields.
Wrong tenant → `404`.

## 5. Explicit non-goals during validation

- Không kết nối PostgreSQL CRM.
- Không chạy SQL extractor.
- Không gọi `POST /api/v1/layer2/runs` như production path.
- Không tuyên bố Layer 2 extraction hoàn tất khi run `QUEUED`.
