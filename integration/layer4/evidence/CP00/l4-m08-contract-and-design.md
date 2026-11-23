# L4-M08 CP00 contract and design evidence

**Recorded**: 2026-11-22
**Source baseline**: `3604c9ce2c06f9080cc151a811e6aa103a2dd54e`
**Classification**: `LOCAL_CANDIDATE`
**Checkpoint status**: `BLOCKED (DRAFT schemas verified)`

## Candidate artifacts

- Four strict JSON Schema 2020-12 contracts and frozen Pydantic V1 DTOs.
- Framework-free domain, ports/use cases, adapters and disabled-by-default composition root.
- M07 handoff requires a concrete consumer; the prior boolean acceptance bypass is removed.

Schema hashes are recorded in `integration/layer4/contract-registry.md`.

## Verification results

- Schema syntax/example validation: PASS (4 schemas; policy example valid).
- Ruff on M08, M07 handoff and focused tests: PASS.
- mypy strict on 43 M08 source files: PASS.
- M08 focused tests: PASS, 28 tests.
- M08 branch coverage: PASS, 89.61% against 85% threshold.
- Entire Layer 4 regression: PASS, 405 tests.

The pytest cache emitted a sandbox permission warning for `.tmp/pytest-cache`; test execution and
exit status were unaffected.

## Remaining acceptance

CP00 remains BLOCKED until the policy owner and M01-M07 owners review/accept the DRAFT handoffs.
This evidence does not publish V1 and does not prove a production policy authority or real producer
filtering capability.
