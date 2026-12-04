# Local development

The development profile composes the MongoDB and Google Drive connectors, Layers 1-4 (Layer 3 and
Layer 4 opt-in by setting) and the management console. CI and production-like profiles keep
incomplete connector capabilities fail-closed.

## Inspect and verify

```bash
uv run python src/scripts/dev.py doctor
uv run python src/scripts/dev.py migration-check
uv run python src/scripts/dev.py quality
```

`doctor` is read-only (Python, uv, Node and the safety of `.env`). `migration-check` expects
foundation head `f000_0001`, Layer 1 head `l1m03_0002`, Layer 2 head `l2w5_0001` and the Layer 3
curated head `l3m01_0004`. `quality` runs the complete deterministic repository gate; it performs no
live provider acceptance.

## Run against managed PostgreSQL and Redis

The API and workers run directly on the host. Configure the existing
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
on process primitives that are not reliable there. Linux keeps Celery's default pool.

No Redis or PostgreSQL credential is placed in a URL in `.env`; the runtime resolves each
secret only from its configured file.

## L5-M02 management web application

With PostgreSQL/Redis (local or managed) and secret files already configured, start migration,
backend API, queue-scoped workers, recovery scheduler and Vite frontend together:

```powershell
.venv\Scripts\python.exe src/scripts/dev_management.py
```

The local `development` profile enables both MongoDB and Google Drive runtimes automatically; no
feature-flag command is required. CI and production remain fail-closed for Google Drive.

Use `--dry-run` to inspect every command without starting processes. Windows uses
queue-scoped `pool=solo` worker processes so the expensive stages progress independently. The
default is 14 workers:

| Group | Processes | Queues |
| --- | --- | --- |
| `CONTROL` | 1 | foundation smoke, L1 validation/discovery, M01 workflow and status |
| `NOSQL_INGESTION` | 1 | M02 MongoDB reads |
| `DOCUMENT_EXTRACTION` | 2 | M03 PDF/DOCX/TXT extraction |
| `M04` | 1 | M04 normalization and recovery |
| `ENTITY_RESOLUTION` | 1 | M05 (solo, cohort-ordered) |
| `DOWNSTREAM` | 1 | M06, M07 and M08 (manual stages) |
| `MAINTENANCE` | 1 | maintenance and recovery beats |
| `LAYER3_CONTROL` | 2 | L3-M04 coordination: sync, route results, outbox relay, heads |
| `LAYER3` | 4 | L3-M01/M02/M03 materialization routes |

Override a group with `DATA_PLATFORM_<GROUP>_WORKER_PROCESSES` (1-16, at most 16 processes in
total; every solo worker is a full Python process of about 230 MB). The launcher also checks the Redis connection budget: a busy
solo worker holds 4 broker connections, the API 4 and the scheduler 2 (62 at peak by default), and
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

To run the frontend alone against an already running API on `127.0.0.1:8000`:

```powershell
Set-Location src/frontend/management-web-app
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. The development server proxies `/api/management` and `/health` to the
gateway. With the launcher the gateway runs in `accounts` mode and the console asks for a sign-in;
provision the accounts once with `uv run python src/scripts/seed_management_accounts.py --apply` (there is
no self-registration) and restart the API afterwards. Running only `bootstrap api` keeps the
`development_headers` mode unless `DATA_PLATFORM_MANAGEMENT_IDENTITY_MODE=accounts` is set. Screens, routes and the end-to-end operator flow are in
[management-user-guide.md](management-user-guide.md): sources `/sources`, processing runs
`/pipeline/runs`, stage gates `/pipeline/stages`, quality `/quality`, catalog `/catalog`.

Layer 3 and Layer 4 are opt-in. Their settings are `DATA_PLATFORM_ENABLE_LAYER3_CURATED_RUNTIME`,
`..._VECTOR_RUNTIME`, `..._GRAPH_RUNTIME`, `..._CATALOG_RUNTIME` and
`DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` (with the connection, secret-file, role and
organization settings declared in `foundation/infrastructure/configuration/settings.py`). Each Layer 3
store has its own Alembic configuration under `migrations/`; apply it before enabling the store.

The launcher composes M01-M08 in the development profile and stores encrypted content under
`DATA_PLATFORM_LAYER2_CONTENT_ROOT` (`.runtime/layer2`); PostgreSQL remains authoritative for run,
step, checkpoint, reference, lineage and review metadata. The workflow policy is
`thesis-m01-m08-v1` when the M06, M07 and M08 runtimes are ready (otherwise
`thesis-m01-m07-v1` or `thesis-m01-m06-v1`); `GET /api/management/v1/layer2/capabilities` and the
"System Health" screen (`/monitoring/health`) show why a module is not ready.

Optional Layer 2 configuration (all in `.env`, secrets as files under `DATA_PLATFORM_SECRET_ROOT`):

| Setting | Effect |
| --- | --- |
| `DATA_PLATFORM_M06_MODEL_*` | Gemini assist for M06 documents (`SINGLE_AGENT`); check with `src/scripts/m06_model_check.py`; without it M06 runs rules only |
| `DATA_PLATFORM_M07_MODEL_ROOT`, `DATA_PLATFORM_M07_DENSE_PROFILE=none` | location of the pinned `BAAI/bge-m3` files (verified by SHA-256 when M07 loads them), or disable profile B |
| `DATA_PLATFORM_<GROUP>_WORKER_PROCESSES`, `DATA_PLATFORM_BROKER_MAX_CLIENTS` | worker counts and Redis budget (see above) |

Operator flow after Layer 1 publication: each published manifest runs automatically to M04; then
open the gates on **Stage Orchestration** (`/pipeline/stages`): M05 for a cohort of at least two
sources, then M06, M07 for documents and M08 (judge the MongoDB run before the file run).

No page load, refresh or polling request starts validation, discovery or publication; commands
require an explicit allowed action.

For Atlas onboarding, follow [mongodb-atlas-ui-onboarding.md](mongodb-atlas-ui-onboarding.md).
The UI accepts the credential once, stores only an encrypted server-side reference, and never
requires editing `.env` or a source file.

For Google Drive setup, follow [google-drive-setup.md](google-drive-setup.md).
