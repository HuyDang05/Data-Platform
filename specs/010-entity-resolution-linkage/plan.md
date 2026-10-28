# Implementation Plan: L2-M05 — Entity Resolution & Record Linkage

**Branch**: `010-entity-resolution-linkage` | **Date**: 2026-10-28 | **Spec**: [spec.md](spec.md)

## Summary

Build L2-M05 as the sole owner of deterministic candidate generation, feature calculation, conflict
gating, link decisions and versioned canonical entity snapshots for complete M04 normalized output.
M05 resolves generic M01 artifacts through an additive owner-public M04 resolver, freezes an
immutable work manifest, creates bounded candidates through ordered versioned blocks, calculates
fixed-point features/scores, applies conflict and minimum-evidence gates, and seals complete
decision/entity/relation batches.

Same input/policy/review roots reuse one semantic effect. Corrections and new policies create
append-only successors; cluster merge/split is explicit, review-gated and atomically visible. SQL
holds safe metadata only; sensitive canonical bodies remain behind a checksum-addressed content
port. Optional LLM assistance is disabled for MVP and can never enter the deterministic gate.

## Constitution check

### Pre-design gate

- [x] One owner: behavior/state lives under `layer2/entity_resolution`; M04 resolver change remains
  an owner-module additive public change.
- [x] Strict versioned contract schemas and producer/consumer fixtures precede runtime work.
- [x] Domain remains framework-free; persistence, indexes, messaging and optional assist use ports.
- [x] M01/M04 access uses public contracts only; M08 behavior is not implemented under M05.
- [x] Data ownership is `layer2_processing.m05_*`, revision `l2m05_0001` after `l2m04_0001`.
- [x] Organization isolation, body/secret exclusion, bounds, retries, atomic transitions and audit
  evidence are explicit.
- [x] Contract, unit, gold evaluation, migration, recovery, security, performance, architecture and
  CP boundary gates are defined.

No constitutional exception is required.

### Post-design gate

- [x] The M04 resolver closes the generic artifact gap without internal lookup or M01 breakage.
- [x] Fixed-point scoring, closed decisions and conflict precedence are specified before storage.
- [x] M08 review ownership stays deferred/capability-gated; fixtures prove only binding semantics.
- [x] Entity continuation, survivorship, correction, split/merge and terminal visibility are explicit.
- [x] Local/gold evidence remains distinct from live production and CP-L2-03 completion.

## Technical context

**Runtime/dependencies**: Python `3.12.11`; existing Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
Alembic `1.19.2`, Celery `5.6.3`. MVP uses registered deterministic string/token/date functions
and integer basis points; no float score, vector service, online model or LLM dependency.

**Storage/migration namespace**: PostgreSQL `layer2_processing.m05_*`; revision
`l2m05_0001_entity_resolution` after `l2m04_0001`; M05 sensitive feature/snapshot/evaluation bodies
behind a content-addressed port. Local content/index adapters are checkpoint-only and production
composition rejects them.

**External systems**: M01 `ProcessingStepCommandV1(RESOLVE_ENTITIES)` and status; additive M04
artifact resolver plus existing `NormalizationBatchReaderV1`; future M08 reviewed-outcome owner
contract behind a disabled capability; M06/M08 consume sealed M05 pages via protocol fixtures.

**Performance budgets**: at most 200 unique candidates/member, 100 from one similarity block,
20,000 candidate pairs/checkpoint unit, 100 affected entity heads, 1,000 active members and 10,000
impact edges/transition, 8 MiB canonical material/unit, 30 seconds/unit, all work within M01 deadline.

**Compatibility strategy**: preserve M01 v1 and M04 reader v1; add M04 owner-public artifact
resolver. M05 starts strict `1.0`; entity/decision/score/transition meaning changes require a new
major. Additive reason/evidence fields require registered minor compatibility and shared fixtures.

## Concrete structure

