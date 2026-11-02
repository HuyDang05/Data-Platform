# Layer 2 Wave 1 data-correctness evidence — 2026-11-02

## Build and environment

- Baseline and working HEAD: `9745318f93cff5d4c9722cce29e0e97607ddc57c`.
- Working tree: intentionally uncommitted; no push was performed.
- Platform: Windows, PowerShell, Python 3.12.11.
- Layer 2 migration head introduced by this change: `l2w1_0001` (down revision
  `l2r_0001`). The supported-head matrix now includes `l2w1_0001`.
- Verification in this document uses deterministic in-memory/local fixtures. It does not claim a
  live MongoDB/PostgreSQL/Redis restart drill.

## Acceptance evidence

| Scenario | Expected | Actual | Evidence | Status |
|---|---|---|---|---|
| M02 terminal root | M01 receives one immutable collection artifact, never the last page | `RAW_ENVELOPE_COLLECTION` is sealed only after contiguous committed pages and aggregate verification | `test_terminal_collection_count_matrix`; terminalizer/repository tests | PASS |
| M02 count matrix | Correct roots for 0, 1, 500, 501, 1000, 1001 and multi-thousand records | Deterministic roots and exact counts for 0/1/500/501/1000/1001/2500 | `tests/layer2/unit/database_api_mcp_ingestion/test_ingest_next_batch.py` | PASS |
| M02 → M04 count invariant | M04 consumes and normalizes every record | Actual executor path produced page counts `500+1` and `500+500+1`; totals 501 and 1001 | `tests/layer2/unit/test_runtime_executors_wave1.py` | PASS |
| M01 failure propagation | Failed upstream makes all required successors terminal and the run fails | Fixed-point propagation stores `BLOCKED`, safe reason and upstream step ID; run becomes `FAILED` | `test_upstream_failure_blocks_transitive_successors_and_fails_run` | PASS |
| Lease/deadline recovery | Expired work retries or exhausts; deadline terminates remaining work | Recovery command and recurring scheduler task cover leases, dispatch/deadline and pending delivery | Layer 2 processing workflow tests and dev-shell tests | PASS (deterministic) |
| Scheduler role | Local runtime starts API, worker, scheduler and frontend as distinct processes | `scripts/dev_management.py` launches Celery Beat as the fifth managed process | dev-management tests; dry-run inspection | PASS (process contract) |
| M03 resume | Continue from latest compatible committed unit without duplicate elements | Ordered unit receipts and primary/secondary cursor reconstruct committed content; sealed raw bytes are reused without another range download; sealed replay returns the same artifact | M03 recovery/unit/parser suites | PASS (deterministic) |
| PDF continuation | No loss/duplication when a unit ends inside a page | Secondary block cursor resumes the same page; bounded byte checks reject a single oversize element | PDF continuation tests | PASS |
| DOCX continuation | No loss/duplication when a unit ends inside a table | Flattened-cell cursor, stable table parent ID and global ordinals survive unit boundaries | DOCX continuation tests | PASS |
| Complete-only visibility | Downstream cannot resolve partial roots/batches | M02 resolver requires sealed root and complete pages; M04 pages appear only after batch seal | resolver/content visibility tests | PASS |
| Management observation | `BLOCKED` and safe dependency cause are visible | Backend projection and minimal UI state/labels updated | Layer 5 API tests; frontend tests/build | PASS |

## Exact verification commands and results

| Command | Result |
|---|---|
| `.venv\Scripts\pytest.exe tests/layer2 tests/layer5/integration/test_layer2_management_api.py --basetemp=.tmp/wave1-layer2-final3 --no-cov -q` | `295 passed, 3 skipped` |
| `.venv\Scripts\pytest.exe tests/layer2/unit/test_runtime_executors_wave1.py --basetemp=.tmp/wave1-runtime-counts --no-cov -q` | `2 passed`; actual M04 counts 501 and 1001 |
| `.venv\Scripts\mypy.exe tests/layer2/unit/test_runtime_executors_wave1.py src/data_platform/layer2/database_api_mcp_ingestion src/data_platform/layer2/document_extraction src/data_platform/layer2/processing_workflow src/data_platform/layer2/runtime_executors.py` | Success, 194 source files |
| Ruff over every changed/untracked Wave 1 Python file | All checks passed |
| `.venv\Scripts\python.exe scripts/verify_contracts.py` | Contract verification passed |
| `npm test -- --run` in `frontend/management-web-app` | 13 files, 39 tests passed |
| `npm run lint` and `npm run build` in `frontend/management-web-app` | Passed; build emitted only the existing Rollup chunk-size warning |
| Full `.venv\Scripts\pytest.exe --basetemp=.tmp/wave1-full-final -q` | All tests passed: `795 passed, 3 skipped`; command exit was non-zero only because repository-wide coverage was `81.35%`, below configured `85%` |

Repository-wide ruff also reports 16 pre-existing findings in files outside the Wave 1 diff.
Repository-wide mypy reports the pre-existing explicit-export error for
`ReadResolutionPage` in `bootstrap.py`. The changed Wave 1 scope passes both checks.

## Contracts and migration

- New v1 contracts owned by M02 and consumed by M04:
  `RawEnvelopeCollectionReferenceV1`, `RawEnvelopeCollectionResolveRequestV1`,
  `RawEnvelopeCollectionPageRequestV1`, and `RawEnvelopeCollectionPageV1`.
- Existing `RawEnvelopeBatchReferenceV1` retains its single-page meaning. Legacy single-batch
  resolution fails closed unless the session is provably a terminal one-page result.
- Schemas and examples are generated and verified; maturity was not promoted.
- `l2w1_0001` adds collection roots, ordered root-page membership, M01 blocked-reason/upstream
  metadata, and the M03 session-sequence index without rewriting an applied migration.

## Recovery and fixture scope

The deterministic suites cover lease expiry with attempts remaining/exhausted, repeated recovery,
deadline termination, stale/duplicate statuses, transitive blocking, M03 unit replay, incompatible
cursor/binding failures, and PDF/DOCX continuation. M02 fixtures contain 0, 1, 500, 501, 1000,
1001 and 2500 records. The actual M04 traversal fixture contains 501 and 1001 records and verifies
every output page and total count.

Not proven in this environment: a live-provider MongoDB fixture, PostgreSQL migration against a
long-lived production-like database, Redis/Celery worker kill-and-restart, concurrent Beat leaders,
or an end-to-end process restart using external services. Those require the service credentials and
operator-controlled runtime. The deterministic state-machine, repository, contract, parser and UI
evidence above is the evidence claimed here.
