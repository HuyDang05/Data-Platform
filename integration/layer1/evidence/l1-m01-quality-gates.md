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
