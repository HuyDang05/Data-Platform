# Local development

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
`l1m03_0002`, and Layer 2 head `l2w5_0001`. `quality` and `verify` run the same complete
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

Use `--dry-run` to inspect every command without starting processes. Windows uses
queue-scoped `pool=solo` worker processes so the expensive stages progress independently. The
default is 8 workers:

| Group | Processes | Queues |
| --- | --- | --- |
| `CONTROL` | 1 | L1 validation/discovery, M01 workflow and status |
| `NOSQL_INGESTION` | 1 | M02 MongoDB reads |
| `DOCUMENT_EXTRACTION` | 2 | M03 PDF/DOCX/TXT extraction |
| `M04` | 1 | M04 normalization and recovery |
| `ENTITY_RESOLUTION` | 1 | M05 (solo, cohort-ordered) |
| `DOWNSTREAM` | 1 | M06, M07 and M08 (manual stages) |
| `MAINTENANCE` | 1 | maintenance and recovery beats |

Override a group with `DATA_PLATFORM_<GROUP>_WORKER_PROCESSES` (1-16, at most 9 processes in
total for the PostgreSQL pooler). The launcher also checks the Redis connection budget: a busy
solo worker holds 4 broker connections, the API 4 and the scheduler 2 (38 at peak by default), and
the peak must stay below `DATA_PLATFORM_BROKER_MAX_CLIENTS` minus 2 for tooling. The default of
256 matches the configured Redis Cloud database; set the variable only if the broker plan changes.

The launcher supervises every child: a worker, scheduler or API process that exits unexpectedly
is restarted and reported as `[supervisor] ... restarting`; more than 5 exits of one process within
10 minutes stops the runtime with an explicit error instead of flapping. Workers also retry a
refused broker connection indefinitely instead of exiting.

M01 leases: a dispatched command may wait in a solo worker queue for up to the broker visibility
window (4 hours) before it is presumed lost; once a worker reports `RUNNING`, a 15-minute execution
lease starts and M02, M04 and M05 renew it with heartbeats.

On Windows, Ctrl+C terminates the complete API, all worker and Vite process trees (including
executable wrappers); it does not delete data or volumes. Startup fails explicitly when port 8000 or
5173 is already occupied, so a stale runtime cannot be mistaken for the newly started code.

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
groups steps by published asset and exposes only sanitized artifact metadata/lineage.
`/layer2/entities` is the M05 entity explorer (canonical entities, relations, reviews). Layer 1 validation/discovery runs remain under
`/operations/runs` and are never presented as Layer 2 processing runs.

The launcher composes M01-M08 in the development profile and stores encrypted content under
`DATA_PLATFORM_LAYER2_CONTENT_ROOT` (`.runtime/layer2`); PostgreSQL remains authoritative for run,
step, checkpoint, reference, lineage and review metadata. The workflow policy is
`thesis-m01-m08-v1` when the M06, M07 and M08 runtimes are ready (otherwise
`thesis-m01-m07-v1` or `thesis-m01-m06-v1`); `GET /api/management/v1/layer2/capabilities` and the
"Platform Health" page show why a module is not ready.

Optional Layer 2 configuration (all in `.env`, secrets as files under `DATA_PLATFORM_SECRET_ROOT`):

| Setting | Effect |
| --- | --- |
| `DATA_PLATFORM_M06_MODEL_*` | Gemini assist for M06 documents (`SINGLE_AGENT`); check with `scripts/m06_model_check.py`; without it M06 runs rules only |
| `DATA_PLATFORM_M07_MODEL_ROOT`, `DATA_PLATFORM_M07_DENSE_PROFILE=none` | location of the pinned `BAAI/bge-m3` files (`scripts/preflight_layer2_models.py`), or disable profile B |
| `DATA_PLATFORM_<GROUP>_WORKER_PROCESSES`, `DATA_PLATFORM_BROKER_MAX_CLIENTS` | worker counts and Redis budget (see above) |

Operator flow after Layer 1 publication (details in
[management-user-guide.md](management-user-guide.md)): each published manifest runs automatically
to M04; then start M05 for a cohort of at least two sources ("Layer 2 / Entity Resolution"), then
M06 ("Kết quả M06"), M07 for documents ("Kết quả M07") and M08 ("Kết quả M08"; judge the MongoDB run
before the file run).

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
