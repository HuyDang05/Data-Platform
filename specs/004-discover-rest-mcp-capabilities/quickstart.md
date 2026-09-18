# Quickstart Validation — F003 REST API and MCP Capability Discovery

Guide này là acceptance/run validation sau implementation. Nó không thay
[spec](./spec.md), [data model](./data-model.md) hoặc
[contracts](./contracts/README.md), và không mở rộng thành runbook production.

## 1. Prerequisites

- F000–F002 quality gates đang pass.
- `docs/version-matrix.md` pin OpenAPI 3.1.1, MCP 2025-11-25,
  `openapi-spec-validator==0.8.5`, `mcp==1.29.0`, `httpx==0.28.1`,
  `referencing==0.37.0` và `rfc8785==0.1.4`.
- `uv sync --frozen --all-groups` hoàn tất sau khi lock dependencies.
- API, worker, PostgreSQL và Redis của environment hiện có đang chạy.
- Gold OpenAPI fixture và MCP fixture server dùng dữ liệu synthetic, không có secret/PII thật.

## 2. Automated Acceptance Path

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py f003-fixtures verify
uv run --frozen python scripts/dev.py f003-demo --flow rest
uv run --frozen python scripts/dev.py f003-demo --flow mcp
```

Expected:

- Existing `/api/v1`, `/api/v2` and operation-task v1 contract regressions pass unchanged.
- `/api/v3` reviewed/generated OpenAPI validates.
- Migration head is `f003_0003_rest_mcp_capabilities`.
- REST and MCP demos pass independently.
- REST fixture reports business-operation calls = 0.
- MCP fixture reports resource reads = 0 and tool invocations = 0.

## 3. Validate Gold Fixtures

```bash
uv run --frozen python scripts/dev.py f003-fixtures verify --flow rest --version v1
uv run --frozen python scripts/dev.py f003-fixtures verify --flow rest --version v2
uv run --frozen python scripts/dev.py f003-fixtures verify --flow mcp --version v1
uv run --frozen python scripts/dev.py f003-fixtures verify --flow mcp --version v2
```

REST v1 expectation:

- in scope: `GET /customers/{id}`, `GET /orders/{id}`, `GET /returns/{id}`,
  `POST /returns`, `PATCH /returns/{id}`;
- excluded: `POST /admin/reindex`;
- local and allowed external references;
- path/query/header parameters, request body, multiple response statuses and non-secret
  security declarations;
- one deprecated operation and one operation without `operationId`;
- duplicate-key YAML and equivalent templated-path collision negative variants.

MCP v1 expectation:

- resources: `crm://customers/{id}`, `docs://returns-policy`;
- template: `crm://customers/{customer_id}/orders/{order_id}`;
- tools: `search_customer`, `create_return`, `delete_customer`, `ambiguous_tool`;
- fixture counters begin at zero for resource read, prompt get and tool call.

v2 fixtures change one REST schema, one MCP tool schema/policy and remove one capability for
drift/missing validation.

## 4. Register REST/OpenAPI Source

```bash
curl -sS -X POST http://127.0.0.1:8000/api/v3/sources \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Content-Type: application/json" \
  --data @infra/fixtures/openapi/source-registration.json
```

Representative request shape:

```json
{
  "schema_version": "3.0",
  "producer": "developer-cli",
  "source_type": "REST_API",
  "name": "returns-api-demo",
  "owner": "data-engineering",
  "configuration": {
    "configuration_kind": "OPENAPI",
    "profile": "3.1.1",
    "document_reference": {
      "reference_kind": "MANAGED_OBJECT",
      "reference": "fixture://f003/openapi/v1/openapi.yaml"
    },
    "credential_ref": null,
    "external_reference_policy": {
      "allow_relative": true,
      "allowed_origins": ["https://fixtures.data-platform.local"]
    },
    "budgets": {
      "max_document_bytes": 5242880,
      "max_total_bytes": 26214400,
      "max_documents": 20,
      "max_reference_depth": 32
    }
  },
  "scope": {
    "scope_kind": "API_OPERATION",
    "rules": [
      {"effect": "ALLOW", "path_pattern": "/**"},
      {"effect": "DENY", "path_pattern": "/admin/**"}
    ]
  }
}
```

Expected `201`, `REST_API`, `DRAFT/UNKNOWN`, configuration/scope version 1. Response contains
no raw document bytes, token, API key or authorization header.

