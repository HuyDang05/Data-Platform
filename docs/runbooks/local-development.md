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

## Failure handling

If Docker is unavailable, local static gates remain usable but container build, fresh migration,
health and smoke verification are blocked. Do not report the reset baseline as complete until
those external gates pass. See [troubleshooting.md](troubleshooting.md).
