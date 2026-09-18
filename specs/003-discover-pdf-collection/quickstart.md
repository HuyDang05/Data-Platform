# Quickstart Validation — F002 PDF Collection Discovery

Guide này là acceptance/run validation sau implementation. Nó không thay [spec](./spec.md),
[data model](./data-model.md) hoặc [contracts](./contracts/README.md), và không yêu cầu setup
production IAM/TLS/monitoring.

## 1. Prerequisites

- F000/F001 quality gates đang pass và local tool versions đúng `docs/version-matrix.md`.
- `uv sync --frozen --all-groups` đã hoàn tất sau khi lock `boto3` và `pypdf`.
- Docker engine hoạt động; ports của API/PostgreSQL/Redis/representative MinIO đang rảnh.
- Không dùng credential doanh nghiệp thật. Fixture và secrets đều synthetic/local.

## 2. Automated acceptance path

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py pdf-fixture --version v1
uv run --frozen python scripts/dev.py pdf-demo --profile integration
```

Expected:

- F001 v1 contract/regression tests vẫn pass không sửa expectation.
- `/api/v2` OpenAPI và operation task v1 schema validate.
- Layer 1 migration head là `f002_0002_pdf_collection`.
- Gold flow register → access test → discover → unchanged → change/remove → restore pass.
- Evidence artifact chỉ chứa IDs, counts, checksums/status/provenance; không chứa credential,
  signed URL hoặc PDF extracted content.

## 3. Validate the representative fixture

```bash
uv run --frozen python scripts/dev.py pdf-fixture --version v1
uv run --frozen python scripts/dev.py pdf-fixture --version v2
```

`pdf-fixture` verifies every checked-in synthetic object against its pinned size and SHA-256
gold manifest. It does not upload data or require object-store credentials. The E2E demo uses
the same bytes through a deterministic read-only S3-compatible adapter.

Expected seed summary:

- Bucket `f002-documents`, configured root `documents/`.
- Include `**`; exclude `private/**`; candidate type PDF.
- Có valid, multi-page, scanned, encrypted, corrupted, fake `.pdf`, extensionless PDF,
  uppercase `.PDF`, Unicode/space path, non-PDF, same-bytes-different-path và changed target.
- Gold expectation file/version checksum được in, không in secret.

## 4. Register PDF collection source

```bash
curl -sS -X POST http://127.0.0.1:8000/api/v2/sources \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Content-Type: application/json" \
  --data @infra/fixtures/pdf/source-registration.json
```

Representative request shape:

```json
{
  "schema_version": "2.0",
  "producer": "developer-cli",
  "source_type": "PDF_COLLECTION",
  "name": "pdf-demo",
  "description": "Synthetic F002 gold collection",
  "configuration": {
    "configuration_kind": "S3_COMPATIBLE_PDF",
    "endpoint_origin": "http://minio:9000",
    "bucket": "f002-documents",
    "root_prefix": "documents/",
    "region": "us-east-1",
    "addressing_style": "path",
    "credential_ref": "local://pdf-demo-readonly"
  },
  "scope": {
    "scope_kind": "FILE_PATH",
    "candidate_type": "PDF",
    "rules": [
      {"effect": "ALLOW", "path_pattern": "**"},
      {"effect": "DENY", "path_pattern": "private/**"}
    ]
  }
}
```

Expected:

- `201`, `source_type=PDF_COLLECTION`, `DRAFT/UNKNOWN`, configuration/scope version 1.
- Response contains `credential_ref` only; no access/secret key or signed URL.
- Re-registering same logical endpoint/bucket/root in `local-demo` returns `409`.

## 5. Test access and start discovery

Use the returned `source_id`:

```bash
curl -sS -X POST "http://127.0.0.1:8000/api/v2/sources/${SOURCE_ID}/connection-tests" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Idempotency-Key: pdf-access-v1-0001"

curl -sS -X POST "http://127.0.0.1:8000/api/v2/sources/${SOURCE_ID}/discoveries" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Idempotency-Key: pdf-discovery-v1-0001"
```

Poll `GET /api/v2/operation-runs/{run_id}`. Expected access test `SUCCEEDED`, source
`ACTIVE/HEALTHY`; discovery request returns before terminal and then reaches `SUCCEEDED`.

## 6. Validate initial assets and issues

```bash
curl -sS "http://127.0.0.1:8000/api/v2/assets?source_id=${SOURCE_ID}&asset_type=PDF_DOCUMENT" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo"

curl -sS "http://127.0.0.1:8000/api/v2/asset-issues?run_id=${DISCOVERY_RUN_ID}" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo"
```

Compare against `infra/fixtures/pdf/gold-metadata-v1.json`:

- Every allowed PDF candidate has exact relative path, size, SHA-256/status, MIME/validation,
  PDF properties and provenance expected.
- `private/**` creates no asset/issue leak; plain non-PDF is skipped.
- Encrypted/corrupted/fake PDF has intended asset status and safe issue.
- Same bytes at different paths create two asset IDs with same checksum.
- No output contains PDF text/chunk/embedding/LLM result.

## 7. Unchanged rediscovery and idempotency

Submit a new discovery key without changing fixture, then replay that same key.

Expected:

- New logical run: `added=0`, `changed=0`, `reactivated=0`, `missing=0`.
- `unchanged` equals conclusive existing candidates; asset IDs/checksums/fingerprints remain.
- Version history sizes remain unchanged.
- Same-key replay returns same run; request during active run does not create a competing run.

## 8. Change and missing transition

```bash
uv run --frozen python scripts/dev.py pdf-fixture --version v2
```

Run discovery with a new key. Expected:

- Changed file keeps asset ID and gets exactly one next MetadataVersion with typed diff.
- Removed file becomes `NOT_OBSERVED`; current version and last-observed facts stay intact;
  observation-status provenance points at this run.
- Last-modified-only fixture creates no version.
- Snapshot summary counts match gold v2; no unrelated asset changes.

## 9. Restore the missing file

```bash
uv run --frozen python scripts/dev.py pdf-fixture --version v1
```

Run discovery again. Expected missing asset returns `ACTIVE` with the same asset ID. If restored
bytes match current fingerprint, no version is added; otherwise exactly one version is added.

## 10. Failure safety checks

Run targeted scenarios:

```bash
uv run --frozen python scripts/dev.py verify --profile integration --scenario f002-incomplete-scan
uv run --frozen python scripts/dev.py verify --profile integration --scenario f002-item-failures
uv run --frozen python scripts/dev.py verify --profile integration --scenario f001-e2e
```

Expected:

- Repeated/missing pagination token, collection cap or list failure returns failed run and
  publishes no partial snapshot/missing transitions.
- Object changed/disappeared, too large or unreadable after list yields issue and is excluded
  from false missing/version decisions while valid sibling files publish.
- F001 register/test/discover/unchanged/drift behavior remains unchanged through `/api/v1`.

## 11. Acceptance record

Record run/source/asset IDs, contract validation, fixture expectation checksum and transition
counts. Do not copy source PDFs, credentials, raw provider/parser errors or signed URLs into the
artifact. Passing automated scenarios is required; manual walkthrough is supporting evidence.

For a clean automated rerun, `pdf-demo` creates a unique verification identity and isolated
pytest temporary directory, then cleans only resources owned by that identity. The accepted
product surface is technical metadata only; PDF body text, chunks, embeddings and LLM output
remain explicitly out of scope.
