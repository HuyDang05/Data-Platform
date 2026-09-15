# Quickstart Validation Guide — F001 PostgreSQL Source Discovery

Guide này mô tả executable acceptance flow của implementation F001. Các command F001 trong
`scripts/dev.py` đã được implement và parser-validated; các bước cần PostgreSQL/worker thật vẫn
yêu cầu Docker daemon đang chạy.

## 1. Prerequisites và bootstrap

- F000 quality/verify đang pass.
- Docker/uv và local secret/config đã được bootstrap theo F000.
- CRM fixture là synthetic, tách operational DB; worker là process duy nhất đọc CRM secret.

```bash
uv sync --frozen --all-groups
uv run --frozen python scripts/dev.py bootstrap --profile development
uv run --frozen python scripts/dev.py crm-fixture --version v1
```

Expected: fixture v1 tạo `customer`, `product`, `orders`, `order_item`, `audit_log` và một
view cùng read-only `local://crm-demo` credential reference; chạy lại không nhân đôi object.

## 2. Register source

```bash
uv run --frozen python scripts/dev.py source-register \
  --name crm-demo \
  --host crm-db --port 5432 --database crm_dev \
  --credential-ref local://crm-demo --ssl-mode disable \
  --allow-schema public --allow-object '*' --deny-object audit_log
```

Expected: JSON trả `source_id`, `DRAFT/UNKNOWN`, config/scope version 1. Không có password,
DSN hoặc resolved secret. Lưu `source_id` làm `<source-id>` cho các bước sau.

Negative checks:

```bash
uv run --frozen python scripts/dev.py verify --scenario f001-registration
```

Expected: missing field, plaintext/nested password, duplicate name và duplicate endpoint đều
bị từ chối; không tạo partial source. Hai tenant fixture có thể dùng cùng name/endpoint nhưng
không đọc chéo.

## 3. Connection test gate

```bash
uv run --frozen python scripts/dev.py source-test \
  --source-id <source-id> --idempotency-key crm-test-0001 --wait
```

Expected: submit trả run ID trước terminal; run `queued → running → succeeded`, source thành
`ACTIVE/HEALTHY`, config version 1. Bad credential/permission scenarios kết thúc `failed`
với `AUTH_ERROR`/`PERMISSION_ERROR`, không có asset và không lộ raw database error.

## 4. Scoped discovery và asset result

```bash
uv run --frozen python scripts/dev.py source-discover \
  --source-id <source-id> --idempotency-key crm-discovery-0001 --wait
uv run --frozen python scripts/dev.py asset-list --source-id <source-id>
uv run --frozen python scripts/dev.py asset-show --source-id <source-id> --name customer
```

Expected:

- Run pin config/scope v1 và đạt `succeeded` trong demo deadline.
- Mỗi allowlisted table/view xuất hiện đúng một DataAsset; `audit_log` không xuất hiện.
- `customer` detail có exact fields/order, source/canonical datatype, nullable, PK/FK,
  fingerprint, metadata version 1 và creating/last-observed run.
- FK ngoài scope là `EXTERNAL`, không tự tạo target asset.
- Gold comparison đạt 100%:

```bash
uv run --frozen python scripts/dev.py verify --scenario f001-catalog-gold
```

## 5. Idempotent and concurrent discovery

Lặp exact key/input:

```bash
uv run --frozen python scripts/dev.py source-discover \
  --source-id <source-id> --idempotency-key crm-discovery-0001 --wait
```

Expected: trả cùng run, không publish execution mới.

Chạy key mới khi schema chưa đổi:

```bash
uv run --frozen python scripts/dev.py source-discover \
  --source-id <source-id> --idempotency-key crm-discovery-0002 --wait
```

Expected: run mới thành công; mọi asset ID/fingerprint giữ nguyên; 0 DataAsset duplicate và
0 MetadataVersion mới. Automated race test chứng minh same/different-key concurrent submit
chỉ có một active discovery:

```bash
uv run --frozen python scripts/dev.py verify --scenario f001-idempotency
```

## 6. Schema drift

