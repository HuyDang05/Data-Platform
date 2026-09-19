# Quickstart Validation — F004 Retrieve Documentation Context

Guide này là acceptance/run validation sau implementation. Nó không thay
[spec](./spec.md), [data model](./data-model.md) hoặc
[contracts](./contracts/README.md), và không mở rộng thành runbook production hay
hardening.

## 1. Prerequisites

- F000–F003 quality gates đang pass.
- `docs/version-matrix.md` pin `python-docx==1.2.0`, parser/chunker/index/retrieval
  profiles F004, và API schema `4.0`.
- `uv sync --frozen --all-groups` hoàn tất sau khi lock `python-docx`.
- API, worker, PostgreSQL và Redis của environment hiện có đang chạy.
- Canonical gold assets từ F001 (`ERP_DB.public.tbl_24`, `customers`/`orders`/`returns`)
  đã có trong catalog.
- Gold documents là synthetic; không chứa secret/PII thật.

## 2. Automated Acceptance Path

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py f004-fixtures verify
uv run --frozen python scripts/dev.py f004-demo --flow index
uv run --frozen python scripts/dev.py f004-demo --flow retrieve
```

Expected:

- `/api/v1`, `/api/v2`, `/api/v3` và operation-task v1 regression pass unchanged.
- `/api/v4` OpenAPI và ContextPackage schema validate.
- Migration head is `f004_0004_documentation_context`.
- Index demo (F004A) và retrieve demo (F004B) pass độc lập.
- ContextPackage không có field classification/domain/purpose/sensitivity.
- Same-checksum reindex tạo 0 duplicate chunk/version.

## 3. Gold Fixtures

Đặt dưới `infra/fixtures/docs/`:

| Fixture | File | Role | P1 |
| --- | --- | --- | --- |
| A | `data-dictionary-payroll.docx` | `DATA_DICTIONARY` | yes |
| B | `return-policy-sop.pdf` | `SOP` | yes |
| C | `customer-360-srs.md` | `SRS` | yes |
| E1 | `encrypted.pdf` | n/a | negative |
| E2 | `prompt-injection.md` | `OTHER` | yes |
| E3 | restricted copy of A | `DATA_DICTIONARY` | ACL |

Fixture D (OpenAPI) là P2 — không có trong `f004-demo --flow index` mặc định.

```bash
uv run --frozen python scripts/dev.py f004-fixtures verify --set p1
```

Fixture A expectation: heading “Nhân sự và tiền lương”; table fields `ma_nv`, `hsl`,
`pc_cv`, `bhxh`, `ngay_hl` trên `ERP_DB.public.tbl_24`.

Fixture B expectation: nhiều page/section về điều kiện và quy trình đổi trả.

Fixture C expectation: heading hierarchy Customer 360; references `customers`,
`orders`, `returns`.

## 4. F004A — Index Document

Giả định Document Assets đã catalog qua F002 (hoặc fixture seeder tái sử dụng object
store + PDF/file source hiện có). Không POST source mới chỉ để index.

```bash
curl -sS -X POST "http://127.0.0.1:8000/api/v4/documents/${DOC_A_ID}/index" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Idempotency-Key: f004-index-a-0001" \
  -H "Content-Type: application/json" \
  --data '{"schema_version":"4.0","document_asset_version":1,"document_role":"DATA_DICTIONARY"}'
```

Poll `/api/v4/index-runs/{run_id}` until `succeeded`. Then:

```bash
curl -sS "http://127.0.0.1:8000/api/v4/documents/${DOC_A_ID}/index-state" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo"
```

Expected: `state=INDEXED`, `chunk_count > 0`, heading/table citations không có
`location_kind=PDF_PAGE`.

Lặp cho Fixture B (`SOP`) và C (`SRS`). Encrypted PDF: run `failed` với
`PARSE_BLOCKED`, không publish snapshot.

Re-run cùng checksum + policy + idempotency key: `reused=true`, 0 chunk mới.

## 5. F004B — Retrieve Context

Lấy `target_asset_id` / version của `ERP_DB.public.tbl_24` từ catalog v3 hiện có.

```bash
curl -sS -X POST http://127.0.0.1:8000/api/v4/context/retrieve \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Content-Type: application/json" \
  --data "{\"schema_version\":\"4.0\",\"target_asset_id\":\"${TABLE_24_ID}\",\"target_asset_version\":1,\"query\":\"ma_nv\"}"
```

Expected:

- `result_status=SUCCEEDED`;
- `retrieval_method=LEXICAL_ONLY` (P1) kèm warning `SEMANTIC_INDEX_UNAVAILABLE` nếu
  semantic disabled;
- Data Dictionary chunk chứa `ma_nv` trong top 3;
- `location_kind=HEADING_BLOCK`;
- `target_asset_version` và `query_fingerprint` có mặt;
- không có classification fields.

Các query gold khác:

```bash
# SOP semantic-ish lexical overlap
# query: điều kiện đổi trả  → Fixture B trong top 8, PDF_PAGE citation

# no-result
# query: warehouse_temperature_quantum_code → NO_RESULT, evidence []

# restricted principal → ACCESS_FILTERED hoặc filtered evidence, không lộ title
```

```bash
uv run --frozen python scripts/dev.py f004-eval --gold p1
```

Expected report: Hit@3 = 1.0 trên exact-identifier P1; Precision@8 ≥ 0.75 trên query
đã gán nhãn (lexical allowed).

## 6. Negative and Boundary Checks

- MIME/extension mismatch → `DOCUMENT_FORMAT_UNSUPPORTED` hoặc lỗi cụ thể, 0 chunk.
- Prompt-injection fixture index + retrieve: text có trong chunk nếu được phép đọc;
  policy/index không đổi; 0 tool call.
- Failed reindex sau khi A đã `INDEXED`: last-known-good snapshot vẫn retrieve được.
- Tenant header khác: index/retrieve/get package → not-found concealment.

## 7. Out of This Guide

Không yêu cầu OCR, OpenAPI document index, embedding provider, UI, load test, hay
environment rebuild. Shared run timeout/cancel đã có từ F000–F003; F004 chỉ cần
index run tuân theo state machine hiện có.
