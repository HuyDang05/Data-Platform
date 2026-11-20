# Quickstart Validation Guide: L3-M04 — Metadata, Evidence & Lineage Store

This guide validates the future implementation. It does not claim CP02 or CP06 currently passes.

## 1. Prerequisites

- Record exact commit, branch and clean/dirty state.
- Use repository Python 3.12.11 environment.
- Use a disposable PostgreSQL target for `layer3_catalog`; do not reset shared/real schemas.
- Keep PostgreSQL/Neo4j/provider credentials in approved secret references and never print them.
- Lock fixture manifest IDs/versions/checksums, group/entry/omission roots and expected store counts.
- CP01 producer contracts must be present; CP03–CP05 are required before real completed CP06 receipts.

## 2. Contract preflight

```powershell
uv run python -c "import json,pathlib; [json.loads(p.read_text(encoding='utf-8')) for p in pathlib.Path('specs/017-l3-m04-metadata-evidence-lineage-store/contracts').glob('*.schema.json')]"
uv run python scripts/verify_contracts.py --json
uv run pytest --no-cov -m contract tests/layer2/contract/quality_review/test_l3_manifest_reader.py
uv run pytest --no-cov -m contract tests/layer3/contract/metadata_lineage
```

Expected:

- M08 V2 provides exact tenant/id/version/checksum plus completeness and required roots.
- cursor reader is tenant-bound, bounded, deterministic and restartable;
- canonical and legacy event names normalize to one intake identity;
- unknown fields/majors, checksum conflict and cross-tenant requests fail closed;
- all schemas/examples validate and Pydantic/JSON Schema parity passes.

## 3. Static and architecture gates

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py --json
uv run pytest --no-cov -m architecture tests/layer3/architecture
```

Expected: M04 domain is framework-free; only public cross-module imports; SQLAlchemy/Celery remain
in infrastructure/workers; no L1/L2/M01–M03 private repository/table access; exactly four L3 modules.

## 4. Migration and role validation

Against the approved disposable database:

1. apply catalog migration from an empty database;
2. apply it again and confirm no change;
3. prove only M04 writer can mutate `layer3_catalog`;
4. prove L4/L5/read role cannot write and other module roles cannot cross-write;
5. verify indexes/unique constraints, signed cursor key configuration and bounded pool status;
6. run upgrade/rollback only on disposable test DB; production rollback is forward repair.

```powershell
uv run pytest --no-cov -m integration tests/layer3/integration/metadata_lineage
uv run pytest --no-cov -m security tests/layer3/security/metadata_lineage
```

## 5. CP02 core scenarios

```powershell
uv run pytest --no-cov -m e2e tests/layer3/e2e/checkpoints/test_cp02_metadata_lineage.py
```

Required scenarios:

- duplicate same-checksum event → one registry row/job; conflicting checksum → integrity failure;
- lost/out-of-order/legacy-name event recovered by cursor reconciliation;
- event and manual resync race → one job;
- crash after page 7 commit → readback, resume, zero extra effect;
- expired lease/stale fence cannot update successor progress;
- valid M08 `PARTIAL` with 332 omissions completes after all published entries verify;
- v2 completes before v1; late v1 cannot regress head; revoke removes eligibility;
- disabled/missing M04 leaves M08 publication successful and reports truthful capability.

Fakes may prove domain/application transitions, but CP02 requires a real disposable PostgreSQL migration,
role/grant, transaction/race and restart lane. Do not mark M01–M03 store completion from fake results.

## 6. Store verification and visibility

Run M01, M02 and M03 exact page/visibility contract suites. Inject failure after each external store commit
and before M04 checkpoint/receipt commit. Expected:

- existing page/store root is verified before retry;
- no duplicate curated row, chunk/vector, node/edge or membership;
- a failed required store keeps receipt non-completed and prior head current;
- after all stores verify, deterministic visibility commands converge and M04 head CASes once;
- head/token mismatch returns `NOT_READY`, never mixed current.

## 7. Lineage and source-reference scenarios

Use one Mongo entry and one Drive PDF claim/chunk.

Expected Mongo chain: catalog object → artifact → collection/`_id` source reference → sealed L2 checksum/
run → available L1 manifest. Page/line is `NOT_APPLICABLE`.

Expected Drive chain: claim/chunk → normalized element/evidence → citation/page/line or span when supplied
→ fileId and revision/modifiedTime availability → sealed L2 checksum/run → available L1 lineage.

Provider checksum/revision absent from the owner must be `NOT_PROVIDED`, not fabricated. A required broken
link blocks INDEXED/COMPLETED; an optional absent field returns `PARTIAL` with a named gap.

## 8. L4 and L5 boundary

```powershell
uv run pytest --no-cov -m contract tests/layer3/contract/metadata_lineage
uv run pytest --no-cov -m integration tests/layer5/integration
```

Expected:

- L4 current/pinned lineage reads are tenant/purpose-bound, bounded and cursor-stable;
- no raw payload, vector bytes, internal DB/Neo4j ID, secret or unrestricted PII is returned;
- L5 sees capability/lag/safe counts/errors and can submit authorized idempotent resync only;
- status/resync never becomes a business-data browser.

## 9. CP06 rebuild and E2E

```powershell
uv run pytest --no-cov -m e2e tests/layer3/e2e/checkpoints/test_cp06_lineage_rebuild.py
```

Run:

- Mongo COMPLETE and file PARTIAL→v2 journeys;
- Neo4j commit followed by M04 receipt failure/reconcile;
- replay/resync duplicate audit across all stores;
- full current lineage audit;
- guarded rebuild into a clean test target and compare heads/counts/roots/source refs;
- retention-gap preflight returning `REBUILD_NOT_POSSIBLE` with no current promotion.

## 10. Performance

```powershell
uv run pytest --no-cov -m performance tests/layer3/performance/metadata_lineage
```

Measure 21,170 Mongo references and 1,390 file references with fixed manifest/root. Record repetitions,
cold/warm, queue wait, L2 read, catalog, M01/M02/M03/Neo4j, verify and total durations plus resource use.
Compare to 15/10-minute targets. Report misses; do not change correctness gates to pass time budgets.

## 11. Evidence handoff

Store redacted reports under `integration/layer3/evidence/CP02/` and `CP06/`: capabilities, contracts,
migrations/roles, gates, race/recovery, counts/roots, source-lineage, security, performance, L5 and rebuild.

Update contract registry, checkpoints, module README and [traceability.md](traceability.md). Every PASS names
exact commit, environment, command, fixture and result. Skipped external lanes or fake-only evidence keep the
corresponding checkpoint BLOCKED.
