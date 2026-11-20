# Traceability: L3-M03 — Knowledge Graph Store

**Status**: IMPLEMENTATION IN PROGRESS; LOCAL CONTRACT/DOMAIN GATES PASS; CP05 BLOCKED
**Baseline**: `c164d43ba80330c2d154b4c8c9a586cf8d387c99`
**Checkpoint**: L3-CP05 · planned 2026-11-20

Status legend:

- **PLANNED**: target artifact/test/evidence is defined but no implementation claim exists.
- **BLOCKED**: depends on real Neo4j, M04 authority or another checkpoint.
- **PASS** may be written only after exact commit/environment/command/result evidence exists.

## Entry gates

| Gate | Required evidence | Owner | Initial status |
| --- | --- | --- | --- |
| CP00 | Aura connectivity, versions, constraints/indexes, quota and secret-safe probe | Platform/L3 | BLOCKED |
| CP01 | M05/M06 L3-M03 exact accepted-only producer/consumer contracts | L2 owners + M03 | LOCAL PASS · DRAFT pending owner acceptance |
| CP02 | M04 route/reference/checkpoint/receipt/head authority | L3-M04 | BLOCKED — module absent |
| CP03 | M01 preceding stable projections/evidence | L3-M01 | BLOCKED per checkpoint register |
| CP05 | M03 graph/store/read/security/recovery/performance | L3-M03 | BLOCKED |

## Functional requirements

| Requirement | Target code | Target tests | Initial status |
| --- | --- | --- | --- |
| BR01 stable/typed | `domain/identities.py`, `relations.py`, M05 adapter | unit identity/relation; CP05 two paths | PLANNED |
| BR02 idempotent/current | `integrity.py`, `membership.py`, write/visibility apps | replay, page receipt, CAS/race | PLANNED · M04 BLOCKED |
| BR03 accepted semantic | `mappings.py`, M06 adapter | accepted-only, successor, unknown mapping | PLANNED |
| BR04 exact route | M04 authority port, worker | route/group/producer/ref negatives | PLANNED · M04 BLOCKED |
| BR05 allowlist/direction | `relations.py`, fixed queries | all four nodes/six relations, reverse rejection | PLANNED |
| BR06 checksum immutable | `integrity.py`, graph repository | same checksum replay/different checksum conflict | PLANNED |
| BR07 M05/M06 dedupe | `mappings.py`, materialize app | exact upstream relation one-lineage count/root | PLANNED |
| BR08 membership tombstone | membership domain/application | v1/v2, other scope, revoke/history | PLANNED · M04 BLOCKED |
| BR09 recovery | page transaction/reconcile/worker | mid-page rollback, unknown commit, resume | PLANNED |
| BR10 bounded read | query domain/read applications | depth/limit/deadline/cursor/snapshot | PLANNED |
| BR11 safe content | public projection, adapters, audit | leak scans, internal-ID/PII/protected negatives | PLANNED |
| BR12 capability independence | composition/settings/health | disabled/waiting/down; M08 independence | PLANNED |

## Acceptance criteria

| AC | Minimum evidence | Initial status |
| --- | --- | --- |
| AC01 | Two required paths, true directions, zero duplicate stable IDs | BLOCKED by real graph |
| AC02 | Crash-after-commit replay, counts/root equality, zero duplicates | PLANNED |
| AC03 | Rejected/pending absent; accepted n+1 evidence; mapping fail-closed | PLANNED |
| AC04 | Missing/wrong endpoint/type/direction rejected; no dangling edge | PLANNED |
| AC05 | Reverse traversal preserves stored direction | BLOCKED by real graph |
| AC06 | v2 wins, late v1 rejected, scope-local tombstone/history | PLANNED · M04 BLOCKED |
| AC07 | M05 relation + M06 upstream claim produces one logical lineage | PLANNED |
| AC08 | Unknown mapping/major creates zero object and no current change | PLANNED |
| AC09 | Mid-page failure/reconcile equals uninterrupted root/count | PLANNED |
| AC10 | Checksum/evidence conflict preserves original/current | PLANNED |
| AC11 | NOT_CONFIGURED/GRAPH_UNAVAILABLE retry semantics; M08 independent | PLANNED |
| AC12 | Current/pinned deterministic bounded response; revoked absent | PLANNED · M04 BLOCKED |
| AC13 | Same stable ID across tenants yields zero cross-tenant path | PLANNED |
| AC14 | CAS-ahead returns visibility lag, never mixed/old current | PLANNED · M04 BLOCKED |

## NFR and evidence

| NFR | Verification | Evidence target | Initial status |
| --- | --- | --- | --- |
| NFR01 idempotency | full replay and crash/resume roots/counts | `counts-and-roots.md` | PLANNED |
| NFR02 path p95 | real depth 1–3 cold/warm benchmark | `performance.md` | BLOCKED |
| NFR03 lineage 100% | current object audit against M04 refs | `counts-and-roots.md`, `metadata-authority.md` | BLOCKED |
| NFR04 security | tenant/revoke/unreceipted/injection/leak suite | `security.md` | PLANNED · real target BLOCKED |
| NFR05 bounded operation | page/query/deadline/property-list tests | `gates.md` | PLANNED |
| NFR06 recoverability | transaction-boundary fault matrix | `gates.md` | PLANNED |
| NFR07 honest capability | disabled/waiting/down and checkpoint semantics | `capabilities.md`, registry | PLANNED |

## Contract coverage

| Boundary | Positive evidence | Negative/compatibility evidence | Initial status |
| --- | --- | --- | --- |
| M05→M03 | exact batch/page/snapshot/relation + endpoint map | tenant/root/version/consumer/endpoint completeness | LOCAL CONTRACT PASS · DRAFT |
| M06→M03 | accepted-only refs and exact bodies | ALL/rejected/pending/protected payload/unknown mapping | LOCAL CONTRACT PASS · DRAFT |
| M04→M03 | route/ref/checkpoint/receipt/head/visibility | absent/stale/lower/mismatch/lag | BLOCKED |
| M03→Layer 4 | current/pinned neighbors/path | bounds, tenant, revoked, internal IDs, arbitrary Cypher | PLANNED |
| Neo4j adapter | migrations, constraints, MERGE, read templates | capability gap, transient/nonretryable, unknown commit | BLOCKED |

## Planned evidence directory

`integration/layer3/evidence/CP05/` will contain capabilities, contracts, gates,
counts/roots, two paths, security, performance and metadata-authority reports. Creating
placeholder files is not evidence and must not promote any status.
