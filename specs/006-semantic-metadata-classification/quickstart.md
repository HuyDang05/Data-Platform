# Quickstart Validation — F005 Semantic Metadata Classification

Guide này là acceptance/run validation sau implementation. Nó không thay
[spec](./spec.md), [data model](./data-model.md) hoặc
[contracts](./contracts/README.md), và không mở rộng thành runbook production hay
hardening.

## 1. Prerequisites

- F000–F004 quality gates đang pass.
- `docs/version-matrix.md` pin API schema `5.0`, task v3, `rules-f005-v1`,
  `glossary-f005-v1`, `classification-policy-f005-v1`, LLM profile
  `llm.disabled.v1` (mặc định).
- `uv sync --frozen --all-groups` (không thêm runtime library mới).
- API, worker, PostgreSQL và Redis của environment hiện có đang chạy.
- Canonical gold assets F001–F003 (`ERP_DB.public.tbl_24`, `customers`, `orders`,
  `POST /returns` / MCP `create_return` nếu đã catalog) và ContextPackage F004 cho
  Fixture A khi test `RULE_GLOSSARY_CONTEXT`.
- Fixture classification là synthetic; không chứa secret/PII thật (Fixture H dùng
  **synthetic credential-like** pattern).

## 2. Automated Acceptance Path

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py f005-fixtures verify
uv run --frozen python scripts/dev.py f005-demo --mode RULE_ONLY
uv run --frozen python scripts/dev.py f005-demo --mode RULE_GLOSSARY
uv run --frozen python scripts/dev.py f005-demo --mode RULE_GLOSSARY_CONTEXT
uv run --frozen python scripts/dev.py f005-demo --mode FULL --llm fake
uv run --frozen python scripts/dev.py f005-eval
```

Expected:

- `/api/v1`–`/api/v4` và task v1/v2 regression pass unchanged.
- `/api/v5` OpenAPI, task v3 và AnnotationProposal schema validate.
- Migration head is `f005_0005_semantic_classification`.
- 0 claim có `verification_status=VERIFIED`.
- `FULL` với `--llm fake` không gọi mạng; `FULL` với LLM disabled ghi
  `degraded_execution` và `llm_stage_status=SKIPPED_POLICY` hoặc `UNAVAILABLE`.
- Eval phân biệt bốn mode.

## 3. Gold Fixtures

Đặt dưới `infra/fixtures/classification/` (kỳ vọng chi tiết trong
`gold-expectations.json`):

| ID | Asset | P1 demo |
| --- | --- | --- |
| A | `ERP_DB.public.tbl_24` + dictionary/SRS context | yes |
| B | `CRM.public.customers` | yes |
| C | `SALES.public.orders` | yes |
| D | `POST /returns` | SHOULD; must not invoke REST |
| E | MCP `create_return` | SHOULD; must not invoke tool |
| F | verified Domain=Finance vs proposal HR | yes |
| G | meaningless name, no evidence | yes |
| H | credential-like sample | yes |

```bash
uv run --frozen python scripts/dev.py f005-fixtures verify --set p1
```

Fixture A expectation: Domain HR, concept Payroll, entity Employee Compensation
Record, sensitivity Confidential, `ma_nv` employee identifier; claim-level
evidence; not VERIFIED.

## 4. Start classification (async)

```bash
curl -sS -X POST "http://127.0.0.1:8000/api/v5/assets/${ASSET_TBL24}/classifications" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Idempotency-Key: f005-classify-a-0001" \
  -H "Content-Type: application/json" \
  --data '{"schema_version":"5.0","asset_version":1,"classification_mode":"RULE_GLOSSARY_CONTEXT","policy_version":"classification-policy-f005-v1","context_package_id":"'"${CONTEXT_A_ID}"'"}'
```

Poll `GET /api/v5/classification-runs/{run_id}` until terminal stage. Then:

```bash
curl -sS "http://127.0.0.1:8000/api/v5/classification-runs/${RUN_ID}/proposal" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo"
```

Expected: `state=PROPOSED`, route not implying human decision, each claim has
method/confidence/evidence_ids.

Same Idempotency-Key + fingerprint → `reused=true`, one effective run.

## 5. Negative / safety checks

- ContextPackage sai asset version → `CONTEXT_PACKAGE_INVALID` / 422.
- Fixture G → confidence ≤ 0.49 trên claims thiếu evidence; route
  `NEEDS_MORE_CONTEXT` hoặc `PENDING_REVIEW`.
- Fixture F → verified Finance unchanged; HIGH conflict; `PENDING_REVIEW`.
- Fixture H → `BLOCKED`, `cloud_llm_called=false`, logs/proposal không chứa raw
  secret pattern value.
- Cancelled run → GET proposal 409; late LLM ignored.
- Tenant header khác → 404 concealment.

## 6. Out of this guide

Không: chọn cloud model, UI review, OpenMetadata, glossary admin, OCR, timeout
tuning, CI matrix mới. LLM cloud chỉ khi settings pin model và policy `llm_enabled`;
walkthrough mặc định dùng fake hoặc disabled.
