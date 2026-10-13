# L1-M01 quality gates

Date: 2026-10-11

Passed gates:

```text
uv run ruff format --check .
291 files already formatted

uv run ruff check .
All checks passed

uv run mypy
Success: no issues found in 207 source files

uv run python scripts/check_architecture.py
Architecture checks passed

uv run python scripts/verify_contracts.py --json
status=passed; schema_count=13; registry_entries=11

uv run pytest
186 passed; coverage 85.34% (required 85%)
```

Focused L1-M01 gate before the full-suite run: 58 passed. The final suite includes four additional
repository-adapter tests and expanded management API tests.

Environment boundary:

- Docker daemon was unavailable (`docker_engine` named pipe absent).
- PostgreSQL DDL compilation, seven-table ownership, row/domain mapping, repository session
  behavior, UoW rollback, outbox locking shape and Alembic head topology passed.
- A real empty-PostgreSQL upgrade/downgrade and true concurrent transaction race were not executed.
  They remain explicit environment-backed proof, not silently converted into mock evidence.
- The module remains absent from `src/data_platform/bootstrap.py`.

## P1 local-first rerun — 2026-10-13

The operator deferred Docker/real-PostgreSQL work until the local product baseline is stable. This
rerun therefore validates only deterministic local behavior and records the remaining gates without
promoting them to PASS.

Passed:

```text
uv sync --frozen --check --cache-dir <isolated-temp-cache>
Checked 67 packages; would make no changes

python -m ruff check src tests scripts
All checks passed

python -m ruff format --check <M01 source and test paths>
91 files already formatted

python -m mypy
Success: no issues found in 394 source files

python scripts/check_architecture.py --json
{"ok": true, "violations": []}

python scripts/verify_contracts.py --json
status=passed; schema_count=31; registry_entries=11

python scripts/dev.py migration-check
foundation_heads=[f000_0001]; layer1_heads=[l1m03_0001]; ok=true

pytest <M01 contract/unit/architecture/integration/security/CP01 paths> --no-cov
68 passed

pytest -m "not integration and not e2e"
233 passed, 29 deselected

pytest -m "integration or e2e" --no-cov
29 passed, 233 deselected
```

Open gates and non-M01 repository findings:

```text
M01-focused coverage: 68 passed; 81.87% (required 85%)
Full non-integration/e2e coverage: 233 passed; 81.23% (required 85%)
Repository-wide format check: 1 M03 file would be reformatted
  src/data_platform/layer1/validation_discovery/api/reference_routes.py
```

The uncovered M01 paths are concentrated in PostgreSQL repositories, unit-of-work failure paths,
publication participation, and outbox workers—the same environment-backed surface deferred with
T089-T092. No production-code change was justified by the passing functional tests. The unrelated
M03 formatting finding was not changed in this M01-only phase.

Decision: **local deterministic suite PASS; P1 operational PostgreSQL proof DEFERRED/INCOMPLETE**.
T089-T092 and T097 remain unchecked. CP03 and `LAYER1_IMPLEMENTED` are unchanged.
