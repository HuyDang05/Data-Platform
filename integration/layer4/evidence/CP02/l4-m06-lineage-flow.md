# L4-M06 CP02 lineage flow

**Status**: BLOCKED - no real cross-module CP02 claim.
**Baseline SHA**: `97f1409830dd8419acde56b6631a02ec7e8a22a2`

Local candidates cover PDF completeness, required/optional gaps, CURRENT/PINNED validation shapes, and disabled capability behavior. They do not provide the required real M03 hit -> M06 lineage -> M07 assertion/citation flow through M08 PRE/POST.

Remaining blockers: D-01 completed-receipt authority, D-02 PINNED transport, D-04 selector/max-edge/node hydration, D-05 typed resolver, D-07 locator hydration, and D-08 response revalidation.

Candidate command: `.venv\Scripts\python.exe -m pytest tests/layer4/integration/metadata_lineage_retriever/test_cp02_cp05_local_candidates.py -q --no-cov`.

Local verification on 2026-11-22: 73 focused M06 tests and all 344 Layer 4 tests passed; one sandbox cache warning. This does not change BLOCKED status.

Unlock evidence must add immutable implementation SHA, exact service versions, real Postgres dataset identity, commands/results, receipt/manifest pins, M08 policy identity, and revoke/head-race output.
