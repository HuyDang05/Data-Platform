# Implementation Plan: L4-M04 - Semantic / Vector Retriever

**Branch**: `021-l4-m04-semantic-vector-retriever` | **Date**: 2026-11-21 |
**Spec**: [spec.md](spec.md) | **Primary checkpoints**: L4-CP00, L4-CP03, L4-CP05, L4-CP06

## Summary

Create one stateless, framework-free `layer4.semantic_retriever` module that executes an accepted
M02 semantic plan after M08 PRE authorization. It validates one exact snapshot/profile/policy
context, prepares lexical and/or dense queries only through approved public authorities, invokes
L3-M02's independent public search port, validates the entire response, and emits bounded
pointer-only candidates. HYBRID is two independent searches followed by one deterministic
candidate-level RRF (`k=60`) owned by M04.

Delivery is capability-gated. Runtime lexical/dense query preparation, lossless CURRENT projection
binding, complete pre-rank policy pushdown, authorized hydration, and real pgvector/locked-corpus
evidence are not accepted at the baseline. Contract/domain/mapper work may produce local-candidate
evidence after CP00 review, but real L4-CP03 remains BLOCKED. No private L2 evaluator, direct store,
post-rank authorization, fabricated excerpt, or silent mode fallback is permitted.

## Constitution check

- [x] **One owner**: M04 owns semantic execution, response admission, modality metadata and RRF;
  M02 plans, M08 authorizes, L3 searches, and M07 composes final evidence.
- [x] **Contract first**: execution/result schemas and producer capability decisions precede code.
- [x] **Framework-free domain**: identifiers, bindings, rankings, fusion and state transitions use
  standard-library domain values; Pydantic is confined to public/adaptor boundaries.
- [x] **Public boundaries**: only accepted public M02/M08/L3-M02/L3-M04/query-preparation contracts;
  no ORM, repository, private evaluator, SQL or raw artifact access.
- [x] **Data ownership**: no database, migration, cache or durable business state is owned by M04.
- [x] **Safe operation**: exact tenant/policy/snapshot/profile checks, pre-rank authorization,
  bounded calls/retry/deadline and minimized diagnostics fail closed.
- [x] **Evidence before claims**: fake and synthetic lanes are local candidate only; CP03/05/06 need
  accepted producers and real evidence on one immutable SHA.

### Post-design re-evaluation

PASS with no constitutional exception. Contract, domain, deterministic RRF and fake-port consumer
tests may start after CP00 review. Executable real semantic retrieval remains BLOCKED until the
producer decisions in [contracts/producer-dependencies.md](contracts/producer-dependencies.md) are
accepted and their consumer tests pass.

## Technical context

**Runtime/dependencies**: Python 3.12.11; Pydantic 2.13.5; pytest 9.1.1, jsonschema 4.25.1,
ruff 0.16.6 and mypy 2.3.1. No new runtime dependency. The optional repository embedding group is
not an M04 runtime authority until a public query-preparation port is accepted.

**Storage/migration namespace**: N/A. M04 is request-scoped and stateless; cache is disabled.

**External systems**: M02 plan/step; M08 server-owned policy and obligations; approved lexical and
dense preparation ports; L3-M04 exact head/receipt/projection evidence; L3-M02 public V1 vector
search; M01 orchestration; M07 candidate consumer. Future hydration is a separate public port.

**Performance budgets**: candidate depth `1..50`, final `top_k` `1..20`; one search call for
LEXICAL/DENSE and exactly two for HYBRID; bounded configured transient retries inside the original
step deadline. At least 95% of warm real executions must fit the M02-allocated budget. Evidence
records cold/warm p50/p95 and preparation/search/fusion breakdown separately.

**Compatibility strategy**: strict `data-platform.l4.m04.*.v1` schema `1.0`, unknown fields and
unknown major rejected. Additive safe diagnostics require consumer tests. Identity, authorization,
visibility, profile, status, score namespace, fusion ownership/formula or hydration semantic changes
require V2 and migration/compatibility review.

## Key technical decisions

