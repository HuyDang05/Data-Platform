# Data Platform — capability-gated management and processing platform

This repository contains the executable foundation, Layer 1 management runtime, and Layer 2
processing modules M01–M08. Implementation, runtime configuration, local verification and
production acceptance are tracked separately in [the current module status](docs/module-status.md).
The main API exposes browser-safe management surfaces and provider-neutral durable run orchestration.
MongoDB and Google Drive have exact-pinned metadata runtimes, durable candidate/review/publication
state and Layer 2 handoff projections. Google Drive remains disabled by default outside development
and test until owner-supplied live acceptance is recorded. Layer 1 is therefore **not complete** and
CP03-v2 remains NOT PASS (`LAYER1_PENDING_COMPLETION`).

## Executable scope

Globally executable capabilities include:

- foundation health, migration compatibility, audit and diagnostic smoke workflow;
- one PostgreSQL operational database and one Redis broker;
- one API process and one worker carrying foundation plus capability-gated Layer 1 task names;
- browser-safe management catalog/source reads; and
- foundation plus Layer 1 migration chains through the supported process role.

Layer 1 has contracts, domain/application code, SQLAlchemy mappings, migrations, provider-owned
runtime factories and durable run plumbing. The production composition executes MongoDB through
its exact adapter pin. Connectors without an enabled exact binding fail with
`L1-CONNECTOR-NOT-AVAILABLE`; Google Drive execution additionally requires an explicit activation
flag and service-account credential reference, and is disabled by default in production. The
dashboard, source detail, connector-aware assets, runs, approvals, audit, publication and handoff
read models are composed from durable backend state. CP03-v2 is NOT PASS. Contract
maturity is mixed and recorded in
[integration/layer1/contract-registry.md](integration/layer1/contract-registry.md). See the
[P0 operational gap report](integration/layer1/layer1-operational-gap-report.md) for the executable
baseline and remaining gaps. The React management application and Layer 2 business runtime are
implemented in the development composition. Production cutover and owner-supplied live acceptance
remain separate release gates.

## Repository shape

```text
src/data_platform/
├── foundation/        # executable platform foundation
├── shared/            # stable cross-module kernel/contracts/observability
├── layer1/            # release candidate, provider execution capability-gated
└── bootstrap.py       # foundation plus guarded management composition root
```

Layer 1 module specs are indexed in [specs/README.md](specs/README.md). Migration and salvage
evidence is under [docs/migration](docs/migration).

## Local commands

Prerequisites are Python 3.12.11, uv 0.12.7 and Docker Compose.

```bash
uv sync --frozen
uv run python scripts/dev.py doctor
uv run python scripts/dev.py migration-check
uv run python scripts/dev.py quality
uv run python scripts/dev.py verify
uv run python scripts/dev.py up
uv run python scripts/dev.py down
```

For the complete management development process set (migration, API, queue-scoped Windows workers
and React frontend)
against already configured PostgreSQL/Redis, use:

```powershell
.venv\Scripts\python.exe scripts/dev_management.py
```

The launcher uses 9 bounded local `pool=solo` processes for control, shared M02/M03 ingestion, M04,
downstream M05-M08 and maintenance queues. This provides real asset-level parallelism on Windows
without requiring Linux, Docker or a thread-safe rewrite while respecting the current managed
PostgreSQL/Redis connection limits. See the local-development runbook for balanced worker-count
environment overrides.

This is a development entry point, not cutover evidence. MongoDB Atlas and feature-gated Google
Drive source creation, validation and metadata-only discovery are implemented. DynamoDB,
Cassandra, S3-compatible and SharePoint remain BETA/view-only; the nine extended connectors are
catalog/read-only. See the [live acceptance runbook](docs/runbooks/layer1-live-acceptance.md).

`down` never removes volumes. The reset did not connect to, migrate, truncate or delete any
pre-existing database or Docker volume.

## Quality contract

The local gate verifies the frozen environment, formatting, lint, strict typing, architecture,
the executable contract registry, and the complete repository test suite with the configured
branch-coverage threshold. The architecture gate enforces:

- foundation/shared do not import layers;
- Layer 1 domain remains framework-free;
- cross-layer internals are forbidden;
- provider execution remains fail-closed until the Layer 1 activation gate;
- Layer 1 contracts are versioned and ORM-free;
- superseded runtime terms and versioned routes do not re-enter active code/config.

See [docs/runbooks/local-development.md](docs/runbooks/local-development.md) and
[docs/architecture/boundaries.md](docs/architecture/boundaries.md).

For the Layer 2 Wave 4 durability profile, configuration, lifecycle, reconciliation, retention,
backup/restore drill, evidence status and known limitations, see the
[production-like runbook](docs/runbooks/layer2-wave4-production-like.md). This profile covers the
M01-M05 durability seam. M06-M08 are now implemented, but their production profiles are not
configured by default; final Layer 3 publication remains blocked until those profiles and a real
consumer have live acceptance evidence.

## Demo-0 through Demo-5 management console

This opt-in profile uses the PostgreSQL and Redis settings already present in `.env`. It registers
the configured operational PostgreSQL database as a source, stores the source in the reviewed M01
tables, validates the connection, and reads only `information_schema` metadata for the selected
schemas. Credentials remain in backend secret files and are never accepted by the browser API.
With Supabase and Redis Cloud configured, this demo path does not require Docker, WSL, or a VM.

Prepare the reviewed foundation/M01 migrations, ensure the repeatable demo source exists, and start
the API plus management console with one command:

```powershell
.venv\Scripts\python.exe scripts/dev_local.py
```

Open `http://127.0.0.1:8000`. The page shows foundation health, source registration, connection
validation, the real PostgreSQL schema/table/column tree, and a minimal gated publish action backed
by M01. Source rows and the active published version persist in Supabase, so a browser refresh or
process restart reloads them from M01. The demo preparation is idempotent and does not delete data,
volumes, or secret files. Use `--prepare-only` to prepare/check without starting the server, or
`--no-seed` to skip creation of the repeatable `supabase-demo` source.

To verify the same health, validation, discovery, publish, and restart-persistence journey without a
browser:

```powershell
.venv\Scripts\python.exe scripts/demo_smoke.py
```

This demo adapter deliberately supports only the configured operational PostgreSQL credential. Its
publish action is a minimal M01 configuration activation for demonstration; it is not the complete
M03 manifest publication workflow. The profile does not mount M01/M02/M03 into
`data_platform.bootstrap`, register Layer 1 workers, publish a production manifest, or claim
CP03/`LAYER1_IMPLEMENTED` completion.
