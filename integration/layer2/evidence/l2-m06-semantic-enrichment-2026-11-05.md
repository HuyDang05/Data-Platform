# L2-M06 semantic enrichment evidence

Execution date: 2026-11-06 (Asia/Saigon)  
Baseline commit: `2fd0fd202f44946cb2a4cd0dc6867306e5b13108`  
Migration head introduced: `l2m06_0001` after `l2w4_0001`

## Checkpoints

| Gate | Local result | Evidence |
| --- | --- | --- |
| CP-M06-C | PASS_LOCAL | additive M01/M04/M05/M08/M06 contract tests |
| CP-M06-D | PASS_LOCAL | canonicalization, selection, claims, temporal, confidence, budgets and recovery tests |
| CP-M06-A | PASS_LOCAL | strict mypy and architecture-safe application/ports/owner bridges |
| CP-M06-I | PASS_LOCAL | owned `m06_*` metadata, migration, CAS/idempotency, encrypted content and exact adapters |
| CP-M06-S | PASS_LOCAL | exact reader/registry/runtime facades, explicit tasks/composition and conditional registration |
| CP-M06-T | PASS_LOCAL | contract, architecture, unit, integration, security, performance and checkpoint suites; no skips/xfails |

Fixture roots are frozen in `integration/layer2/fixtures/semantic-enrichment-v1/corpus.json`.
Policy/context/profile roots in this local run are synthetic SHA-256 fixtures; no credential or real
provider result is claimed.

## Verified commands and results

- `.venv\Scripts\ruff.exe check src tests` — PASS.
- `.venv\Scripts\mypy.exe src tests` — PASS, 1,202 source files checked.
- Relevant contract/architecture/unit/integration/security/performance/checkpoint command from the
  feature quickstart — 95 passed, 0 skipped, 0 xfailed.
- Feature domain branch coverage command using `specs/011-l2-m06-semantic-enrichment/coverage.ini`
  — 23 passed, 89.96%, threshold 85% reached.
- A full repository diagnostic produced 886 passed, 3 pre-existing environment skips and 78.84%
  whole-repository coverage; the single migration-list regression found by that run was fixed and
  its foundation guard was rerun successfully. The repository-wide historical coverage deficit is
  not represented as an M06 pass.

## Verified commands and results

- `.venv\Scripts\ruff.exe check src tests` — PASS.
- `.venv\Scripts\mypy.exe src tests` — PASS, 1,202 source files checked.
- Relevant contract/architecture/unit/integration/security/performance/checkpoint command from the
  feature quickstart — 95 passed, 0 skipped, 0 xfailed.
- Feature domain branch coverage command using `specs/011-l2-m06-semantic-enrichment/coverage.ini`
  — 23 passed, 89.96%, threshold 85% reached.
- A full repository diagnostic produced 886 passed, 3 pre-existing environment skips and 78.84%
  whole-repository coverage; the single migration-list regression found by that run was fixed and
  its foundation guard was rerun successfully. The repository-wide historical coverage deficit is
  not represented as an M06 pass.

## External blockers

- `BLOCKED_CONFIGURATION`: real model endpoint, secret reference, model/tokenizer/prompt pins and
  approved calibration receipt are absent.
- Live PostgreSQL, object storage, broker, Atlas/Drive provider acceptance and M08 final publication
  are not established by local adapters.
- CP-L2-03 remains in progress and CP-L2-04 remains not started.