1. Validate context -> prove filter/capability -> prepare -> search -> validate atomically -> fuse -> emit.
2. M04 receives one semantic execution containing one lexical branch, one dense branch or both.
3. Query text is untrusted transient data; prepared terms/vectors come only from approved ports.
4. CURRENT requires exact L3-M02 projection version; M04 never resolves or guesses a head.
5. Every mandatory policy predicate must be proven `PRE_RANK`; unsupported means zero search calls.
6. Lexical and dense calls share exact authorization, binding, filter and candidate depth in HYBRID.
7. Entire response is rejected on envelope, rank, identity, profile, artifact or evidence conflict.
8. Candidate identity is INV08; same-list duplicates and cross-list metadata conflicts are failures.
9. RRF is `sum(1/(60+rank))`, computed once, then ordered by score descending and chunk ID ascending.
10. Raw lexical/dense scores and paths remain named; they never become business/fact confidence.
11. Initial result is pointer-only; M04 neither hydrates nor invents text/page/line/span.
12. Explicit DENSE/HYBRID never degrades. AUTO degradation is already encoded by M02, not chosen here.
13. Result status and REQUIRED/OPTIONAL behavior preserve the plan; only OK-empty is `NO_MATCH`.
14. Local fakes cannot promote real checkpoints.

## Concrete structure

```text
src/data_platform/layer4/semantic_retriever/
├── __init__.py
├── README.md
├── domain/{errors.py,values.py,bindings.py,candidates.py,fusion.py,execution.py}
├── application/{retrieve_semantic.py,ports.py}
├── public/v1/{common.py,retrieval.py,__init__.py}
└── adapters/{m02_plan.py,m08_context.py,query_preparation.py,l3_vector.py}

tests/layer4/{unit,contract,security,architecture,integration,performance}/semantic_retriever/
specs/021-l4-m04-semantic-vector-retriever/
integration/layer4/evidence/{CP00,CP03,CP05,CP06}/
```

## Design artifacts

- [research.md](research.md): decisions, blockers and rejected alternatives.
- [data-model.md](data-model.md): immutable values, candidate identity and execution states.
- [contracts/](contracts/): DRAFT execution/result schemas, examples and producer decisions.
- [quickstart.md](quickstart.md): design, local-candidate and real-gate validation.
- [traceability.md](traceability.md): FR -> design -> test -> checkpoint.

## Delivery sequence

1. Review CP00 producer decisions and DRAFT schemas; publish no runtime capability yet.
2. Implement framework-free values, exact bindings, effective-filter proof and terminal statuses.
3. Implement lexical/dense preparation-port validation with fixed contract fixtures.
4. Implement deterministic response admission and candidate identity/conflict rules.
5. Implement exact RRF, tie-break, candidate-depth/final-top-k separation and one-fusion marker.
6. Implement one bounded application use case with deadline/cancellation and retry classification.
7. Add public DTOs and public-only adapters; enforce architecture/import boundaries.
8. Prove local unit/contract/security candidate lanes; keep CP03 BLOCKED.
9. After producer acceptance, run real PostgreSQL/pgvector EXACT/HNSW and policy/snapshot lanes.
10. Prove M04-to-M07 no-refusion handoff at CP05 and full CP06 on one immutable SHA.

## Risks and rollback

- **Preparation drift**: exact roots/revisions/checksums and consumer fixtures; capability off on drift.
- **Authorization leak**: require PRE_RANK proof; zero-call on unsupported dimensions.
- **Snapshot drift**: exact immutable binding; no CURRENT/PINNED fallback.
- **Approximate ranking drift**: EXACT remains oracle; HNSW is capability-gated and measured.
- **Duplicate/conflicting hits**: reject response atomically; never select a convenient variant.
- **Double fusion**: result marks M04 ownership; M07 contract test rejects recomputation.
- **Sensitive diagnostics**: safe codes/checksums only; canary tests cover query/vector/denied IDs.
- **Dependency outage/deadline**: bounded retry only for declared transient failures within deadline.
- **Rollback**: disable the M04 capability/composition route; no persistence or migration rollback.
- **Performance miss**: optimize adapters/fusion without weakening bounds, authorization or fidelity.
