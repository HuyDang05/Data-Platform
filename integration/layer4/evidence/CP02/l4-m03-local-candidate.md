# L4-M03 local candidate evidence

**Recorded**: 2026-11-21 (Asia/Saigon)
**Baseline SHA**: `d6b22672ce6507909dcd849433b5f59c9a441020`
**State**: partial local candidate PASS; real integration BLOCKED
**Worktree**: dirty, including pre-existing/untracked Layer 4 specification and implementation work.

## Enabled lane result

Command:

```text
.venv\Scripts\python.exe -m pytest tests/layer4/contract/structured_retriever
tests/layer4/unit/structured_retriever tests/layer4/security/structured_retriever
tests/layer4/architecture/structured_retriever tests/layer4/integration/structured_retriever
tests/layer4/performance/structured_retriever/test_mapper_latency.py -q --no-cov
```

Result: **80 passed**, zero skipped, one non-test warning. Pytest could not write
`.tmp/pytest-cache` (`WinError 5`); execution itself passed. Targeted mypy returned
`Success: no issues found in 20 source files`.

This is not the final T044 local candidate because the full AC01-AC18 local fixture/security matrix
is still incomplete. It is not real-serving evidence. T040-T043 have deliberately not been created
as skip/xfail placeholders.

## Remaining real blockers

- M02 does not publish the tagged six-family directive or retain the accepted projection binding.
- M08 obligation/filter projection is not accepted as lossless by the producer owner.
- L3-M01 does not prove field/classification/row/source filtering before limit/page and does not echo
  every receipt/projection value required for atomic validation.
- No isolated PostgreSQL target, >501 fixture, denied-first fixture, or M04 receipt/head target exists.
- Cursor remains disabled because policy/principal/purpose/filter binding is not producer-owned.

Therefore CP02 and CP06 remain **BLOCKED**.
