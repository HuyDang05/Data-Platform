# L4-M06 CP00 contract pre-gate

**Status**: PRE-GATE ONLY - CP00 is not promoted.
**Baseline SHA**: `97f1409830dd8419acde56b6631a02ec7e8a22a2`
**Environment**: local Windows/Python 3.12.11 project virtual environment

| Operation | Owner -> consumer | DRAFT contract | Policy/capability gate | Unlock blocker |
|---|---|---|---|---|
| Resolve CURRENT | L3-M04 -> M06/M01 | snapshot authority V1 | M08 PRE, completed receipt, exact tokens | D-01 |
| Verify PINNED | L3-M04/M08 -> M06/M01 | snapshot authority V1 | historical reason and permission, no CURRENT fallback | D-02 |
| Read catalog | L3-M04 -> M06 | execution/result V1 | every mandatory filter before read/count/limit | D-03, D-09 |
| Trace lineage/reference | L3-M04/upstream -> M06/M07 | execution/result V1 | selector, typed identity, nodes, edges, locator | D-04..D-07 |
| Revalidate | L3-M04/M08 -> M06/M01 | snapshot authority V1 | exact prior binding and policy checksum | D-08 |

Local schema/example and Python parity tests are machine-verifiable consumer evidence only. All four contracts remain DRAFT and non-published. The disabled composition is not producer acceptance.

Verification command: `.venv\Scripts\python.exe -m pytest tests/layer4/contract/metadata_lineage_retriever -q --no-cov`.

Local result on 2026-11-22: 7 contract tests passed; 73 focused M06 tests and 344 total Layer 4 tests passed; focused M06 coverage was 90%; Ruff, mypy, and the 70-schema repository contract verifier passed. These are consumer/local pre-gates only because the implementation is uncommitted and producer contracts remain DRAFT.