```text
src/data_platform/layer2/entity_resolution/
├── public/v1/{common,policies,members,candidates,decisions,entities,evaluation,checkpoints,reader,registry}.py
├── domain/{canonicalization,bindings,blocking,features,conflicts,scoring,decisions,entities,survivorship,transitions,evaluation,sessions,checkpoints,errors}.py
├── application/
│   ├── commands/{consume_step,resolve_input,freeze_work,generate_candidates,score_candidates,apply_decisions,apply_review,seal_batch,recover_resolution}.py
│   ├── queries/read_resolution_page.py
│   └── {authorization,models,status}.py
├── ports/{upstream,policies,index,persistence,content,review,evaluation,messaging,runtime,audit,assist}.py
├── infrastructure/
│   ├── matching/{blocking,string_features,temporal_features}.py
│   ├── db/{models,repositories,unit_of_work,projections}.py
│   ├── content/local.py
│   ├── index/local.py
│   ├── messaging/
│   └── {upstream_reader,policy_catalog,recovery,gold_evaluator}.py
├── workers/
└── composition.py

src/data_platform/layer2/cleaning_normalization/public/v1/  # owner resolver
migrations/layer2/versions/l2m05_0001_entity_resolution.py
tests/layer2/{contract,unit,integration,security,performance}/entity_resolution/
tests/layer2/e2e/checkpoints/test_cp_l2_03_m05_*.py
specs/010-entity-resolution-linkage/
integration/layer2/evidence/
```

## Design artifacts

- [research.md](research.md): blocking, scoring, conflict, entity continuity, review and gold gates.
- [data-model.md](data-model.md): owned values/aggregates, identity, transitions and commit protocol.
- [contracts/](contracts/): strict Draft 2020-12 boundary and compatibility-oracle schemas.
- [quickstart.md](quickstart.md): reproducible verification and honest checkpoint gates.
- [traceability.md](traceability.md): BR/NFR/AC to planned ownership/tests/evidence.

## Delivery sequence

1. Add the M04 owner-public artifact resolver and producer/M05 consumer fixtures.
2. Freeze M05 policy/member/candidate/feature/conflict/decision/entity/relation/transition/evaluation/
   checkpoint/reader contracts plus safe examples.
3. Implement framework-free canonical identities, blocking, fixed-point features/scoring, conflict
   precedence, decision zones, survivorship, transitions, evaluation and session/checkpoint rules.
4. Implement command dedupe, input/work freeze, candidate/score/apply/seal/recovery and readers
   behind ports; keep review application capability-gated until M08 owns its output contract.
5. Add `l2m05_0001`, tenant-first append-only repositories, safe indexes/content and atomic
   multi-head transition transactions.
6. Add deterministic matching, upstream/policy/index/evaluation, messaging and recovery adapters.
7. Register module-local workers/composition; keep optional LLM and global activation disabled.
8. Run contract/gold/unit/migration/crash/concurrency/security/performance/architecture/boundary tests.
9. Record exact evidence and update registries without over-promoting CP-L2-02/03/04.

Mandatory order: Contract → Domain → Application/Ports → Infrastructure/Adapters → Worker/Surface
→ Tests → Evidence.

## Risks and rollback

| Risk | Mitigation / blocking gate |
| --- | --- |
| Generic M01 artifact lacks typed M04 reference | Add owner-public resolver first; reject unresolved root |
| Blocking misses true matches | Multi-pass blocks; candidate recall measured against all gold positives |
| High score overrides authoritative conflict | Fatal/reviewable conflicts and minimum evidence precede score zone |
| Float/arrival order changes decisions | Integer basis points, canonical ordering, no host/arrival tie-breaker |
| Pair link causes transitive false merge | Cluster-wide conflict check; established-cluster merge requires review |
| Review decision becomes stale | Bind exact candidate/member/feature/conflict/threshold checksums |
| Correction causes hidden cascade | Frozen bounded impact set; explicit transition; overflow quarantines |
| Concurrent cluster mutation loses updates | Canonical multi-head CAS; stale attempt recomputes candidate version |
| PII leaks through blocks/features | Organization-keyed digests; SQL/log/status contain references/scores only |
| Gold threshold overfits | Entity-cluster split, held-out segment gates and sample sufficiency |
| M05 steals M08 ownership | Emit review requirement; keep outcome consumer disabled until owner contract |
| LLM becomes hidden decision path | No MVP adapter; architecture test forbids assist evidence in gate |

Rollback stops new claims, drains leases and preserves candidates, decisions, snapshots, transitions,
evaluations and checkpoints. Correct forward or publish a new policy. Never delete history, mutate
M04/M08 state, detach citation evidence or destructively downgrade entity lineage.
