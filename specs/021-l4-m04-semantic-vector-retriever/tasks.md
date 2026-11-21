---
description: "Dependency-ordered implementation tasks for L4-M04 Semantic / Vector Retriever"
---
# Tasks: L4-M04 - Semantic / Vector Retriever

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`,
`traceability.md`, and `.specify/memory/constitution.md`.
**Rule**: Contract -> Domain -> Application/Ports -> Infrastructure/Adapters -> Surface -> Tests -> Evidence.
**Baseline**: `d6b22672ce6507909dcd849433b5f59c9a441020`.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 - Contract checkpoint

- [X] T001 [C] Review and freeze the lexical/dense query-preparation ownership, CURRENT projection binding, PRE_RANK obligation mapping, pointer-only hydration boundary, real pgvector lane, and M07 no-refusion decisions in `specs/021-l4-m04-semantic-vector-retriever/contracts/producer-dependencies.md` without editing another module's contract from M04.
- [X] T002 [P] [C] Define strict shared V1 identifiers, checksums, versioned references, modes, classifications, safe error codes, bounds, search paths, and unknown-field rejection in `src/data_platform/layer4/semantic_retriever/public/v1/common.py`.
- [X] T003 [C] Define `SemanticExecutionRequestV1`, branch references, server-owned authorization, exact CURRENT/PINNED binding, effective filters/proofs, preparation capabilities, budgets, pointer-only candidates, branch outcomes, fusion proof, and `SemanticRetrievalResultV1` in `src/data_platform/layer4/semantic_retriever/public/v1/retrieval.py` after T001-T002.
- [X] T004 [P] [C] Export only the reviewed DRAFT M04 V1 request/result/candidate surface from `src/data_platform/layer4/semantic_retriever/public/v1/__init__.py` and keep executable capability disabled.
- [X] T005 [P] [T] Add JSON Schema/Pydantic parity, syntax, unknown-major, unknown-field, bound, tagged-union, conditional HYBRID, pointer-only, status/error, and example validation tests in `tests/layer4/contract/semantic_retriever/test_v1_schema_parity.py`.
- [X] T006 [P] [T] Add public contract tests for LEXICAL, DENSE, HYBRID, zero-call policy gap, one-fusion proof, raw score namespaces, safe errors, candidate uniqueness, and forbidden text/locator fields in `tests/layer4/contract/semantic_retriever/test_public_contracts_v1.py`.
- [X] T007 [T] Add producer/consumer compatibility tests proving M04 rejects current missing query-preparation authority, missing CURRENT projection version, lossy M08 obligations, unknown producer major, and non-public L3 types in `tests/layer4/contract/semantic_retriever/test_producer_consumer_compatibility.py`.
- [X] T008 [E] Record the reviewed DRAFT compatibility decision, schema hashes, dependency owners, commands/results, and blocked executable capability in `integration/layer4/evidence/CP00/l4-m04-contract-and-design.md`; do not mark a real checkpoint PASS from design review.

**Checkpoint C0**: T001-T008 complete; contracts are strict and machine-verifiable, producer gaps
are explicit, and M04 remains DRAFT/capability-disabled. Domain work may proceed only after review;
real adapters/composition remain disabled until the relevant T001 producer decisions are accepted.

## Phase 2 - Framework-free domain

- [X] T009 [P] [D] Implement owner-prefixed reason codes, terminal statuses, retry classification, integrity/capability exceptions, and non-sensitive messages in `src/data_platform/layer4/semantic_retriever/domain/errors.py`.
- [X] T010 [P] [D] Implement immutable organization, policy, plan/branch, profile, budget, query checksum, classification, evidence-pointer, and search-path values with finite/bounded validation in `src/data_platform/layer4/semantic_retriever/domain/values.py`.
- [X] T011 [P] [D] Implement exact CURRENT/PINNED snapshot bindings, manifest/receipt/projection coherence, authorization narrowing, effective filters, and per-dimension PRE_RANK capability decisions in `src/data_platform/layer4/semantic_retriever/domain/bindings.py`.
- [X] T012 [P] [D] Implement INV08 candidate identity, modality-specific rank/raw-score namespaces, artifact/evidence consistency, pointer-only hydration, and same-list/cross-list conflict rules in `src/data_platform/layer4/semantic_retriever/domain/candidates.py`.
- [X] T013 [D] Implement deterministic candidate-level reciprocal-rank fusion `sum(1/(60+rank))`, single-fusion ownership, chunk-ID ascending tie-break, dense fused ranks, and final top-k truncation in `src/data_platform/layer4/semantic_retriever/domain/fusion.py` after T010 and T012.
- [X] T014 [D] Implement the ephemeral execution state machine, selected/executed mode coherence, REQUIRED/OPTIONAL semantics, candidate/call/retry/deadline budgets, terminal transitions, and late-result discard in `src/data_platform/layer4/semantic_retriever/domain/execution.py` after T009-T013.
- [X] T015 [P] [T] Add domain tests for immutable identifiers, finite values, candidate-depth/top-k relation, retry/deadline bounds, exact binding selectors, policy narrowing, and every PRE_RANK proof state in `tests/layer4/unit/semantic_retriever/test_values_bindings_and_budgets.py`.
- [X] T016 [P] [T] Add candidate admission tests for INV08 identity, dense ordered ranks, finite raw scores, artifact/membership/classification/filter/evidence consistency, pointer-only fields, duplicates, and cross-list conflicts in `tests/layer4/unit/semantic_retriever/test_candidates_and_integrity.py`.
- [X] T017 [P] [T] Add golden/property tests for RRF `k=60`, both/single modality terms, ties, deterministic ordering, one-fusion marker, candidate depth versus final top-k, and no raw-score normalization in `tests/layer4/unit/semantic_retriever/test_rrf_fusion.py`.
- [X] T018 [P] [T] Add execution-state tests for success, OK-empty NO_MATCH, every failure category, explicit-mode no-degrade, planner-owned AUTO outcome, necessity, cancellation, retryability, and deterministic replay in `tests/layer4/unit/semantic_retriever/test_execution_states.py`.

**Checkpoint D**: framework-free domain passes without Pydantic, L2/L3 internals, database libraries,
model runtimes or network access. T019 depends on T009-T014; T015-T018 can run in parallel after
their named domain dependencies exist.

## Phase 3 - Application and ports

- [X] T019 [A] Define injected lexical/dense query-preparation protocols, L3 vector search protocol, clock/deadline/cancellation abstraction, safe telemetry sink, and immutable preparation/search outcomes in `src/data_platform/layer4/semantic_retriever/application/ports.py` without exposing producer internals.
- [X] T020 [A] Implement validate -> policy/capability gate -> prepare -> search -> atomically admit -> fuse -> emit in `src/data_platform/layer4/semantic_retriever/application/retrieve_semantic.py`, including exact branch call counts, bounded transient retry, honest status mapping, pointer-only results, and no fill-results loop after T019.
- [X] T021 [P] [T] Add application tests for context/profile/binding/budget coherence, filter intersection, unsupported mandatory obligations, deadline-before-work, and zero preparation/search calls on pre-call failures in `tests/layer4/unit/semantic_retriever/test_context_and_policy_gates.py`.
- [X] T022 [P] [T] Add lexical/dense preparation tests for roots/revisions/checksums, stable unique lexical terms, positive finite weights, 1024 finite L2-normalized values, invalid/empty/oversized queries, model failure, and no external substitution in `tests/layer4/unit/semantic_retriever/test_query_preparation.py`.
- [X] T023 [P] [T] Add application tests for one LEXICAL call, one DENSE call, two identical-context HYBRID calls, L3 status fidelity, atomic response rejection, one RRF, final truncation, and no score-to-confidence conversion in `tests/layer4/unit/semantic_retriever/test_retrieve_semantic.py`.
- [X] T024 [P] [T] Add fake-clock tests for retryable preparation/store failures, non-retryable auth/tenant/policy/profile/checksum/query failures, original deadline exhaustion, cancellation, late results, and bounded attempt/call counters in `tests/layer4/unit/semantic_retriever/test_deadline_retry_and_cancellation.py`.

**Checkpoint A**: the use case is completely testable through injected fake public ports. It must
not be advertised as real-ready while any required T001 producer capability is absent.

## Phase 4 - Public-contract adapters

- [X] T025 [P] [I] Implement the M02 plan/step adapter that forms one semantic aggregate, preserves modality/necessity/on-failure/profile/budget, detects contradictory HYBRID branches, and never replans in `src/data_platform/layer4/semantic_retriever/adapters/m02_plan.py` after T003 and T010-T014.
- [X] T026 [P] [I] Implement the M08 server-owned context adapter that narrows filters, preserves policy checksum and every mandatory obligation, and returns `POLICY_FILTER_UNSUPPORTED` before preparation/search on lossy mapping in `src/data_platform/layer4/semantic_retriever/adapters/m08_context.py` after T003 and T011.
- [X] T027 [I] Implement lexical/dense preparation-port adapters with strict producer version/profile/analyzer/vocabulary/model/revision/preprocessing/checksum validation and no private L2 import in `src/data_platform/layer4/semantic_retriever/adapters/query_preparation.py` after T019; keep each adapter unavailable until its public producer contract is accepted.
- [X] T028 [I] Implement L3-M02 public V1 request/visibility/filter translators and response/error/hit admission in `src/data_platform/layer4/semantic_retriever/adapters/l3_vector.py` after T019 and T025-T027; import only `data_platform.layer3.vector_index.public.v1`.
- [X] T029 [P] [T] Add M02/M08 adapter tests for semantic aggregate shape, exact CURRENT/PINNED binding, missing projection, filter narrowing, obligation preservation, explicit/AUTO behavior, and zero-call contradictions in `tests/layer4/unit/semantic_retriever/test_m02_m08_adapters.py`.
- [X] T030 [P] [T] Add preparation-adapter consumer tests for fixed lexical terms/checksum, fixed dense vector metadata/norm, unknown major, profile drift, missing model files, policy denial, and forbidden private evaluator/model fallback in `tests/layer4/contract/semantic_retriever/test_query_preparation_adapters.py`.
- [X] T031 [P] [T] Add L3 adapter tests for independent request mapping, identical HYBRID authority/filter/depth, CURRENT/PINNED visibility, EXACT/AUTO path, all producer statuses, ordered ranks, result bounds, and hit corruption in `tests/layer4/unit/semantic_retriever/test_l3_vector_adapter.py`.
- [X] T032 [P] [T] Add architecture tests forbidding L2/L3 internal, application, infrastructure, repository, ORM, SQL, raw artifact, evaluator/model implementation, HTTP and worker imports in `tests/layer4/architecture/semantic_retriever/test_module_boundaries.py`.

**Checkpoint I**: adapters consume public DTOs only. M04 owns no migration or store. T027-T028 may be
locally exercised with contract fakes, but real capability stays disabled until the matching T001
producer contracts and real consumer tests pass.

## Phase 5 - Module and composition surface

- [X] T033 [P] [S] Export the reviewed M04 public/application factory surface and no domain/adapter internals from `src/data_platform/layer4/semantic_retriever/__init__.py`.
- [X] T034 [P] [S] Document ownership, DRAFT contracts, disabled-by-default capabilities, RRF ownership, failure semantics, operations, rollback, pointer-only output, and current blockers in `src/data_platform/layer4/semantic_retriever/README.md`.
- [X] T035 [S] Add a disabled-by-default `SemanticRetrieverFacade` factory with injected preparation/search ports, capability proofs, clock, cancellation and telemetry in `src/data_platform/layer4/semantic_retriever/composition.py` after T020 and T025-T028.
- [X] T036 [S] Wire M04 into the Layer 4 composition root only behind explicit accepted producer-capability flags and keep LEXICAL/DENSE/HYBRID unavailable when any required dependency is absent in `src/data_platform/layer4/composition.py` after T035.
- [X] T037 [P] [T] Add composition tests proving default-disabled behavior, explicit dependency injection, zero calls when capability is absent, correct one/two calls for accepted fixtures, M04-owned fusion, and no HTTP/worker/database side surface in `tests/layer4/integration/semantic_retriever/test_composition.py`.

**Checkpoint S**: local composition is available only for accepted fixtures and advertises no real
semantic capability by default. No endpoint, worker, database, cache or migration is added.

## Phase 6 - Required verification suites

- [X] T038 [P] [T] Add security negatives for forged/cross-tenant context, denied asset/document/type/classification, unsupported source/row/field/purpose obligations, pre-rank enforcement, non-enumerating counts, and zero broad calls in `tests/layer4/security/semantic_retriever/test_authorization_and_isolation.py`.
- [X] T039 [P] [T] Add data-minimization tests with query/vector/snippet/PII/denied-ID/secret/token/DSN/exception canaries across errors, logs and telemetry in `tests/layer4/security/semantic_retriever/test_redaction_and_safe_telemetry.py`.
- [X] T040 [P] [T] Add prompt-injection and trust-boundary tests proving query text cannot change mode, policy, filters, model, endpoint, tools or prepared-query authority in `tests/layer4/security/semantic_retriever/test_injection_resistance.py`.
- [X] T041 [P] [T] Add local fake-port acceptance coverage for L4-M04-AC01 through AC19, including lexical/dense/hybrid, v1-to-v2/revoked, corruption, pointer-only output, explicit/AUTO behavior, status matrix, bounds and deterministic replay in `tests/layer4/integration/semantic_retriever/test_cp03_local_candidate.py`.
- [X] T042 [P] [T] Add locked deterministic local A/B/C fixtures recording hit IDs, rank differences, R@1/R@5/MRR and EXACT-versus-synthetic-approximate recall without claiming real parity in `tests/layer4/performance/semantic_retriever/test_local_retrieval_quality.py`.
- [X] T043 [P] [T] Add a bounded local benchmark for 50+50 candidates, RRF/final top-20, cold/warm p50/p95, branch latency and call/attempt counts in `tests/layer4/performance/semantic_retriever/test_local_latency.py`.
- [X] T044 [P] [T] Add the M04-to-M07 handoff contract test proving one INV08 candidate, exact pointer/raw scores/fused metadata, no second RRF, and no similarity-to-assertion-confidence conversion in `tests/layer4/integration/semantic_retriever/test_m07_handoff.py`.
- [ ] T045 [T] After lexical/dense preparation contracts are accepted, add real producer consumer tests for fixed analyzer/vocabulary terms/checksum and BAAI/bge-m3 1024-dimensional L2-normalized local vectors in `tests/layer4/integration/semantic_retriever/test_real_query_preparation.py`; do not create skip/xfail placeholders before prerequisites exist.
- [ ] T046 [T] After T045 and accepted L3-M04/M08/L3-M02 capabilities, add real PostgreSQL/pgvector tests for CURRENT/PINNED, v1-to-v2/tombstone/revoke, receipt/projection/profile tampering, denied-first pre-rank filters, EXACT/HNSW paths, and unauthorized-read count in `tests/layer4/integration/semantic_retriever/test_real_pgvector_semantic_retrieval.py`.
- [ ] T047 [T] After T046, add the locked real 391-chunk/26-query A/B/C evaluation with per-query IDs/rank diffs, R@1/R@5/MRR, HNSW recall versus EXACT, fixture/profile hashes, hardware and one immutable SHA in `tests/layer4/performance/semantic_retriever/test_real_retrieval_quality.py`.
- [ ] T048 [T] After T046-T047, add real deadline/retry/cancellation, midflight head or policy change, stale result, corrupt response, REQUIRED/OPTIONAL failure, and deterministic exact replay races in `tests/layer4/integration/semantic_retriever/test_snapshot_policy_and_deadline_races.py`.
- [ ] T049 [T] After T044-T048 and accepted M07 composition, add the real M01 -> M02 -> M04 -> M07 slice with M08 PRE/POST, explicit/AUTO mode, pointer/citation preservation, no-refusion proof and bounded warm/cold latency in `tests/layer4/e2e/semantic_retriever/test_cp05_semantic_composition.py`.

**Checkpoint T**: T038-T044 establish only a local candidate. T045-T049 are explicitly blocked by
accepted producer contracts and real targets; they must not be replaced with skipped, xfailed,
in-memory or synthetic tests and must not promote L4-CP03/05/06 prematurely.

## Phase 7 - Evidence and checkpoint truth

- [X] T050 [E] Run schema/example validation plus M04 unit/contract/security/architecture/local integration/performance lanes and record exact SHA, dirty state, commands, results, skips and producer blockers in `integration/layer4/evidence/CP03/l4-m04-local-candidate.md`; label it `local candidate PASS; integration BLOCKED` when real gates are absent.
- [ ] T051 [E] After T045-T048 pass on one immutable SHA, record real query-preparation, PostgreSQL/pgvector, L3-M04/M08 capability, locked-corpus fixtures, A/B/C metrics, HNSW recall, races and latency in `integration/layer4/evidence/CP03/l4-m04-real-semantic-retrieval.md`.
- [ ] T052 [E] After T044 and T049 pass, record M04-to-M07 identity/pointer/score preservation, single-fusion proof, assertion-confidence separation and actual remaining blockers in `integration/layer4/evidence/CP05/l4-m04-m07-semantic-handoff.md`.
- [X] T053 [E] Run formatting, lint, mypy, architecture, contract verification and full pytest without `--no-cov`, then record exact outputs, failures/skips and coverage in `integration/layer4/evidence/CP06/l4-m04-quality-gates.md`.
- [X] T054 [E] Update requirement -> code -> test -> evidence links and actual local/real readiness without weakening unresolved requirements in `specs/021-l4-m04-semantic-vector-retriever/traceability.md` after T050-T053.
- [X] T055 [E] Register only implemented DRAFT M04 contracts, schema hashes and reviewed compatibility evidence in `integration/layer4/contract-registry.md`; never describe DRAFT or fake-port capability as published/available.
- [X] T056 [E] Update L4-M04 rows, producer blockers, corrective tasks, retest date and evidence links in `integration/layer4/checkpoints.md` using actual results from one SHA; keep CP03/05/06 BLOCKED unless every mandatory real gate passed.

## Dependencies and parallel work

- T001 blocks any executable capability claim. T002 can run in parallel with T001; T003 depends on
  both. T004-T006 may parallelize by file after T003; T007 validates producer compatibility; T008
  closes C0.
- T009-T012 are parallel. T013 depends on T010/T012; T014 depends on T009-T013. T015-T018 may run
  in parallel after their named domain files exist.
- T019 depends on the domain checkpoint. T020 depends on T019 and T009-T014. T021-T024 are parallel
  after T020 and the relevant fake ports exist.
- T025 and T026 are parallel. T027 depends on T019 and accepted producer shapes. T028 depends on
  T019 and T025-T027. T029-T032 are parallel after their corresponding adapters exist.
- T033-T034 are parallel. T035 depends on T020/T025-T028; T036 depends on T035; T037 follows T036.
- T038-T044 may run in parallel after surface completion and form local evidence only.
- T045 is externally blocked by accepted query-preparation contracts. T046 depends on T045 and real
  L3-M04/M08/L3-M02/pgvector capability; T047 depends on T046; T048 depends on T046-T047; T049
  depends on T044-T048 and accepted M07 composition.
- T050 follows local suites. T051 follows real CP03 suites. T052 follows handoff/E2E. T053 follows
  all enabled quality gates. T054-T056 are evidence-last and must reflect actual results only.

## Requirement and acceptance coverage

| Requirements | Acceptance criteria | Implementation tasks | Test/evidence tasks |
| --- | --- | --- | --- |
| FR01, FR04, FR20 | AC09, AC10, AC15 | T002-T003, T010-T011, T014, T020, T025, T028 | T005-T007, T015, T021, T029-T032, T041, T046, T050-T051 |
| FR02, FR03 | AC07, AC08 | T011, T020, T026, T028 | T015, T021, T029, T038, T041, T046, T050-T051 |
| FR05 | AC01, AC03, AC13 | T001, T019-T020, T027 | T007, T022, T030, T041, T045, T050-T051 |
| FR06 | AC02, AC03, AC12, AC13 | T001, T019-T020, T027 | T007, T022, T030, T041, T045, T050-T051 |
| FR07, FR08 | AC01, AC02, AC04, AC11 | T014, T019-T020, T025, T028 | T018, T023, T029, T031, T041, T046, T050-T051 |
| FR09, FR10 | AC10, AC14, AC15 | T010-T012, T020, T028 | T016, T023, T031, T041-T043, T046-T048 |
| FR11, FR12 | AC04-AC06, AC15 | T012-T014, T020 | T006, T016-T018, T023, T041-T044, T047, T052 |
| FR13 | AC04, AC18 | T010, T013-T014, T020 | T015, T017-T018, T023-T024, T041, T043, T048 |
| FR14 | AC11, AC12 | T014, T020, T025 | T018, T023, T029, T037, T041, T049, T052 |
| FR15 | AC05, AC16, AC17 | T003, T012, T020, T028 | T006, T016, T031-T032, T041, T044, T049, T052 |
| FR16 | AC18 | T009-T010, T014, T019-T020 | T018, T024, T041, T043, T048-T049, T051-T053 |
| FR17, FR18, FR22 | AC07, AC10, AC19 | T009-T012, T019-T020, T026-T028, T034 | T032, T038-T041, T046, T048-T053 |
| FR19 | AC15 | T010-T014, T020, T028 | T017-T018, T023, T031, T041-T043, T047-T048, T051 |
| FR21 | AC14 | T001, T034-T036 | T042-T043, T045-T053, T055-T056 |

## Done when

- [ ] Every task has an ID, architecture label, action and exact file path.
- [ ] Contract checkpoint is machine-verifiable before implementation consumers.
- [ ] Domain precedes use case, ports precede adapters, and evidence is last.
- [ ] No M04 database, migration, cache, API or worker task exists because the module owns none.
- [ ] No skipped/xfail/synthetic test is counted as real checkpoint evidence.
- [ ] All FR01-FR22 and AC01-AC19 map to implementation, tests and evidence.
- [ ] DRAFT contracts are never described as published or runtime-ready.
- [ ] Local candidate, real CP03, CP05 and CP06 evidence remain explicitly separated.
