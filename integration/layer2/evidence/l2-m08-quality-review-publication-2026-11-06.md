# L2-M08 quality, review and publication evidence — 2026-11-06

## Evidence classification

- Scope: local deterministic implementation and production-like encrypted-receipt contract.
- Baseline commit: `4c5a66bc0a59fcf9e54faf3f2a8ed9906358da4b` plus the uncommitted M07/M08 working tree.
- Runtime: Windows, Python 3.12.11, locked dependencies synchronized with `uv sync --frozen`.
- Fixtures: synthetic `org-a`/`org-b`; no business payload, provider credential or live Layer 3.
- Promotion: this evidence does not claim a production PostgreSQL race, live broker/object store,
  Layer 3 acceptance, full load/chaos/SLO evidence or CP-L2-04 PASS.

## Implemented boundaries

- Strict M08 V1 quality/review/manifest/event contracts, owner-review V2 and publication V3.
- Framework-free QUALITY-1 scoring, QR-001..016 registry, review/lease/effect/wait-set/rework,
  deterministic manifest, exact receipt, lifecycle, revocation and retention policies.
- Application commands/queries, owner/workflow/publication ports and adapters, M08-owned metadata
  and forward-only migration after `l2m07_0001`.
- Trusted management V2 surface. Browser identity headers are ignored; middleware must install a
  verified principal. Cross-tenant access returns 404 and accepted commands return 202.
- Production-like V3 receipt completion requires a decrypted-plaintext reader and verifies SHA-256,
  byte size, tenant, publication key, manifest identity/checksum and duplicate identity.

## Executed commands and results

| Command | Result |
| --- | --- |
| Focused Ruff over M08, owner bridges and M08 tests | PASS |
| Focused strict mypy over 142 M08/shared source and test files | PASS — no issues |
| Focused M08 pytest command from contract through API/E2E | PASS — 56 tests |
| Architecture plus V3 publication verification | PASS — 20 tests |
| `uv sync --frozen` | PASS |
| `scripts/dev.py verify` | BLOCKED before test execution by 8 unrelated/pre-existing format findings and two adjacent M07 formatting findings; the two M08-touched findings were formatted |

The focused suite had no skip or xfail. Warnings were limited to Starlette/httpx deprecations and a
Windows pytest-cache permission warning; neither changes test results.

## Checkpoint assessment

| Gate | Result | Evidence limit |
| --- | --- | --- |
| CP-M08-C | LOCAL PASS | strict Pydantic/schema/OpenAPI and owner-consumer fixtures |
| CP-M08-D | LOCAL PASS | pure deterministic unit suite |
| CP-M08-A | LOCAL PASS | command/query and exact-binding tests |
| CP-M08-I | LOCAL PARTIAL | metadata/migration and deterministic recovery pass; real PostgreSQL/broker absent |
| CP-M08-S | LOCAL PASS | trusted-principal and tenant-isolation API tests |
| CP-M08-T | LOCAL PARTIAL | 56 focused tests pass; full repository/coverage/load gates not complete |
| CP-L2-04 | IN PROGRESS | candidate journey passes locally; no automatic promotion |

## Open blockers

Real PostgreSQL competing transactions and fresh/current upgrades, live encrypted object storage,
broker crash recovery, 1→4 worker scaling, 100-concurrent status SLO, full chaos/load, and an actual
Layer 3 consumer remain external gates. The project-wide verify gate also remains blocked by
formatting outside the M08-owned change set and therefore is not recorded as PASS.
