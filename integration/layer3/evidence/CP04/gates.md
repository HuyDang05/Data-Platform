# CP04 — gate outputs

Date 2026-11-20 · base `6f13afd6` · uncommitted working tree · Windows 11, Python 3.12.11 (uv),
SQLite in-memory twin. Real-target lanes read `DATA_PLATFORM_L3_M02_TEST_DATABASE_URL` (unset).

| Gate (quickstart §) | Command | Result |
| --- | --- | --- |
| §2 contract | `uv run python scripts/verify_contracts.py --json` | passed, 70 schemas |
| §2 M07 V2 producer | `uv run pytest --no-cov tests/layer2/contract/chunking_embedding` | 16 passed |
| §2 M02 contracts | `uv run pytest --no-cov tests/layer3/contract/vector_index` | 18 passed |
| §3 format | `uv run ruff format --check .` | 2 files would be reformatted — both pre-existing and untouched (`layer2/database_api_mcp_ingestion/public/v1/reader.py`, `tests/architecture/test_boundaries.py`) |
| §3 lint | `uv run ruff check .` | 1 pre-existing finding in untouched `scripts/inspect_database_schemas.py` (I001); new code clean |
| §3 types | `uv run mypy` | 7 pre-existing errors in untouched `layer5/management_gateway/layer2_capabilities.py` and `layer2/entity_resolution/*`; new code clean |
| §3 architecture | `uv run python scripts/check_architecture.py --json` | `{"ok": true, "violations": []}` |
| §3 architecture tests | `tests/layer3/architecture/test_vector_index_boundaries.py` | 5 passed |
| §5 migrations/integration | `uv run pytest --no-cov tests/layer3/integration/vector_index` | 16 passed, 4 skipped (BLOCKED real target) |
| §5 security | `uv run pytest --no-cov tests/layer3/security/vector_index` | 7 passed, 1 skipped (BLOCKED live grants) |
| §6 unit | `uv run pytest --no-cov tests/layer3/unit/vector_index` | 38 passed |
| §7 CP04 e2e (synthetic) | `uv run pytest --no-cov tests/layer3/e2e/checkpoints/test_cp04_vector_index.py` | 5 passed |
| §8 parity/performance | `uv run pytest --no-cov -m performance tests/layer3/performance/vector_index` | 3 passed, 2 skipped (BLOCKED) |
| Layer 3 + M07 together | `uv run pytest --no-cov tests/layer3 tests/layer2/contract/chunking_embedding tests/layer2/unit/chunking_embedding` | 198 passed, 7 skipped (all skips = BLOCKED real-target lanes); M01 suites unchanged and passing |
| §9 full repository | `uv run pytest --basetemp=<scratchpad>` | 1399 passed, 13 skipped; coverage 79.20% < 85% (gate FAILED) |

Every skip is an explicit `BLOCKED:` real-target lane; none is counted as evidence.

## Migration, grants, isolation, recovery

* Independent chain `l3m02_0001 → 0004`, version table `layer3_vector.alembic_version_l3_m02`;
  repeated `create_all` idempotent on the twin; every revision forbids destructive downgrade.
* Grant statements audited: no DELETE/TRUNCATE/ALL, content tables INSERT-only for the writer,
  reader SELECT + audit INSERT, no Layer 4 or cross-schema grant. Live grant matrix: BLOCKED.
* Isolation: cross-tenant → `VISIBILITY-MISMATCH` with zero hits; role/scope/history denials share
  one payload-free shape; RESTRICTED rows invisible without the `pii` scope (filtered in SQL).
* Recovery: crash after local commit before M04 ack → resume replays the page as `UNCHANGED`,
  artifact `VERIFIED`, zero duplicates, no CURRENT membership before an M04 command.

## Full repository run

`uv run pytest --basetemp=<scratchpad>` (with the repository coverage settings), 12 m 24 s:
**1399 passed, 13 skipped, 0 failed**; exit code 1 only because total coverage is **79.20%**, below
the repository `fail-under=85` (CP03 recorded 78.70% before this work). The coverage gate is
therefore FAILED for the whole repository, which also keeps CP04 BLOCKED.
