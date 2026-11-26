# Reading guide for AI assistants and new contributors

Updated 2026-11-26.

## Which text to trust (highest first)

1. Code and tests under `src/`, `frontend/management-web-app/src/`, `tests/`, `migrations/`.
2. Current-state documents:
   [system-overview](docs/architecture/system-overview.md),
   [boundaries](docs/architecture/boundaries.md),
   [module-status](docs/module-status.md),
   [version-matrix](docs/version-matrix.md),
   [runbooks](docs/runbooks/),
   [Layer 5 screen ↔ API mapping](docs/design/layer5/INTEGRATION.md) (a later numbered section
   overrides an earlier one).
3. **Not current state:** `specs/` (design-time spec/plan/tasks, including unchecked boxes),
   `docs/design/layer5/README.md` and `*.dc.html` (original UI design), `docs/adr/` (decisions as of
   their date), `docs/integration/` (formal checkpoint and registry status as of the dates written),
   `.specify/`, `.agents/`, `.claude/` (workflow tooling).

`DRAFT`, `BLOCKED`, `PENDING` or `NOT PASS` in a checkpoint or registry means the formal evidence was
not produced. It does **not** mean the code is missing: Layers 1-5 are implemented and run in the
development composition.

## Facts that are easy to get wrong

* `src/data_platform/bootstrap.py` is the single composition root.
* Layer 3 **pulls** published M08 manifests; the Layer 2 V3 push publication port is unused legacy.
* Layer 3 keeps outputs and references only; there is no raw store.
* M05 runs on one worker; M05-M08 are opened manually; M02/M03/M04 run automatically on publish.
* Layer 3 and Layer 4 are opt-in by `DATA_PLATFORM_ENABLE_*` settings (`.env.example` lists them).
* The browser talks only to `/api/management/v1` (and `/health`); identity is development headers.
* Gateway read views must not call another layer while holding a unit of work (shared connection
  pool; see INTEGRATION.md section 39).
* The old React tree (`src/features/`, `src/api/management.ts`) was removed on 2026-11-26; screens
  live in `frontend/management-web-app/src/modules/`, shared code in `src/shared/`.
* Not yet exercised on the real system: approve review items → re-run M08 → manifest v2 → Layer 3 →
  Layer 4.

## Working rules

* Work on `main` only; do not create feature branches.
* Do not read or print `.env` or `.secrets/`.
* Commit or push only when the owner asks.
* Checks: `uv run python scripts/dev.py quality`, `scripts/check_architecture.py`,
  `scripts/verify_contracts.py`; frontend `npm run typecheck`, `npm run lint`, `npm run test`,
  `npm run build`.