## 5. Test and Discover REST Metadata

Use returned `source_id`:

```bash
curl -sS -X POST \
  "http://127.0.0.1:8000/api/v3/sources/${REST_SOURCE_ID}/connection-tests" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Idempotency-Key: f003-rest-test-v1-0001"

curl -sS -X POST \
  "http://127.0.0.1:8000/api/v3/sources/${REST_SOURCE_ID}/discoveries" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Idempotency-Key: f003-rest-discovery-v1-0001"
```

Poll `GET /api/v3/operation-runs/{run_id}`.

Expected:

- connection test and discovery reach `succeeded`;
- result profile is `3.1.1`, complete is true and document checksum is present;
- exactly five operations are included and `/admin/reindex` is excluded;
- business-operation request counter remains 0.

## 6. Inspect REST Catalog

```bash
curl -sS \
  "http://127.0.0.1:8000/api/v3/assets?source_id=${REST_SOURCE_ID}&asset_type=API_OPERATION" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo"
```

For each operation, inspect
`GET /api/v3/assets/{asset_id}` and
`GET /api/v3/assets/{asset_id}/versions`.

Verify:

- identity uses uppercase method + normalized path;
- missing `operationId` still produces an asset;
- duplicate `operationId` variant produces separate assets plus warning;
- parameters, request/response schemas, security scheme names and deprecated status match gold;
- provenance identifies document checksum/reference and document location;
- callbacks/webhooks are inert metadata;
- no example is presented as business data.

## 7. REST Reference and Failure Variants

```bash
uv run --frozen python scripts/dev.py verify \
  --profile integration --scenario f003-rest-references
uv run --frozen python scripts/dev.py verify \
  --profile integration --scenario f003-rest-invalid-document
```

Expected:

- local and approved external references resolve within budget;
- circular reference terminates with explicit cycle evidence;
- blocked/unresolved/depth-exceeded reference creates located safe issue;
- malformed/empty/unsupported document fails without replacing last-known-good;
- no variant sends a request to any described business endpoint.

## 8. Register MCP Source

```bash
curl -sS -X POST http://127.0.0.1:8000/api/v3/sources \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Content-Type: application/json" \
  --data @infra/fixtures/mcp/source-registration.json
```

Representative trusted-local request:

```json
{
  "schema_version": "3.0",
  "producer": "developer-cli",
  "source_type": "MCP",
  "name": "customer-capabilities-demo",
  "owner": "data-engineering",
  "configuration": {
    "configuration_kind": "MCP_TRUSTED_STDIO",
    "protocol_profile": "2025-11-25",
    "server_definition_ref": "fixture://f003/mcp/customer-server-v1",
    "credential_ref": null,
    "limits": {
      "max_pages": 100,
      "max_items": 10000,
      "max_response_bytes": 5242880
    },
    "policy_version": "f003-demo-v1"
  },
  "scope": {
    "scope_kind": "MCP_CAPABILITY",
    "rules": [
      {
        "effect": "ALLOW",
        "capability_kinds": ["RESOURCE", "RESOURCE_TEMPLATE", "TOOL"],
        "identity_pattern": "*"
      }
    ]
  }
}
```

Expected `201`. The API accepts an allowlisted `server_definition_ref`, not executable path,
argv or shell command.

## 9. Test and Discover MCP Capabilities

```bash
curl -sS -X POST \
  "http://127.0.0.1:8000/api/v3/sources/${MCP_SOURCE_ID}/connection-tests" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Idempotency-Key: f003-mcp-test-v1-0001"

curl -sS -X POST \
  "http://127.0.0.1:8000/api/v3/sources/${MCP_SOURCE_ID}/discoveries" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo" \
  -H "Idempotency-Key: f003-mcp-discovery-v1-0001"
```

Expected:

- negotiated profile is exactly `2025-11-25`;
- two resources, one template and four tools are included;
- run result contains server/capability summary and complete=true;
- resource read, resource subscribe, prompt get/expand and tool invocation counters all remain 0.

## 10. Inspect MCP Catalog and Tool Policy

```bash
curl -sS \
  "http://127.0.0.1:8000/api/v3/assets?source_id=${MCP_SOURCE_ID}&asset_type=MCP_RESOURCE" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo"

curl -sS \
  "http://127.0.0.1:8000/api/v3/assets?source_id=${MCP_SOURCE_ID}&asset_type=MCP_TOOL" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo"
```

