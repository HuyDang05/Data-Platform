# L4-M07 CP00 contract and design evidence

**Status**: DRAFT schemas verified; producer acceptance BLOCKED
**Candidate SHA**: `7f9385f698d9cd7f9002d3ef952c309006b8fe61` with dirty M07 worktree
**Environment**: Windows, Python 3.12.11, Pydantic 2.13.5, jsonschema 4.25.1

## Local evidence

- Request schema SHA-256: `f9220fde5615256a62e950d0e7c41d4447666f72c68856d52260d0a30b21422e`.
- Context schema SHA-256: `009b95ff1a024359da23a73c9c6041aa28fe2961f1002d3418e4b3c7ef8aa2c9`.
- `scripts/verify_contracts.py --json`: `status=passed`, `schema_count=70`.
- Focused M07 contract/unit/security/architecture/integration/performance suite: 33 passed.
- M07 branch coverage: 89.32%, exceeding the module-local 85% threshold.
- Layer 4 regression: 377 passed.

## Compatibility state

D-01 is implemented as a strict M04 fusion-proof check with no M07 fusion algorithm. D-02 through
D-08 remain open exactly as recorded in the dependency ledger. The current tests use public-shaped
deterministic fixtures; they do not demonstrate producer acceptance, real stores, or M08 POST.

CP00 remains BLOCKED until M01/M08 and M03-M06 owners accept the exact V1 request/result semantics.
