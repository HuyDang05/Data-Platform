# Implementation Plan: L3-M03 — Knowledge Graph Store

**Branch**: `016-l3-m03-knowledge-graph` | **Date**: 2026-11-20 |
**Spec**: [spec.md](spec.md) | **Checkpoint**: L3-CP05

## Summary

Create one module-first `layer3.knowledge_graph` package that consumes exact M04-issued
routes, reads M05/M06 only through versioned public contracts, materializes immutable graph
identities/versions/memberships into Neo4j AuraDB Free, and exposes strict V1 write,
visibility and bounded read ports.

The design uses deterministic graph keys and one managed transaction per bounded page.
M04 acknowledgment happens only after commit plus root/count verification. Current
visibility is a graph-local CAS projection commanded by M04 with a completed receipt; every
CURRENT read must match the exact M04 token and graph membership or return
`VISIBILITY_LAG`. Layer 4 receives fixed `NEIGHBORS`/`PATH` query families, never
arbitrary Cypher.

MVP graph types are the four M05 entity types and six M05 relation types. Document,
Claim, Topic and Policy remain disabled until an exact owner/mapping contract exists.

## Constitution check

- [x] **One owner**: all graph state, ports, adapters, worker and evidence belong to
  L3-M03; top-level materialization/composition remain orchestration, not a fifth module.
- [x] **Contract first**: strict JSON Schema V1 artifacts and M05/M06 additive consumer
  deltas precede implementation; all remain DRAFT until owner acceptance.
- [x] **Framework-free domain**: domain code contains only standard-library values and
  rules; Pydantic, Neo4j driver, Celery and configuration stay outside domain.
- [x] **Public boundaries**: M03 imports only `layer2.entity_resolution.public.*`,
  `layer2.semantic_enrichment.public.*` and future M04 public/consumer ports; no private
  repository, ORM or cross-schema access.
- [x] **Owned persistence**: Neo4j graph objects, constraint/migration ledger, page receipts
  and projection state are M03-owned; no reuse of M01/M02 PostgreSQL schemas.
- [x] **Safe operation**: credentials are secret references; all identities are
  tenant-bound; retries/deadlines are bounded; audit metadata is sanitized; real Aura data
  is never dropped for reset.
- [x] **Evidence before claims**: fake/local lanes prove logic only. CP05 remains BLOCKED
  until CP00/01/02/03 entry gates, real Neo4j integration, immutable commit, paths,
  count/root, security and performance evidence exist.

### Post-design re-evaluation

PASS. No constitutional exception is required. The M05 endpoint-binding uncertainty has a
fail-closed design: first prove complete same-batch endpoint snapshots; if that invariant is
false, introduce a versioned endpoint-binding contract before edge materialization. M04
absence remains an explicit runtime blocker rather than a fabricated local authority.

## Technical context

**Language/runtime**: Python 3.12.11; Pydantic 2.13.5 for public DTOs; Celery 5.6.3/Redis
6.4.0 for bounded worker execution; pytest 9.1.1, ruff 0.16.6 and mypy 2.3.1 gates.

**New dependency**: official `neo4j==6.4.1` Python driver, pinned in
`pyproject.toml`/`uv.lock`. It supports Python 3.12 and the documented 6.x server
compatibility range; CP00 still verifies the actual Aura server. The driver is shared per
process; sessions are per operation and never shared across threads.

**Storage/migration namespace**: Neo4j database owned only by L3-M03. Use a versioned,
idempotent constraint/index migration catalog under `migrations/layer3/graph/` and an
M03-owned migration-ledger node. Physical syntax is locked only after CP00 probe.

**External systems**:

- Neo4j AuraDB Free over the official Bolt driver.
- L2-M05 `EntityResolutionBatchReaderV2` with additive `L3-M03` consumer.
- L2-M06 `SemanticBatchReaderV1` with additive `L3-M03`, mandatory
  `ACCEPTED_ONLY`.
- Future L3-M04 public authority for route, references, checkpoint, completed receipt and
  current head. M08 remains M04-only.

**Capacity gate**: CP00 records the actual Aura tier limits and verifies the acceptance
fixture fits. Current official Free-tier documentation lists 200,000 nodes, 400,000
relationships and 1 GB; these are probe inputs, not production guarantees.

**Performance/operation budgets**:

- write page: 1–500 graph items, one managed transaction, bounded deadline;
- query: `max_depth` 1–3, `limit` 1–100, deterministic ordering/cursor;
- graph path depth≤3 target p95≤500 ms on real graph, cold/warm reported separately;
- exact replay creates zero duplicates; 100% current objects have required lineage;
- driver retries transient failures only inside the project attempt/deadline/jitter budget.

**Compatibility strategy**:

- M05 V2 and M06 V1 widen only the consumer allowlist and preserve current consumers.
- M05 endpoint fields may be additive only when old semantics/root remain unchanged and
  M03 fails closed if absent; otherwise create V3 with dual-consumer tests.
- New M03 V1 contracts reject unknown fields/major versions. Optional metadata may be
  additive only when identity, canonical root, authorization and visibility semantics do
  not change; otherwise create V2.
- M01 has no required MVP delta. Document remains disabled.

## Key technical decisions

1. **Graph identity**: unique stable entity key `(organization_id, stable_id)`;
   immutable version identity binds snapshot/artifact/checksum; relation identity binds
   org, owner relation ID, version/checksum, type and typed endpoints.
