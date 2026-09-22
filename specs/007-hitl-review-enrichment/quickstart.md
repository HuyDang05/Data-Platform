# Quickstart Validation — F006 HITL Review & Metadata Enrichment

Guide này là acceptance/run validation sau implementation. Nó không thay
[spec](./spec.md), [data model](./data-model.md) hoặc
[contracts](./contracts/README.md). Không phải runbook production hay hardening.

Feature ID: **F006**. Thư mục: `specs/007-hitl-review-enrichment`.

## 1. Prerequisites

- F000–F005 quality gates đang pass.
- `docs/version-matrix.md` pin API schema `6.0`, `review-policy-f006-v1`, reviewer seed.
- `uv sync --frozen --all-groups` (không thêm runtime library mới).
- API, PostgreSQL (và Redis nếu classify gold cần worker) của environment hiện có.
- Gold classification fixtures A/B/C/D/E/F/G từ F005 (proposal **không** `VERIFIED`).
- Reviewer seed: `steward-hr`, `steward-crm`, `steward-gov`, `steward-b`.
- Fixture synthetic; không secret/PII thật.

## 2. Automated Acceptance Path

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py f006-fixtures verify
uv run --frozen python scripts/dev.py f006-demo --fixture A
uv run --frozen python scripts/dev.py f006-demo --fixture G
```

Expected:

- `/api/v1`–`/api/v5` và task v1/v2/v3 regression pass unchanged.
- `/api/v6` OpenAPI, review events, verified-annotation, publish-eligibility validate.
- Migration head is `f006_0006_hitl_review`.
- Proposal F005 rows unchanged after approve-with-edits.
- 0 OpenMetadata calls; 0 ProcessingPlan; 0 LLM/retrieve from decide path.
- Concurrent claim/decide: one winner, `REVIEW_VERSION_CONFLICT` for the other.

## 3. Gold Fixtures

Đặt dưới `infra/fixtures/review/` (kỳ vọng trong `gold-expectations.json`):

| ID | Story | P1 |
| --- | --- | --- |
| A | `tbl_24` APPROVE_WITH_EDITS purpose | yes |
| B | CRM PII masked evidence + route | yes |
| C | Finance verified vs HR proposal HIGH | yes |
| D | Reject Sales, no verified | yes |
| E | MORE_CONTEXT, no F004/F005 invoke | yes |
| F | Stale evidence blocks approve | yes |
| G | Two reviewers, version 3 conflict | yes |
| H | SLA overdue no auto-approve | P2 |

```bash
uv run --frozen python scripts/dev.py f006-fixtures verify --set p1
```

## 4. Demo happy path (Fixture A)

1. Ensure F005 proposal exists for `ERP_DB.public.tbl_24` (or ingest after classify).
2. Ingest task:

```bash
curl -sS -X POST "http://127.0.0.1:8000/api/v6/classification-runs/${RUN_ID}/review-tasks" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "X-Actor-ID: steward-hr" \
  -H "Idempotency-Key: f006-ingest-a-0001"
```

3. `GET /api/v6/review-tasks/{task_id}` — package có claims, confidence, evidence, conflict.
4. `POST .../claim` với `If-Match: 1`.
5. `POST .../decisions` `APPROVE_WITH_EDITS` purpose mới + reason, `If-Match` version sau claim,
   `Idempotency-Key` riêng.
6. Assert: `proposal_unchanged=true`; FieldCorrection old/new/reason; verified purpose mới;
   `publish_eligible=true`; outbox `review.decided` một lần hiệu lực.

Replay cùng idempotency key → 200 cùng `decision_id`.

## 5. Concurrency (Fixture G)

Hai actor `steward-hr` và `steward-b` claim hoặc decide cùng `If-Match` version.
Một 200/201; một 409 `REVIEW_VERSION_CONFLICT`. Không hai final decisions.

## 6. Explicit non-goals to observe

- F006 không `POST /api/v5/assets/.../classifications`.
- F006 không retrieve context.
- F006 không gọi catalog publish.
- Tenant khác `GET` task → `NOT_FOUND`.
- Overdue không tự APPROVE (không có job auto-approve để bật).
