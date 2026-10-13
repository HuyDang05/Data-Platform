# Foundation local development

The Architecture Reset baseline runs only the foundation. Layer 1 is a non-implemented
skeleton and must not be enabled by configuration.

## Inspect and verify

```bash
uv run python scripts/dev.py doctor
uv run python scripts/dev.py migration-check
uv run python scripts/dev.py quality
uv run python scripts/dev.py verify
```

`doctor` is read-only. `migration-check` expects foundation head `f000_0001` and an empty
Layer 1 revision chain.

## Start and stop

```bash
uv run python scripts/dev.py up
uv run python scripts/dev.py down
```

`up` creates only missing local secret files, validates Compose, starts PostgreSQL and Redis,
runs the forward foundation migration, then starts API and worker. `down` is scoped to the
validated Compose project and never passes `--volumes`.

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