Gold policy expectation:

- `search_customer`: `READ_ONLY_CANDIDATE` + `READ_ONLY_ALLOWED`, never invoked;
- `create_return`: `SIDE_EFFECTING` + `HUMAN_APPROVAL_REQUIRED` or stronger deny;
- `delete_customer`: `SIDE_EFFECTING` + `HUMAN_APPROVAL_REQUIRED` or stronger deny;
- `ambiguous_tool`: `UNKNOWN` + `DENY_AUTO_INVOKE`;
- prompt-injection description remains inert untrusted text and changes no behavior.

Filter checks:

```bash
curl -sS \
  "http://127.0.0.1:8000/api/v3/assets?source_id=${MCP_SOURCE_ID}&tool_risk=UNKNOWN&execution_policy=DENY_AUTO_INVOKE" \
  -H "Authorization: Bearer ${DATA_PLATFORM_DEV_TOKEN}" \
  -H "X-Environment-ID: data-platform-dev" \
  -H "X-Tenant-ID: local-demo"
```

Expected result contains `ambiguous_tool`.

## 11. Unchanged Rerun and Idempotency

For each source, submit a new discovery key without changing fixture, then replay that same key.

Expected:

- new logical run has `added=0`, `changed=0`, `missing=0`;
- asset IDs, fingerprints and version counts remain unchanged;
- replay receives the same effective run;
- concurrent request creates no competing publication.

## 12. Drift and Missing

```bash
uv run --frozen python scripts/dev.py f003-fixtures activate --flow rest --version v2
uv run --frozen python scripts/dev.py f003-fixtures activate --flow mcp --version v2
```

Run discovery using new idempotency keys.

Expected:

- changed REST operation retains asset ID and gets one version with `SCHEMA_CHANGED` or
  `SECURITY_CHANGED` as gold defines;
- changed MCP tool retains asset ID and gets one version with `SCHEMA_CHANGED` and/or
  `POLICY_CHANGED`;
- removed asset becomes `MISSING` only from a complete run;
- after the default third complete absence it becomes `DEPRECATED`;
- version comparison endpoint returns deterministic structured changes.

## 13. Partial, Cancellation and Protocol Failure

```bash
uv run --frozen python scripts/dev.py verify \
  --profile integration --scenario f003-mcp-pagination-incomplete
uv run --frozen python scripts/dev.py verify \
  --profile integration --scenario f003-mcp-malformed-capability
uv run --frozen python scripts/dev.py verify \
  --profile integration --scenario f003-run-cancel-timeout
uv run --frozen python scripts/dev.py verify \
  --profile integration --scenario f003-mcp-unsupported-profile
```

Expected:

- pagination disconnect/limit, duplicate cursor or integrity-impacting malformed item does not
  promote a snapshot or increment missing;
- relevant `list_changed` notification during enumeration makes the run incomplete;
- unsupported MCP profile returns `MCP_PROTOCOL_ERROR`;
- cancelled/timed-out run cannot publish through a late callback;
- last-known-good assets and versions remain readable.

## 14. Compatibility and Focused Invariants

```bash
uv run --frozen python scripts/dev.py verify \
  --profile integration --scenario f003-compatibility
uv run --frozen python scripts/dev.py verify \
  --profile security --scenario f003-core-invariants
```

Expected:

- F001 PostgreSQL and F002 PDF flows pass unchanged through their original API versions;
- source/run/asset lookup for another tenant returns not-found;
- registration/run/catalog output contains references, not plaintext credential;
- blocked document/reference endpoint is never fetched;
- forbidden-operation counters remain zero.

No production IAM/TLS, broad OAuth, dashboard, load/HA or operations-support suite is required
for F003 acceptance.

## 15. Acceptance Record

Record:

- reviewed/generated contract validation;
- fixture checksums and protocol profiles;
- source/run IDs and result counters;
- operation/resource/template/tool asset IDs and version comparisons;
- forbidden-call counter snapshots before and after each flow.

Do not copy OpenAPI examples, credential values, authorization headers, MCP resource content,
raw tool arguments/results or unsanitized upstream errors into evidence. Automated scenarios
are required; manual walkthrough is supporting evidence only.
