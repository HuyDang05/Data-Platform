---
description: "Dependency-ordered implementation tasks for L4-M05 Knowledge Graph Retriever"
---

# Tasks: L4-M05 - Knowledge Graph Retriever

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`,
`traceability.md`, and `.specify/memory/constitution.md`.
**Rule**: Contract -> Domain -> Application/Ports -> Infrastructure/Adapters -> Surface -> Tests -> Evidence.
**Baseline**: `10a3e656df5bfec0510323ef6022e33efe5aaec6`.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 - Contract checkpoint

- [X] T001 [C] Review and record owner decisions for M02 tagged graph directive, CURRENT binding attestation, response binding, PRE_TRAVERSAL obligations, PINNED reason, edge evidence, node artifact version, cursor profile, DENIED normalization and real CP05 evidence in `specs/022-l4-m05-knowledge-graph-retriever/contracts/producer-dependencies.md` without silently changing another module's contract.
- [X] T002 [P] [C] Define strict shared V1 identifiers, versioned references, entity/relation/direction enums, filter dimensions/proof states, evidence completeness, safe errors, bounds and unknown-field rejection in `src/data_platform/layer4/graph_retriever/public/v1/common.py`.
- [X] T003 [C] Define `GraphExecutionRequestV1`, tagged NEIGHBORS/PATH directive, full CURRENT/PINNED binding, capability/filter proofs, budget, graph candidates, branch outcome and `GraphRetrievalResultV1` in `src/data_platform/layer4/graph_retriever/public/v1/retrieval.py` after T001-T002.
- [X] T004 [C] Export only the reviewed DRAFT M05 V1 surface from `src/data_platform/layer4/graph_retriever/public/v1/__init__.py` and keep capability disabled.
- [X] T005 [T] Add JSON Schema/Pydantic parity, syntax, unknown-major/field, bounds, discriminated selector/directive, candidate topology and example validation in `tests/layer4/contract/graph_retriever/test_v1_schema_parity.py`.
- [X] T006 [T] Add public contract tests for current NEIGHBORS, reverse PATH, zero-call filter gap, edge-evidence gap, status/error coherence, safe-code grammar and cursor-disabled profile in `tests/layer4/contract/graph_retriever/test_public_contracts_v1.py`.
- [X] T007 [T] Add producer/consumer compatibility tests proving M05 rejects M02 steps without family/target/allowlists/direction, unproven CURRENT projection, lossy M08 obligations, missing PINNED reason, unknown L3 major and private graph DTOs in `tests/layer4/contract/graph_retriever/test_producer_consumer_compatibility.py`.
- [X] T008 [E] Record reviewed DRAFT compatibility, schema hashes, dependency owners, commands/results and blocked capability in `integration/layer4/evidence/CP00/l4-m05-contract-and-design.md`; do not mark a real checkpoint PASS from design review.

**Checkpoint C0**: T001-T008 complete; contracts are strict and machine-verifiable, producer gaps
are explicit, and M05 remains DRAFT/disabled. Domain may proceed after review; executable adapters
remain unavailable until the matching producer decisions are accepted.

## Phase 2 - Framework-free domain

- [X] T009 [P] [D] Implement owner-prefixed reason codes, terminal statuses, retry classification, integrity/capability exceptions and non-sensitive messages in `src/data_platform/layer4/graph_retriever/domain/errors.py`.
- [X] T010 [P] [D] Implement immutable organization, policy, plan/step, entity/relation/direction, anchor, checksum, membership, budget and safe reference values in `src/data_platform/layer4/graph_retriever/domain/values.py`.
- [X] T011 [P] [D] Implement exact CURRENT/PINNED bindings, manifest/receipt/projection/attestation coherence, history permission/reason and no-fallback rules in `src/data_platform/layer4/graph_retriever/domain/bindings.py`.
- [X] T012 [P] [D] Implement per-dimension SUPPORTED_PRE_TRAVERSAL/UNSUPPORTED/UNPROVEN/NOT_READY decisions, selector/query coverage, conditional relation availability and cursor gate in `src/data_platform/layer4/graph_retriever/domain/capabilities.py`.
- [X] T013 [D] Implement typed endpoint allowlists, ordered adjacency, cycle/orphan/duplicate detection, path length, stored direction preservation and FORWARD/REVERSE derivation in `src/data_platform/layer4/graph_retriever/domain/topology.py` after T010.
- [X] T014 [D] Implement exact candidate identity, node/edge values, evidence completeness, deterministic dedupe and conflicting-duplicate rejection in `src/data_platform/layer4/graph_retriever/domain/candidates.py` after T010-T013.
- [X] T015 [D] Implement the ephemeral execution state machine, necessity/on-failure semantics, one-call-per-attempt budget, deadline/cancellation, retry and late-result terminal transitions in `src/data_platform/layer4/graph_retriever/domain/execution.py` after T009-T014.
- [X] T016 [P] [T] Add domain tests for values, exact bindings, PINNED reason, directive shapes, bounds, retry/deadline and cursor-disabled profile in `tests/layer4/unit/graph_retriever/test_values_bindings_and_budgets.py`.
- [X] T017 [P] [T] Add capability tests for every filter dimension, PRE_TRAVERSAL proof, conditional relation readiness, selector/query coverage and zero-call decisions in `tests/layer4/unit/graph_retriever/test_capability_decisions.py`.
- [X] T018 [P] [T] Add topology tests for all six typed relations, reverse CONCERNS_ORDER orientation, adjacency, cycles, orphan endpoints, wrong types, path lengths and stable ordering in `tests/layer4/unit/graph_retriever/test_topology_and_direction.py`.
- [X] T019 [P] [T] Add candidate/execution tests for identity, duplicates/conflicts, evidence states, status/necessity matrix, deterministic replay, cancellation and late results in `tests/layer4/unit/graph_retriever/test_candidates_and_execution.py`.

**Checkpoint D**: domain passes without Pydantic, Neo4j, L3 internals, database libraries or network
access. T020 depends on T009-T015; T016-T019 may parallelize after their named files exist.

## Phase 3 - Application and ports

- [X] T020 [A] Define the injected graph read protocol, immutable request/outcome values, clock/deadline/cancellation abstraction and safe telemetry sink in `src/data_platform/layer4/graph_retriever/application/ports.py` without exposing L3 or Neo4j types.
- [X] T021 [A] Implement validate -> capability gate -> map -> one bounded read -> atomic topology admission -> candidate result in `src/data_platform/layer4/graph_retriever/application/retrieve_graph.py` after T020, including bounded retry, honest status mapping and zero fill-results fan-out.
- [X] T022 [P] [T] Add application tests for context/policy/binding/directive coherence, unsupported routes/obligations, deadline-before-work and zero graph calls on every pre-call terminal state in `tests/layer4/unit/graph_retriever/test_context_and_policy_gates.py`.
- [X] T023 [P] [T] Add application tests for exact one-call NEIGHBORS/PATH, reverse orientation, READY-empty NO_MATCH, full producer status fidelity and REQUIRED/OPTIONAL handling in `tests/layer4/unit/graph_retriever/test_retrieve_graph.py`.
- [X] T024 [P] [T] Add atomic response tests for mixed snapshot, revoked/historical-in-CURRENT, wrong checksum/type, orphan/cycle/duplicate path, over-limit response and missing evidence in `tests/layer4/unit/graph_retriever/test_response_integrity.py`.
- [X] T025 [P] [T] Add fake-clock tests for retryable store failure, non-retryable auth/tenant/policy/token/checksum/cursor errors, original deadline exhaustion, cancellation, late results and bounded counters in `tests/layer4/unit/graph_retriever/test_deadline_retry_and_cancellation.py`.

**Checkpoint A**: use case is fully testable through injected fake public ports but cannot be
advertised real-ready while any T001 producer gate is unresolved.

## Phase 4 - Public-contract adapters

- [X] T026 [P] [I] Implement the M02 plan adapter requiring tagged family, exact anchor/target, type allowlists, direction, necessity, failure and budget without inference in `src/data_platform/layer4/graph_retriever/adapters/m02_plan.py` after T003 and T010-T015.
- [X] T027 [P] [I] Implement the M08 server-owned context adapter preserving policy checksum, history permission and every mandatory obligation, returning FILTER_UNSUPPORTED on lossy mapping in `src/data_platform/layer4/graph_retriever/adapters/m08_context.py` after T003 and T011-T012.
- [X] T028 [I] Implement the L3-M03 public V1 selector/request translator, status/exception normalizer, response mapper and request-scoped binding validation in `src/data_platform/layer4/graph_retriever/adapters/l3_graph.py` after T020 and T026-T027; import only `data_platform.layer3.knowledge_graph.public.v1`.
- [X] T029 [P] [T] Add M02 adapter tests for missing/contradictory directive, exact NEIGHBORS/PATH mapping, STEP_OUTPUT anchors, unsupported DocumentMention-to-Order and no text inference in `tests/layer4/unit/graph_retriever/test_m02_plan_adapter.py`.
- [X] T030 [P] [T] Add M08 adapter tests for organization/purpose/policy equality, PINNED permission/reason, every obligation proof, narrowing and zero-call lossy mappings in `tests/layer4/security/graph_retriever/test_authorization_mapping.py`.
- [X] T031 [P] [T] Add L3 adapter tests for CURRENT manifest-checksum token, exact PINNED identity, directions/types/bounds, all public statuses, authorization exceptions and no response-field invention in `tests/layer4/unit/graph_retriever/test_l3_graph_adapter.py`.
- [X] T032 [P] [T] Add producer contract tests for graph result shape, request-scoped attestation, node artifact incompleteness, edge-evidence absence and public-only identity preservation in `tests/layer4/contract/graph_retriever/test_l3_graph_consumer.py`.

**Checkpoint I**: adapters consume public DTOs only; M05 owns no migration/store. Local fakes are
allowed, but real capability stays disabled until T001 producer contracts and real tests pass.

## Phase 5 - Module and composition surface

- [X] T033 [P] [S] Export reviewed M05 public/application factories and no domain/adapter internals from `src/data_platform/layer4/graph_retriever/__init__.py`.
- [X] T034 [P] [S] Document ownership, DRAFT contracts, disabled-by-default gates, topology/evidence semantics, operations, rollback and blockers in `src/data_platform/layer4/graph_retriever/README.md`.
- [X] T035 [S] Add a disabled-by-default `GraphRetrieverFacade` with injected graph port, capability proofs, clock, cancellation and telemetry in `src/data_platform/layer4/graph_retriever/composition.py` after T021 and T026-T028.
- [X] T036 [S] Wire M05 into the Layer 4 composition root only behind explicit accepted producer-capability flags in `src/data_platform/layer4/composition.py` after T035; keep GRAPH unavailable when any required dependency is absent.
- [X] T037 [T] Add composition tests proving default-disabled behavior, injection, zero call without capability, exact one call with accepted fixture and no HTTP/worker/database side route in `tests/layer4/integration/graph_retriever/test_composition.py`.

**Checkpoint S**: local composition advertises no real GRAPH availability by default. No API,
worker, database, cache or migration is added.

## Phase 6 - Required verification suites

- [X] T038 [P] [T] Add architecture tests forbidding Pydantic/frameworks in domain and forbidding L2, L3 application/domain/infrastructure/repository, Neo4j, Cypher, ORM, SQL, raw source, HTTP and worker imports in `tests/layer4/architecture/graph_retriever/test_module_boundaries.py`.
- [X] T039 [P] [T] Add security negatives for forged/cross-tenant context, denied asset/source/document/classification/field/row/purpose, first-denied traversal, non-enumerating counts and zero broad calls in `tests/layer4/security/graph_retriever/test_authorization_and_isolation.py`.
- [X] T040 [P] [T] Add query/token/PII/denied-ID/topology/Cypher/DSN/secret canaries across errors, logs and telemetry plus prompt/Cypher injection tests in `tests/layer4/security/graph_retriever/test_redaction_and_injection.py`.
- [X] T041 [P] [T] Add cursor-disabled, tamper, cross-principal/purpose/policy/tenant/snapshot/query reuse, invalid-no-reset and PATH-cursor rejection tests in `tests/layer4/security/graph_retriever/test_cursor_binding.py`.
- [X] T042 [P] [T] Add local fake-port acceptance coverage for L4-M05-AC01 through AC18 including typed paths, reverse traversal, unsupported route, ambiguity, snapshot corruption, PINNED, statuses, evidence gap, revoke and deterministic replay in `tests/layer4/integration/graph_retriever/test_cp04_local_candidate.py`.
- [X] T043 [P] [T] Add a bounded local benchmark for 100 paths at depth 3, atomic topology validation, candidate identity/dedupe and cold/warm p50/p95 without real-serving claims in `tests/layer4/performance/graph_retriever/test_local_validation_latency.py`.
- [X] T044 [P] [T] Add M05-to-M06/M07 handoff tests proving exact graph identity, stored direction/orientation, node pointers, EDGE_POINTER_MISSING, no invented citation/inverse/fact confidence in `tests/layer4/integration/graph_retriever/test_m06_m07_handoff.py`.
- [ ] T045 [T] After M02 tagged directive and M08/M04 binding/filter contracts are accepted, add real producer-consumer tests for exact CURRENT/PINNED mapping, history permission, every supported filter proof and standardized DENIED outcome in `tests/layer4/integration/graph_retriever/test_real_producer_contracts.py`; do not add skip/xfail placeholders early.
- [ ] T046 [T] After T045 and L3-CP05 prerequisites, add real Neo4j NEIGHBORS/PATH tests for Customer->Order->TicketComplaint and DocumentMention->Customer, exact membership, direction, tenant isolation, v1/v2/revoke and projection lag in `tests/layer4/integration/graph_retriever/test_real_neo4j_graph_retrieval.py`.
- [ ] T047 [T] After T046, add real malformed/orphan/checksum conflict, store outage, bounded retry, restart/recovery and current-head race tests in `tests/layer4/integration/graph_retriever/test_graph_recovery_and_races.py`.
- [ ] T048 [T] After T046-T047, add locked real depth 1-3 latency benchmark with path counts, cold/warm p50/p95, environment/server/driver versions and one immutable SHA in `tests/layer4/performance/graph_retriever/test_real_graph_latency.py`.
- [ ] T049 [T] After T044-T048 and accepted M06/M07 composition, add real M01 -> M02 -> M05 -> M06 -> M07 slice with M08 PRE/POST, evidence gap/full lineage, REQUIRED/OPTIONAL, midflight revoke and bounded latency in `tests/layer4/e2e/graph_retriever/test_cp05_graph_composition.py`.

**Checkpoint T**: T038-T044 establish local candidate only. T045-T049 are externally blocked and
must not be replaced with skipped, xfailed, in-memory or synthetic evidence.

## Phase 7 - Evidence and checkpoint truth

- [X] T050 [E] Run schema/example validation and M05 unit/contract/security/architecture/local integration/performance lanes, recording SHA, dirty state, commands, results, skips and blockers in `integration/layer4/evidence/CP04/l4-m05-local-candidate.md`; label local PASS/integration BLOCKED when real gates are absent.
- [ ] T051 [E] After T045-T048 pass on one immutable SHA, record real producer contracts, L3-M04 authority, Neo4j paths, isolation, recovery, latency and remaining blockers in `integration/layer4/evidence/CP04/l4-m05-real-graph-retrieval.md`.
- [ ] T052 [E] After T044/T049, record M05-to-M06/M07 identity, direction, evidence-completeness and no-inference proof in `integration/layer4/evidence/CP05/l4-m05-graph-evidence-handoff.md`.
- [X] T053 [T] Run formatting, lint, mypy, architecture, contract verification and full pytest without `--no-cov`, recording exact output/failures/skips/coverage in `integration/layer4/evidence/CP06/l4-m05-quality-gates.md`.
- [X] T054 [E] Update requirement -> code -> test -> evidence links and actual local/real readiness in `specs/022-l4-m05-knowledge-graph-retriever/traceability.md` after T050-T053.
- [X] T055 [E] Register only implemented DRAFT M05 contracts, schema hashes and reviewed compatibility evidence in `integration/layer4/contract-registry.md`; never call fake capability published/available.
- [X] T056 [E] Update L4-M05 blockers, corrective tasks, retest date and evidence links in `integration/layer4/checkpoints.md` from one SHA; keep CP04/05/06 BLOCKED unless every real gate passed.

## Dependencies and parallel work

- T001 blocks executable capability claims. T002 may run in parallel; T003 depends on T001-T002.
  T004-T006 may parallelize after T003; T007 validates compatibility; T008 closes C0.
- T009-T012 are parallel. T013 depends on T010; T014 on T010-T013; T015 on T009-T014.
  T016-T019 may parallelize after their corresponding files exist.
- T020 depends on domain checkpoint. T021 depends on T020/T009-T015. T022-T025 are parallel after
  T021 and relevant fakes exist.
- T026/T027 are parallel. T028 depends on T020/T026/T027. T029-T032 parallelize by adapter/test file.
- T033/T034 are parallel. T035 depends on T021/T026-T028; T036 on T035; T037 follows T036.
- T038-T044 may parallelize after surface completion and remain local evidence only.
- T045 is externally blocked by accepted producers; T046 depends on T045/L3-CP05; T047 on T046;
  T048 on T046-T047; T049 on T044-T048 and accepted M06/M07.
- T050 follows local suites; T051 follows real CP04; T052 follows handoff/E2E; T053 runs enabled
  full gates; T054-T056 are evidence-last and reflect actual results only.

## Requirement and acceptance coverage

| Requirements | Acceptance | Implementation tasks | Test/evidence tasks |
| --- | --- | --- | --- |
| FR01-FR03 | AC01, AC04, AC05, AC11, AC18 | T002-T003, T010, T015, T021, T026 | T005-T007, T016, T022-T023, T029, T042, T050 |
| FR04-FR05 | AC07, AC08 | T001, T011, T021, T026-T028 | T007, T016, T024, T029-T032, T045-T046, T050-T051 |
| FR06 | AC09, AC10 | T012, T021, T027 | T017, T022, T030, T039, T042, T045-T046, T050-T051 |
| FR07, FR13-FR14 | AC14 | T009, T015, T021, T028 | T019, T023, T025, T031-T032, T042, T047, T050-T051 |
| FR08-FR10, FR12 | AC01-AC03, AC06, AC12-AC13 | T010, T013-T015, T021, T028 | T018-T019, T023-T024, T031-T032, T042-T048 |
| FR11 | AC03, AC16 | T001, T014, T021, T028 | T019, T024, T032, T042, T044, T049, T052 |
| FR15 | AC15 | T001, T012, T021, T028 | T017, T025, T031, T041-T042, T045-T047, T050-T051 |
| FR16 | AC17 | T011-T015, T021, T027-T028 | T019, T022-T025, T030-T031, T039, T047, T049, T052 |
| FR17 | AC09, AC18 | T009-T010, T020-T021, T027-T028, T034 | T038-T042, T045-T050, T053 |
| FR18 | all | T001, T034-T036 | T043-T056 |

## Done when

- [ ] Every task has an ID, architecture label, action and exact path.
- [ ] Contract checkpoint is machine-verifiable before consumers.
- [ ] Domain precedes use case, ports precede adapters, and evidence is last.
- [ ] No M05 database, migration, cache, API or worker task exists because M05 owns none.
- [ ] No skipped/xfail/synthetic test counts as real checkpoint evidence.
- [ ] All FR01-FR18 and AC01-AC18 map to implementation, tests and evidence.
- [ ] DRAFT contracts are never described as published/runtime-ready.
- [ ] Local candidate, real CP04, CP05 and CP06 evidence remain separated.
