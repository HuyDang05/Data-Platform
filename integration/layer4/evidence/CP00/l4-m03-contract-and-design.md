# L4-M03 CP00 contract and design evidence

**Recorded**: 2026-11-21
**Baseline HEAD**: `d6b22672ce6507909dcd849433b5f59c9a441020`
**Evidence class**: local DRAFT contract candidate
**Checkpoint status**: BLOCKED pending producer acceptance

## Contract hashes

- execution schema: `29d8edaa2b552878cf91d5a228bab53772f6c5de16b61a50238c839c631417a2`
- result schema: `47dec0ec0f3d891e2b00cc7fba139bccabc65c9c73b26fd28bfba6991a63e37f`

## Verification

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/contract/structured_retriever -q --no-cov
```

Result: `9 passed`; one managed-workspace pytest cache warning. No skip or xfail. Schema examples,
strict results, unknown major/field rejection and producer-gap guard are machine-verifiable.

Contracts remain DRAFT and runtime capability is disabled. M02 directive/projection, M08/L3
obligations, L3 PRE_LIMIT_PAGE/receipt/order, cursor ownership, include behavior, relation direction
and safe-error review remain blockers. This evidence marks no checkpoint PASS.
