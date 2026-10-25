# Layer 1 recovery and backup evidence — 2026-10-24

Evidence state: `READY_FOR_FINAL_COMMIT` on base
`9e6baf4ab6ab6e110485ee3bc9abd56a30ebb4b2`.

Official result: **PENDING_EXTERNAL**. This document separates deterministic automated coverage
from the development/test infrastructure rehearsal required by CP-L1-F. It does not claim a live
provider, failure-injection, backup or restore run. A local PostgreSQL/Redis/API/worker startup and
repeatable migration rehearsal was completed as described below.

| Recovery case | Automated evidence | Live result |
| --- | --- | --- |
| API restart and durable reload | persistence/restart tests and browser refresh journey PASS | PARTIAL — API was rebuilt/recreated against retained PostgreSQL and credential volumes and returned healthy; no live candidate was available to prove reload |
| Worker restart between Drive pages | durable Drive checkpoint save/resume tests PASS | PENDING — owner Drive dataset and worker required |
| Redelivery/idempotency | durable runtime, worker and publication replay tests PASS | PENDING — real broker redelivery not rehearsed |
| Transient provider failure | bounded retry/error-normalization tests PASS | PENDING — owner provider required |
| Queued/running cancellation | cancellation/no-candidate tests PASS | PENDING — running worker required |
| PostgreSQL outage | safe failure contracts/tests PASS | PENDING — recoverable test database required |
| Redis outage | health policy and durable-state separation tests PASS | PENDING — recoverable broker required |
| Stale candidate/version | optimistic conflict tests PASS | PENDING — live publication journey required |
| Reference expiry/revoke/disable | domain, publication and handoff tests PASS | PENDING — live handoff journey required |
| Frontend reconnect | desktop/narrow E2E refresh and polling assertions PASS | PARTIAL — frontend and recreated API both returned HTTP 200; no credentialed journey was active during restart |
| Artefact backup/restore | deterministic checksum/store round-trip tests PASS | PENDING — database backup/restore not executed |

## Environment observation

- Python 3.12.11; uv 0.12.7; Docker Engine 29.7.2; Docker Compose 5.5.1.
- Initial `doctor` observed Docker Desktop stopped; final `doctor` passed after startup.
- Local services: PostgreSQL 17.11, Redis 7.4.11, API and worker all healthy. `/health` reported
  database `up`, broker `up`, and migration `compatible`.
- The retained-volume migration rerun reported `applied=false` for both namespaces, proving the
  startup path is repeatable without recreating the database.
- Migration source heads: foundation `f000_0001`; Layer 1 `l1m03_0002`.
- No destructive operation, database outage, volume deletion, downgrade or restore was attempted.

## Decision

CP-L1-F remains **PENDING_EXTERNAL**. A project owner must use the currently running isolated
development stack to execute the credentialed and failure-injection matrix in
`docs/runbooks/layer1-live-acceptance.md`, attach redacted timestamps/IDs/checksums, and bind the
result to an exact candidate commit.
