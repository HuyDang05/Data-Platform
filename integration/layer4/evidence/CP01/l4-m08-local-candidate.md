# L4-M08 CP01 local PRE/POST candidate

**Recorded**: 2026-11-22
**Source baseline**: `3604c9ce2c06f9080cc151a811e6aa103a2dd54e`
**Classification**: `LOCAL_CANDIDATE`
**Result**: local candidate PASS; no production promotion

## Demonstrated locally

- Cross-organization requests are concealed before a policy/store path is produced.
- Policy grants and client filters intersect without widening.
- Missing/wrong-stage producer capability blocks dispatch.
- Malformed or cross-tenant hits are denied before M07.
- POST is copy-on-write and applies explicit RFC 6901 mask/drop actions.
- Removing required support downgrades the result to `INSUFFICIENT`.
- Changed authority requests at most one whole retry; revoke/unverifiable authority denies.
- Safe audit allowlisting removes raw query/token/DSN-like fields.
- The 5,000-action bounded POST fixture completes within the local performance budget.

## Commands and results

- Focused M08 tests with isolated coverage: 28 passed; 89.61% branch coverage.
- M08 plus M07 regression selection: 56 passed.
- Full `tests/layer4`: 405 passed.
- Ruff and M08 strict mypy: PASS.

## Limits

The policy source is the immutable PoC catalog. M04/M05 mandatory producer filter gaps deliberately
return `L4-FILTER-UNSUPPORTED`. No real Layer 5 authority, four-store run, revoke race,
REST/internal/MCP parity run or same-SHA release environment was available. Therefore CP02-CP06
remain BLOCKED and M08 remains disabled by default.
