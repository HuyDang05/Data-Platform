# Implementation Plan: L4-M03 - Structured Data Retriever

**Branch**: `020-l4-m03-structured-data-retriever` | **Date**: 2026-11-21 |
**Spec**: [spec.md](spec.md) | **Primary checkpoints**: L4-CP00, L4-CP02, L4-CP06

## Summary

Create one stateless, framework-free `layer4.structured_retriever` module that executes exactly one
authorized M02 `STRUCTURED` step through L3-M01's public `CuratedReadPortV1`. It validates complete
server-owned context and producer capability before the call, translates one tagged directive,
validates the response atomically, and returns typed hits or one safe terminal outcome.

Delivery is capability-gated. Current M02 plans do not carry a tagged structured query directive
and drop `projection_version`; current L3-M01 does not prove required filter pushdown, receipt
binding or full cursor context. These are CP00 producer-contract blockers. Local mapper/consumer
fixtures may proceed only as `local candidate`; executable CP02 work is not READY until versioned
dependencies exist. M03 never guesses query family, reads L3 internals or treats post-filtering as
producer-prefilter evidence.

## Constitution check

- [x] **One owner**: M03 owns execution validation, L3 request translation, response validation and
  structured hit mapping; planning, policy, storage, lineage and composition stay external.
- [x] **Contract first**: request/result/hit schemas plus the M02 directive/full-binding decision
  precede executable application/adapters.
- [x] **Framework-free domain**: standard-library domain types; strict DTOs at public boundary.
- [x] **Public boundaries**: accepted public M02/M08/L3-M01/M04 only; no ORM/repository/SQL internals.
- [x] **Data ownership**: no database, migration, cache or durable business state.
- [x] **Safe operation**: mandatory filter/binding/cursor/tenant/checksum gaps fail closed before
  broad reads; call/page/deadline budgets are finite.
- [x] **Evidence before claims**: fake/SQLite lanes are local candidates only; CP02/CP06 require
  accepted producers, real PostgreSQL and one immutable SHA.

### Post-design re-evaluation

PASS with no constitutional exception. Contract/domain/local mapper tasks can start after CP00
review; executable calls remain BLOCKED until M02 query/full-binding and L3 filter/receipt/cursor
capabilities are accepted.

## Technical context

**Runtime/dependencies**: Python 3.12.11; Pydantic 2.13.5; pytest 9.1.1, jsonschema 4.25.1,
ruff 0.16.6 and mypy 2.3.1. No new runtime dependency.

**Storage/migration namespace**: N/A. M03 is stateless and cache is off.

**External systems**: M02 plan/step plus new `StructuredQueryDirectiveV1` and full binding; M08
server-owned policy/obligations; L3-M04 completed receipt/current eligibility; L3-M01 public V1
curated port; M06/M07 consumers.

**Performance budgets**: one call/one page initially; page size `1..100`; positive remaining
deadline; maximum 100 hits, 100 fields/item and normalized-value depth 16. Real warm structured p95
target <=1 second after CP02; local 100-hit mapper p95 <=20 ms, measured separately.

**Compatibility strategy**: strict `data-platform.l4.m03.*.v1` schema `1.0`. M02 must add/version
the tagged directive and projection metadata. Query/binding/filter/status/field/cursor semantic
changes require V2. Safe optional diagnostics need consumer tests. Pagination stays disabled until
an outer L4 cursor or accepted L3 cursor binds policy/principal/purpose plus query/visibility.

## Key technical decisions

1. Validate -> prove capability -> translate -> call once -> validate atomically -> map -> result.
2. M02 owns six tagged query variants; M03 never infers query family.
3. Input carries full CURRENT binding including `projection_version`; no local “latest” lookup.
4. Only dimension proofs with `PRE_LIMIT_PAGE` and SUPPORTED permit a call.
5. Initial cursor profile is disabled; invalid cursors are never reset.
6. Budgets narrow only; no search-until-found loop.
7. Any envelope/item/binding/query contradiction rejects the step atomically.
8. Layer 4 owns a typed hit contract while consuming only public L3 DTOs.
9. Seven states, types, relation endpoints, fact acceptance and references remain lossless.
10. Preserve accepted producer page order; do not sort across pages.
11. REQUIRED/OPTIONAL is copied from plan and never reclassified.
12. Safe results contain codes/references/counters, never payload or internals.

## Concrete structure

```text
src/data_platform/layer4/structured_retriever/
├── __init__.py
├── README.md
├── domain/{errors.py,values.py,capabilities.py,execution.py,hits.py,canonicalization.py}
├── application/{retrieve_structured.py,ports.py}
├── public/v1/{common.py,retrieval.py,__init__.py}
└── adapters/{m02_step.py,m08_context.py,l3_curated.py}

tests/layer4/{unit,contract,security,architecture,integration,performance}/structured_retriever/
specs/020-l4-m03-structured-data-retriever/
integration/layer4/evidence/{CP00,CP02,CP06}/
```

## Design artifacts

- [research.md](research.md): decisions, blockers and rejected alternatives.
- [data-model.md](data-model.md): immutable values and execution state machine.
- [contracts/](contracts/): DRAFT request/result schemas and examples.
- [quickstart.md](quickstart.md): design, local-candidate and real-gate validation.
- [traceability.md](traceability.md): FR -> design -> test -> checkpoint.

## Delivery sequence

1. Obtain CP00 decisions for M02 directive/full binding, M08 obligations, L3 pre-limit capability
   and cursor ownership.
2. Register DRAFT schemas/examples; expose no runtime capability.
3. Implement framework-free IDs, budgets, capability decisions, states and errors.
4. Implement six signed-fixture mappings; missing/contradictory directive remains zero-call.
5. Implement atomic response/query/binding validation and lossless typed-hit mapping.
6. Add one-call application use case with deadline/cancellation.
7. Add public-only adapters and architecture checks; no compatibility shim.
8. Prove local candidate; keep integration BLOCKED.
9. After producer acceptance, run real PostgreSQL >501/pushdown/snapshot/cursor tests and CP02.
10. Run CP06 on one immutable SHA; update checkpoints only with actual evidence.

## Risks and rollback

- **Ambiguous M02 step**: block until tagged directive; never infer.
- **Authorization/page leak**: require PRE_LIMIT_PAGE proof; zero-call unsupported result.
- **Binding drift**: exact binding and atomic validation; no fallback manifest.
- **Cursor replay**: pagination off until accepted binding.
- **Type/state loss**: golden/property fixtures for recursion and all seven states.
- **Late/partial result**: discard after deadline; reject contradictory pages.
- **Dependency drift**: capability off until schema parity/consumer tests pass.
- **Rollback**: disable M03 composition capability; no persistence/migration/destructive rollback.
- **Performance miss**: optimize without weakening security, determinism or bounds.
