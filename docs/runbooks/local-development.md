# Local development runbook

This is the authoritative day-to-day runbook for F000. Run commands from the repository
root. The lifecycle command scopes every Compose operation to its recorded project manifest,
never deletes volumes during normal stop/down, and never prints generated secret values.

## 1. Setup and preflight

Confirm the checkout and host tools, then let the read-only doctor validate exact versions,
Docker readiness, resource identities, and the selected loopback port.

```bash
git status --short
uv --version
docker version
docker compose version
uv sync --frozen --all-groups
uv run --frozen python scripts/dev.py doctor --profile development
```

Doctor must pass before bootstrap mutates resources. If it fails, use the reported code and
the [troubleshooting guide](troubleshooting.md); do not work around identity or revision checks.

## 2. Bootstrap

```bash
uv run --frozen python scripts/dev.py bootstrap --profile development
uv run --frozen python scripts/dev.py evidence --scenario clean-bootstrap
```

Bootstrap is idempotent. It creates ignored, file-backed local secrets, builds one immutable
application image, starts both databases and Redis, migrates only the operational database,
then starts API and worker. A second bootstrap reuses the exact manifest and volumes.

## 3. Migration

```bash
uv run --frozen python scripts/dev.py migrate --profile development
uv run --frozen python scripts/dev.py migration-status --profile development
```

Foundation `migrate` is safe to repeat and uses a bounded advisory lock. Status must
report current and expected head `f000_0001` in `alembic_version`. A mismatch is a stop
condition; never stamp, drop, or reset a volume.

Layer 1 and Layer 2 use **separate** Alembic namespaces (do not reuse the Foundation
version table):

| Namespace | Config | Version table | Expected head |
|-----------|--------|---------------|---------------|
| Foundation | `alembic.ini` via `scripts/dev.py migrate` | `alembic_version` | `f000_0001` |
| Layer 1 | `alembic-layer1.ini` (`migrate_layer1`) | `alembic_version_layer1` | `f007_0007` |
| Layer 2 | `alembic-layer2.ini` (`migrate_layer2`) | `alembic_version_layer2` | `f009_0002` |

Health `migration_namespaces` reports all three heads. Do not collapse Layer 2 onto
Foundation or Layer 1 version tables.

F008 intake demo (no CRM query, no extractor):

```bash
uv run --frozen python scripts/dev.py f008-fixtures verify --set p1
uv run --frozen python scripts/dev.py f008-demo --fixture valid-sql-ready
uv run --frozen python scripts/dev.py f008-demo --flow e2e-from-f007
```

F009 structured processing (Layer 2 binding, not Layer 1 CRM discovery password).
Migrate Layer 2 to `f009_0002`, apply CRM gold + `layer2_customer_reader` GRANT, then
stage artifacts under MinIO/S3 prefix `layer2/structured/` (or the in-process staging
equivalent used by acceptance tests):

```bash
uv run --frozen python scripts/dev.py migrate --profile development
uv run --frozen python scripts/dev.py crm-fixture --version v1
uv run --frozen python scripts/dev.py f009-fixtures verify --set p1
uv run --frozen python scripts/dev.py f009-demo --fixture valid-customer-batches
uv run --frozen python scripts/dev.py f009-demo --flow e2e-from-f007
```

`crm-fixture --version v1` applies `infra/fixtures/crm/v1-schema.sql`, gold
`public.customer` rows, and `infra/fixtures/crm/f009-layer2-reader.sql` (`GRANT SELECT`
on `public.customer` only). Layer 2 reads that role via
`DATA_PLATFORM_LAYER2_SOURCE_PASSWORD_FILE`; do not reuse the Layer 1 discovery secret.

Artifact staging is Layer 2-owned object storage (MinIO in the `pdf` profile, or an
equivalent S3 API). Operational PostgreSQL stores manifests, checksums, and summaries
only — not full source or normalized rows. F009 does not complete Layer 3.

GET progress after a run (tenant-scoped; wrong tenant is 404):

```bash
# GET /api/v1/layer2/runs/{run_id}
# GET /api/v1/layer2/runs/{run_id}/quality-report
```

## 4. Health and API documentation

```bash
uv run --frozen python scripts/dev.py health --expect healthy
uv run --frozen python scripts/dev.py open-docs --print-url
uv run --frozen python scripts/verify_contracts.py
```

Health checks operational PostgreSQL, migration compatibility, and Redis. It explicitly does
not claim worker execution or CRM provisioning readiness. `open-docs` verifies the generated
OpenAPI endpoint before printing the loopback-only Swagger URL.

## 5. End-to-end smoke

```bash
uv run --frozen python scripts/dev.py smoke \
  --nonce 2b568c16-5be1-4d8d-9e4c-b8ba37c4d5f1 \
  --idempotency-key runbook-00000001 \
  --wait
```

The CLI reads the bearer token from its ignored runtime file, submits `ping`, and polls the
durable task until a finite terminal state. Reusing the same key and payload returns the same
logical task; changing the payload with that key is a conflict.

## 6. Logs and diagnosis

```bash
uv run --frozen python scripts/dev.py logs --roles api worker
uv run --frozen python scripts/dev.py logs --role broker
```

Output is bounded to the last 200 lines and is subject to structured redaction. Do not paste
secret files, DSNs, or authorization headers into diagnostic commands or tickets.

## 7. Quality and isolated verification

```bash
uv run --frozen python scripts/dev.py quality
uv run --frozen python scripts/dev.py verify --profile integration
uv run --frozen python scripts/dev.py evidence --scenario documentation
```

`quality` is the same fail-fast gate used by CI. `verify` creates a random isolated test
namespace and removes that exact namespace in `finally`; it never targets development.
Documentation evidence inventories and validates every shell command in this runbook and the
F000 quickstart without recording credentials.

F003 fixture and independent demo commands:

```bash
uv run --frozen python scripts/dev.py f003-fixtures verify
uv run --frozen python scripts/dev.py f003-fixtures verify --flow rest --version v1
uv run --frozen python scripts/dev.py f003-fixtures activate --flow rest --version v2
uv run --frozen python scripts/dev.py f003-demo --flow rest
uv run --frozen python scripts/dev.py f003-demo --flow mcp
uv run --frozen python scripts/dev.py verify --profile integration --scenario f003-rest-references
uv run --frozen python scripts/dev.py verify --profile integration --scenario f003-mcp-unsupported-profile
```

## 8. Restart, stop, and resume

Restart the application roles while preserving databases and queues:

```bash
uv run --frozen python scripts/dev.py restart --roles api worker --profile development
uv run --frozen python scripts/dev.py health --expect healthy
uv run --frozen python scripts/dev.py migration-status --profile development
```

Stop one role for a controlled failure exercise, then resume it:

```bash
uv run --frozen python scripts/dev.py stop --role worker --profile development
uv run --frozen python scripts/dev.py start --role worker --profile development
```

Stop all project containers while preserving named volumes, or bring them back:

```bash
uv run --frozen python scripts/dev.py down --profile development
uv run --frozen python scripts/dev.py up --profile development
```

Volume deletion and database reset are deliberately absent. If data is incompatible, preserve
it and follow the revision recovery procedure rather than deleting it.

## Evidence and handoff

The automated record is `artifacts/f000/us9-documentation.json`. Final acceptance additionally
requires independent clean-checkout walkthrough records for Linux x86-64 and WSL2 with Docker
Desktop. The evidence command reports those records as pending until real reviewer-produced
files exist; it does not synthesize or self-attest them.
