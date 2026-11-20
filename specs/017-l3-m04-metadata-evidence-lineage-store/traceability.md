# Traceability: L3-M04 — Metadata, Evidence & Lineage Store

**Status**: PLAN COMPLETE; IMPLEMENTATION NOT STARTED; CP02/CP06 BLOCKED
**Baseline**: `46515535f97e282c22305f8c515850cb2c900a04`

Status legend: `PLANNED` defines a target; `BLOCKED` needs real dependency/evidence; `PASS` requires exact
commit/environment/command/result and must never be inferred from file presence.

## Entry gates

| Gate | Required evidence | Owner | Initial status |
| --- | --- | --- | --- |
| CP00 | disposable PostgreSQL roles/migration/pool and Neo4j capabilities | Platform/L3 | BLOCKED per registry |
| CP01 | M08 V2/cursor/event and L2 source/evidence producer-consumer contracts | L2 owners + M04 | PLANNED |
| CP02 | real M04 registry/checkpoint/receipt/head authority | L3-M04 | BLOCKED — absent |
| CP03–05 | real M01/M02/M03 verification/visibility | L3 owners | BLOCKED per checkpoints |
| CP06 | full lineage/L5/rebuild/E2E/performance | L3-M04 + consumers | BLOCKED |

## Functional requirements

| Requirement | Target code | Target tests/evidence | Initial status |
| --- | --- | --- | --- |
| FR001–006 / BR01 | manifest domain, M08 adapter, intake/reconcile | exact read, event aliases, duplicate/conflict/lifecycle | PLANNED · CP01 |
| FR007–009 / BR02 | job/checkpoint/lease/fence domain and repository | page-7 crash, stale fence, event/resync race | PLANNED |
| FR010–013 / BR03 | store adapters, verification, receipt | M01–M03 results, PARTIAL/332 omissions, missing link | BLOCKED by CP03–05 |
| FR014–017 / BR04 | visibility/head/membership | v1/v2 CAS, revoke, shared scope, lag token | PLANNED · stores BLOCKED |
| FR018–022 / BR05 | catalog/source/evidence/lineage | Mongo/Drive chains, missing/optional metadata, bounded read | PLANNED · CP06 |
| FR023–024 | authorization/composition/health | tenant/purpose negatives, no-config M08 independence | PLANNED |
| FR025–027 | audit/metrics/workers/runtime | leak scan, bounded page/retry/pool, component metrics | PLANNED |
| FR028 | resync/rebuild | retained rebuild equality and retention gap | BLOCKED · CP06 |

## Acceptance criteria

| AC | Minimum evidence | Initial status |
| --- | --- | --- |
| AC01 | duplicate one job; checksum conflict zero mutation/head | PLANNED |
| AC02 | page-7 readback/resume; stale fence rejected | PLANNED |
| AC03 | PARTIAL + 332 omissions → completed only for verified published entries | BLOCKED by real stores |
| AC04 | v2 current, late v1 unchanged, scope-local tombstone/history | PLANNED · store visibility BLOCKED |
| AC05 | PDF chain to Drive/L2/L1; required gap blocks completion | BLOCKED by source contracts |
| AC06 | Neo4j commit then M04 failure → zero duplicate | BLOCKED by CP05/real graph |
| AC07 | org/checksum/version/major fail closed, zero leak | PLANNED |
| AC08 | M08 succeeds without/degraded L3; resync converges | PLANNED |
| AC09 | event/resync concurrency one job and zero store duplicates | PLANNED · store lane BLOCKED |
| AC10 | rebuild equality; retention gap honest failure | BLOCKED by CP06 |
| AC11 | revoke/supersede eligibility/history correctness | PLANNED |
| AC12 | current/pin token prevents mixed snapshot | PLANNED · store lane BLOCKED |

## NFR and evidence

| NFR | Verification | Evidence target | Initial status |
| --- | --- | --- | --- |
| NFR01 integrity | producer roots/canonicalization and omission denominator | CP02/06 counts-roots | PLANNED |
| NFR02 idempotency | replay/race/resync across stores | CP02 recovery, CP06 E2E | BLOCKED by stores |
| NFR03 traceability | audit every current object/source level | CP06 source-lineage | BLOCKED |
| NFR04 recovery | failure matrix at every boundary | CP02/06 gates | PLANNED |
| NFR05 performance | real 21,170/1,390 fixtures with component timing | CP06 performance | BLOCKED |
| NFR06 bounded operation | page/cursor/pool/retry/deadline tests | CP02 gates | PLANNED |
| NFR07 honest availability | disabled/down/degraded and no fake PASS | capabilities/checkpoints | PLANNED |
| NFR08 safe observability | metrics fields plus secret/PII/raw leak scans | CP02/06 security | PLANNED |

## Contract coverage

| Boundary | Positive evidence | Negative/compatibility evidence | Initial status |
| --- | --- | --- | --- |
| M08→M04 | exact V2 + roots; cursor page/head | old V2, wrong org/version/checksum, alias/lost event | PLANNED |
| L2 M04/M05/M06→M04 | safe evidence/source metadata | consumer deny, provider absence, tenant/root mismatch | PLANNED |
| M07/M02→M04 | M02 verification/catalog roots | M04 cannot open M07 payload | PLANNED |
| M04→M01/M02/M03 | reference receipt, exact route, visibility | stale fence/head/root/receipt/lag | BLOCKED by M04 implementation |
| M04→L4 | head and lineage current/pin | tenant/purpose/bounds/cursor/missing/revoked | PLANNED |
| L5↔M04 | safe status/resync | unauthorized/body fields/duplicate command | PLANNED |

## Planned evidence directories

`integration/layer3/evidence/CP02/` and `CP06/` will hold redacted immutable reports. Placeholder files
are not evidence and cannot promote a checkpoint.