2. **Persistence shape**: stable entities, entity versions, relation versions,
   `ManifestRef`, object memberships, page receipts, artifact verification,
   visibility-command receipts and one current-scope projection.
3. **Write algorithm**: validate complete endpoint map and immutable conflicts; `MATCH`
   constrained endpoints, then `MERGE` directed relation. Never put nullable values in
   MERGE identity.
4. **Constraint fallback**: probe composite node/relationship uniqueness. If relation
   uniqueness is unavailable, use bound endpoints + deterministic relation ID + readback
   verification; relation-identity node is the last fallback.
5. **Transactions**: one idempotent managed write transaction per page; callback has no
   external side effects. Unknown outcome is reconciled by page receipt/root before retry.
6. **Semantic projection**: M06 refs must originate from the accepted-only page; body
   revalidates tenant/id/version/checksum/disposition/full evidence. Never call protected
   payload readers. `upstream_relation` is the dedupe key.
7. **Visibility**: graph-local CAS validates M04 completed receipt, previous head and
   projection version; late v1 fails CAS; tombstone changes membership only.
8. **Reads**: static parameterized query templates selected from closed node/relation
   enums, depth 1–3 compiled from validated values, predicates on every node/edge endpoint,
   explicit `ORDER BY` before limit/cursor.
9. **Capability**: disabled → `NOT_CONFIGURED`; enabled without M04 →
   `WAITING_FOR_L3_M04`; transient database failure → `GRAPH_UNAVAILABLE`.

## Concrete structure

```text
src/data_platform/layer3/knowledge_graph/
├── __init__.py
├── README.md
├── composition.py
├── domain/
│   ├── errors.py
│   ├── identities.py
│   ├── integrity.py
│   ├── mappings.py
│   ├── membership.py
│   ├── queries.py
│   └── relations.py
├── application/
│   ├── apply_visibility.py
│   ├── authorization.py
│   ├── materialize_page.py
│   ├── read_neighbors.py
│   ├── read_path.py
│   └── reconcile_artifact.py
├── ports/
│   ├── audit.py
│   ├── graph.py
│   ├── materialization_readers.py
│   └── metadata_authority.py
├── public/v1/
│   ├── common.py
│   ├── read.py
│   ├── visibility.py
│   └── write.py
├── infrastructure/
│   ├── adapters/{m04_metadata.py,m05_entities.py,m06_semantics.py}
│   ├── audit.py
│   └── neo4j/{capabilities.py,driver.py,migrations.py,queries.py,repositories.py}
└── workers/{registration.py,tasks.py}

migrations/layer3/graph/{manifest.json,versions/}
tests/layer3/{architecture,contract,unit,integration,security,performance}/knowledge_graph/
tests/layer3/e2e/checkpoints/test_cp05_knowledge_graph.py
specs/016-l3-m03-knowledge-graph/
integration/layer3/evidence/CP05/
```

Top-level changes are additive in `layer3/materialization.py`,
`layer3/composition.py`, `layer3/workers/tasks.py`, foundation settings/health,
dependency lock, architecture checker, contract registry and checkpoint status.

## Design artifacts

- [research.md](research.md): decisions, official-source findings and rejected alternatives.
- [data-model.md](data-model.md): graph objects, keys, relationships, roots and transitions.
- [contracts/](contracts/): strict DRAFT V1 write/read/visibility/materialization/mapping schemas.
- [quickstart.md](quickstart.md): reproducible contract, local, real Neo4j and CP05 validation.
- [traceability.md](traceability.md): BR/AC/NFR → target code/tests/evidence with initial BLOCKED status.

## Delivery sequence

1. Pin driver and run CP00 capability probe without mutating non-disposable data.
2. Land M05/M06 additive consumer deltas and producer/consumer tests.
3. Land strict M03 V1 contracts/examples and registry entries.
4. Implement framework-free identities, relation allowlist, mappings, roots and membership CAS.
5. Implement application use cases and consumer ports over M04/M05/M06.
6. Implement fake graph repository for deterministic unit/failure lanes.
7. Implement Neo4j constraints/migration ledger, repository, fixed queries and capability probe.
8. Add composition, guarded worker dispatch, settings/health and architecture rules.
9. Run contract/unit/architecture/security and fake integration gates.
10. With approved secrets and disposable/real target, run migrations, integration, E2E paths,
    replay/race/security/performance and record CP05 evidence.

## Risks and rollback

- **M04 absent**: composition remains `WAITING_FOR_L3_M04`; no fabricated receipt/head.
- **Endpoint contract incomplete**: block edges until same-batch endpoint completeness is
  proven or a V3 endpoint-binding contract is accepted.
- **Aura capability/limit mismatch**: keep feature disabled; use documented constraint
  fallback only if integrity remains provable; record CP05 BLOCKED.
- **Unknown transaction outcome**: read page receipt/root before retry; never acknowledge M04
  based only on a client exception.
- **Visibility lag**: return `NOT_READY/VISIBILITY_LAG`; never fall back to mixed/old current.
- **Bad semantic mapping**: mapping is versioned and disabled by default; M05 graph remains
  usable while conditional M06 types stay excluded.
- **Aura inactivity**: preflight/resume before integration/demo; rebuild from exact L2
  manifests. Never treat Aura Free as sole durable source.
- **Rollback**: disable M03 capability/worker/read surface; issue forward compensating
  migration or visibility revoke. Never drop real graph/history or run destructive downgrade.
- **Dependency rollback**: remove the driver only after feature wiring is disabled and no
  import path requires it; retain contracts/evidence for audit.
