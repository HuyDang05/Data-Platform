# Foundation and Layer 1 local development

The default production profile keeps incomplete connector capabilities fail-closed. The current
Layer 1 release candidate composes MongoDB and feature-gated Google Drive metadata runtimes plus
the management UI; this does not by itself authorize production activation.

## Inspect and verify

```bash
uv run python scripts/dev.py doctor
uv run python scripts/dev.py migration-check
uv run python scripts/dev.py quality
uv run python scripts/dev.py verify
```

`doctor` is read-only. `migration-check` expects foundation head `f000_0001` and Layer 1 head
`l1m03_0002`, and Layer 2 head `l2m08_0001`. `quality` and `verify` run the same complete
deterministic repository gate; neither
performs live provider acceptance.

## Start and stop

```bash
uv run python scripts/dev.py up
uv run python scripts/dev.py down
```

`up` creates only missing local secret files, validates Compose, starts PostgreSQL and Redis,
runs the forward foundation migration, then starts API and worker. `down` is scoped to the
validated Compose project and never passes `--volumes`.

Provider credentials are encrypted in the separate durable `credential-data` volume. Docker
secrets remain read-only under `/run/secrets`; the runtime never writes vault keys or encrypted
credential records into that mount. `down` preserves both operational and credential volumes.

The active services are exactly `operational-db`, `redis`, `api`, and `worker`.
Existing volumes from the superseded architecture are not adopted or deleted.

## Run against managed PostgreSQL and Redis

The API and worker can run directly on the host without Docker. Configure the existing
`DATA_PLATFORM_OPERATIONAL_IDENTITY__*` fields for PostgreSQL and keep its password in
`DATA_PLATFORM_OPERATIONAL_PASSWORD_FILE`.

For Redis Cloud, set all six managed broker fields shown in `.env.example`: host, port,
database, user, password-file, and TLS. The password file must be a non-empty, distinct file
inside `DATA_PLATFORM_SECRET_ROOT`. The managed fields take precedence over
`DATA_PLATFORM_BROKER_URL`; the latter remains supported for a credential-free local Redis.
Use the TLS value required by the provider. `false` sends broker traffic without transport
encryption and is unsuitable across an untrusted network.

Run the foundation migration and processes from separate terminals:

```powershell
$env:PGSSLMODE = "require"
.venv\Scripts\python.exe -m data_platform.bootstrap migrate
.venv\Scripts\python.exe -m data_platform.bootstrap api
.venv\Scripts\python.exe -m data_platform.bootstrap worker
```

On native Windows, the bootstrap selects Celery's `solo` pool because the prefork pool relies
on process primitives that are not reliable there. Linux and container runtimes retain Celery's
default pool.

No Redis or PostgreSQL credential is placed in a URL in `.env`; the runtime resolves each
secret only from its configured file.

## Failure handling

If Docker is unavailable, local static gates remain usable but container build, fresh migration,
health and smoke verification are blocked. Do not report the reset baseline as complete until
those external gates pass. See [troubleshooting.md](troubleshooting.md).

## L5-M02 management web application

With PostgreSQL/Redis (local or managed) and secret files already configured, start migration,
backend API, queue-scoped workers, recovery scheduler and Vite frontend together:

```powershell
.venv\Scripts\python.exe scripts/dev_management.py
```

The local `development` profile enables both MongoDB and Google Drive runtimes automatically; no
feature-flag command is required. CI and production remain fail-closed for Google Drive.

Use `--dry-run` to inspect every command without starting processes. Windows uses multiple
queue-scoped `pool=solo` worker processes so the expensive stages can progress independently
without sharing one serial worker. The connection-safe default is 9 processes: one control,
four shared M02/M03 ingestion, one M04, two downstream M05-M08 and one maintenance worker. The
shared ingestion group automatically gives all four slots to PDF extraction or MongoDB ingestion
when only one source kind is active. Override them
only by rebalancing within the same total process budget, for example:

```powershell
$env:DATA_PLATFORM_INGESTION_WORKER_PROCESSES = "3"
$env:DATA_PLATFORM_M04_WORKER_PROCESSES = "2"
.venv\Scripts\python.exe scripts/dev_management.py
```

Supported group suffixes are `CONTROL`, `INGESTION`, `M04`, `DOWNSTREAM` and `MAINTENANCE`;
each value must be between 1 and 16 and their sum cannot exceed 9. On Windows, Ctrl+C now
terminates the complete API, all worker and Vite process trees (including executable wrappers); it does
not delete data or volumes. Startup fails explicitly when port 8000 or 5173 is already occupied, so
a stale runtime cannot be mistaken for the newly started code.

Workers disable Celery remote-control/pidbox and cap their broker pool at one connection. These
features are unused by the application and disabling them preserves Redis Cloud client capacity for
the task consumers and publishers that the pipeline actually needs.

Start the main API on `127.0.0.1:8000`, then run:

```powershell
Set-Location frontend/management-web-app
npm ci
npm run generate:api
npm run dev
```

Open `http://127.0.0.1:5173/layer2` for the Layer 2 operator overview. Processing runs are grouped
by replay lineage at `/layer2/runs`; expand a lineage to inspect historical attempts. Run detail
groups steps by published asset and exposes only sanitized artifact metadata/lineage. The
`/layer2/entities` route shows real canonical M05 snapshots when the public reader supplies them,
or labels the rows as M05 batch outputs otherwise. Layer 1 validation/discovery runs remain under
`/operations/runs` and are never presented as Layer 2 processing runs.

The launcher enables the development-only M01-M05 composition and stores immutable local
artifacts under `DATA_PLATFORM_LAYER2_CONTENT_ROOT`; PostgreSQL remains authoritative for run,
session, checkpoint and output-reference metadata. M06-M08 are implemented but remain
`NOT_CONFIGURED` unless their explicit runtime bindings/profiles are supplied. A run that only
executes the default path is correctly labelled `Hoàn thành phạm vi M01-M05`.

Open `http://127.0.0.1:5173/dashboard` for Layer 1 management. The development server proxies only
`/api/management` to L5-M01. Dashboard, Connectors, Sources, Assets, Runs, Approvals and Audit use
real backend projections. Settings remains unavailable. Source detail exposes sanitized config
history, validation/discovery history, connector-aware metadata trees, candidate review,
publication/manifest history, handoff and activity. No page load, refresh or polling request starts
validation, discovery or publication; commands require an explicit allowed action.

For Atlas onboarding, follow [mongodb-atlas-ui-onboarding.md](mongodb-atlas-ui-onboarding.md).
The UI accepts the credential once, stores only an encrypted server-side reference, and never
requires editing `.env` or a source file.

For Google Drive setup, follow [google-drive-setup.md](google-drive-setup.md). For the owner-run
release proof covering both live providers and restart/recovery, follow
[layer1-live-acceptance.md](layer1-live-acceptance.md).

After—and only after—an approved cutover, production serves `frontend/management-web-app/dist` as
the sole frontend root. A successful `npm run build` alone does not authorize that switch. Do not
also mount `frontend/management-console`.

### Frontend rollback

1. Stop serving `frontend/management-web-app/dist`.
2. Select `frontend/management-console` as the single previous static root.
3. Keep both directories; do not delete data, run a downgrade, or alter Layer 1 state.
4. Record the rollback reason and failed L5-M02 evidence before resuming traffic.