```bash
uv run --frozen python scripts/dev.py crm-fixture --drift add-loyalty-tier
uv run --frozen python scripts/dev.py source-discover \
  --source-id <source-id> --idempotency-key crm-discovery-0003 --wait
uv run --frozen python scripts/dev.py asset-versions \
  --source-id <source-id> --name customer
```

Expected: `customer` asset ID giữ nguyên, fingerprint đổi, đúng một version 2 được tạo và diff
có một `FIELD_ADDED` cho `loyalty_tier`; version 1 vẫn đọc được. Scenario A→B→A tạo version
3, không bị dedupe theo fingerprint lịch sử.

## 7. Missing object và failed publish

```bash
uv run --frozen python scripts/dev.py verify --scenario f001-missing-object
uv run --frozen python scripts/dev.py verify --scenario f001-atomic-publish
```

Expected:

- Object vắng trong complete run nhưng vẫn thuộc pinned allow scope thành `NOT_OBSERVED`;
  scope exclusion hoặc failed run không bị hiểu nhầm là source deletion.
- Fault tại collection, normalization hoặc từng publish stage làm run `FAILED`; 0 partial
  current result, prior version/status vẫn đọc được.

## 8. Contract, security và architecture gates

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py verify --scenario f001-security
uv run --frozen python scripts/dev.py quality
uv run --frozen python scripts/dev.py verify --profile integration
```

Expected:

- Generated OpenAPI semantic-match reviewed F000 + F001 contracts; operation message positive/
  negative fixtures pass exact v1 schema.
- Secret canary vắng khỏi tracked files, API, operational DB, queue, log và result.
- Cross-tenant source/run/asset/version reads trả not found.
- Connector transaction là read-only; write-attempt probe bị PostgreSQL từ chối.
- Architecture gate chặn Layer 1 domain/application import FastAPI, SQLAlchemy, psycopg,
  Celery hoặc Foundation internal modules.

## 9. Completion evidence

Một command tổng hợp được phép gọi đúng các bước trên, nhưng không thay automated tests:

```bash
uv run --frozen python scripts/dev.py f001-demo --profile development
```

Evidence đã redact phải ghi commit/build, fixture/gold version, source/run IDs, asset/version/
diff counts và exit status. F001 đạt khi luồng register → test → discover → view → unchanged
rerun → drift chạy xong và mọi gate ở Section 8 pass; không yêu cầu UI, benchmark, scheduler,
production secret manager hay dashboard.

### Verified evidence — 2026-09-15

| Gate/command | Kết quả | Evidence |
|---|---|---|
| `uv run --frozen python scripts/dev.py quality` | PASS | 278 passed, 16 Docker-skipped, 1 E2E deselected; coverage 89.74%; frozen lock, format, Ruff, mypy, contracts, architecture, secrets và configuration đều pass |
| `uv run --frozen python scripts/verify_contracts.py` | PASS | F001: 11 OpenAPI operations, 22 schemas, 95 local references, 1 queue example |
| `uv run --frozen python scripts/dev.py verify --scenario f001-security` | PASS | 10 passed; run `4f3d1007-d943-4cc3-9c10-946587c712dd`; least-privilege reader, tenant isolation, redaction và read-only connector assertions đều pass |
| `uv run --frozen python scripts/dev.py verify --scenario f001-e2e` | PASS | Clean Docker run `3232b54c-5885-42b5-8ec7-b3f71ecae406`; register → connection → initial/unchanged discovery → drift đều pass trong 53.485s |
| `uv run --frozen python scripts/dev.py f001-demo --profile test --run-id f001phase12` | PASS | Isolated clean profile để giữ nguyên dữ liệu development: source `6f597eb7-39fe-4bb5-87bf-aad452fd7528`, 4 terminal runs, 5 assets, customer version 2, 1 changed asset và 1 `FIELD_ADDED` diff |

Build evidence dùng source revision `4719a9bd6e497fa65b96886c0117110725ddf601`; fixture SHA-256 là
`0f62d78209b0c750b8ec92dad1443216392c8273a032729c8f8034328ce531fc` (v1) và
`ab7d6d96f0ebec59b4389ca9c346faf0489a1cd655718b4e0ad94d9383044382` (drift). Profile test
được chọn cho demo cuối vì volume development hiện hữu được bảo toàn, không xóa dữ liệu người dùng.
