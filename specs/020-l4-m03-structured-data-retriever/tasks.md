---
description: "Dependency-ordered implementation tasks for L4-M03 Structured Data Retriever"
---

# Tasks: L4-M03 - Structured Data Retriever

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`,
`traceability.md`, and `.specify/memory/constitution.md`.
**Rule**: Contract -> Domain -> Application/Ports -> Infrastructure/Adapters -> Surface -> Tests -> Evidence.
**Baseline**: `d6b22672ce6507909dcd849433b5f59c9a441020`.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 - Contract checkpoint

- [x] T001 [C] Record the M02 tagged structured directive, full CURRENT projection binding, M08 obligation mapping, L3 PRE_LIMIT_PAGE proof, receipt/projection echo, cursor ownership, GET_ENTITY include semantics, relation direction, page ordering, and safe-error owner decisions in `specs/020-l4-m03-structured-data-retriever/contracts/producer-dependencies.md` without changing another module's contract from M03.
- [x] T002 [P] [C] Define strict shared V1 identifiers, versioned references, classifications, filter dimensions, safe errors, bounds, and unknown-field rejection in `src/data_platform/layer4/structured_retriever/public/v1/common.py`.
- [x] T003 [C] Define `StructuredExecutionRequestV1`, the six tagged structured directives, full snapshot binding, capability proof, execution budget, `StructuredEvidenceHitV1`, typed payloads, seven field states, normalized values, and `StructuredRetrievalResultV1` in `src/data_platform/layer4/structured_retriever/public/v1/retrieval.py` after T001-T002.
- [x] T004 [P] [C] Export only the reviewed M03 V1 public surface from `src/data_platform/layer4/structured_retriever/public/v1/__init__.py` and keep all contracts DRAFT/capability-disabled.
- [x] T005 [P] [T] Add JSON Schema syntax, schema/Pydantic parity, unknown-major, unknown-field, bound, discriminated-union, and example validation tests in `tests/layer4/contract/structured_retriever/test_v1_schema_parity.py`.
- [x] T006 [P] [T] Add request/result/example contract tests covering successful exact entity, zero-call unsupported filter, contradictory status/error, over-limit items, and strict safe-error grammar in `tests/layer4/contract/structured_retriever/test_public_contracts_v1.py`.
- [x] T007 [T] Add producer/consumer compatibility tests that prove M03 refuses current M02 steps without `StructuredQueryDirectiveV1` or `projection_version`, refuses lossy M08 obligations, and consumes only L3-M01 public V1 DTOs in `tests/layer4/contract/structured_retriever/test_producer_consumer_compatibility.py`.
- [x] T008 [E] Record the reviewed DRAFT compatibility decision, unresolved producer owners, blocked executable capability, schema hashes, commands, and results in `integration/layer4/evidence/CP00/l4-m03-contract-and-design.md`; do not mark L4-CP00 PASS unless every required producer accepts the decision.

**Checkpoint C0**: T001-T008 complete; schemas are machine-verifiable; M03 contracts remain DRAFT;
producer gaps are explicit. T009 onward may begin only after this checkpoint is reviewed. Executable
adapter/composition tasks remain capability-disabled until the producer dependencies in T001 pass.

## Phase 2 - Framework-free domain

- [x] T009 [P] [D] Implement owner-prefixed reason codes, terminal status enum, retryability, integrity/capability exceptions, and non-sensitive messages in `src/data_platform/layer4/structured_retriever/domain/errors.py`.
- [x] T010 [P] [D] Implement immutable organization, policy, plan/step, budget, full binding, query directive, item identity, checksum, classification, field-state, normalized-value, and reference values in `src/data_platform/layer4/structured_retriever/domain/values.py`.
- [x] T011 [P] [D] Implement dimension-by-dimension SUPPORTED/UNSUPPORTED/UNPROVEN/NOT_READY capability decisions, PRE_LIMIT_PAGE enforcement, selector/query/allowlist coverage, and narrowing limit calculation in `src/data_platform/layer4/structured_retriever/domain/capabilities.py`.
- [x] T012 [D] Implement the ephemeral execution context/state machine, one-call/one-page budget, necessity/on-failure coherence, deadline/cancellation terminal transitions, and no cursor initial profile in `src/data_platform/layer4/structured_retriever/domain/execution.py` after T009-T011.
- [x] T013 [D] Implement typed record/document/entity/member/relation/fact hit values, lossless seven-state mapping, recursive normalized values, artifact/membership binding, and `UNVERIFIED_REFERENCE` lineage state in `src/data_platform/layer4/structured_retriever/domain/hits.py` after T010.
- [x] T014 [D] Implement deterministic safe canonicalization for set-like authority/capability values and page-local hit identity without reordering producer pages or hashing protected payload in `src/data_platform/layer4/structured_retriever/domain/canonicalization.py` after T010-T013.
- [x] T015 [P] [T] Add domain tests for identifiers, budgets, full bindings, directive invariants, six query shapes, and forbidden cursor profile in `tests/layer4/unit/structured_retriever/test_values_and_execution.py`.
- [x] T016 [P] [T] Add capability tests for every filter dimension, PRE_LIMIT_PAGE proof, query/selector/allowlist coverage, narrowing limits, zero-call decisions, and mixed-classification blocking in `tests/layer4/unit/structured_retriever/test_capability_decisions.py`.
- [x] T017 [P] [T] Add hit/field/value property tests for all seven states, EMPTY subtypes, MONEY/currency, QUANTITY/unit, DECIMAL/DATE precision, recursive ARRAY/OBJECT bounds, accepted facts, member decisions, relation endpoints, and document locators in `tests/layer4/unit/structured_retriever/test_hits_and_field_states.py`.
- [x] T018 [P] [T] Add deterministic canonicalization and producer-page-order tests with permuted incidental set/map input in `tests/layer4/unit/structured_retriever/test_determinism.py`.

**Checkpoint D**: framework-free domain passes without Pydantic, L3 internals, database libraries or
network access. T019 depends on T009-T014; T015-T018 can run in parallel after their named files exist.

## Phase 3 - Application and ports

- [x] T019 [A] Define the injected public curated read protocol, clock/deadline/cancellation abstraction, and immutable call outcome required by the use case in `src/data_platform/layer4/structured_retriever/application/ports.py` without exposing ORM, SQL or L3 infrastructure types.
- [x] T020 [A] Implement context coherence validation, capability gating, one request translation, effective limit/timeout, exactly-one-call execution, atomic response validation, status/necessity mapping, late-result discard, and typed-hit result assembly in `src/data_platform/layer4/structured_retriever/application/retrieve_structured.py` after T019.
- [x] T021 [P] [T] Add application tests for zero-call invalid context, six directives, exact call counts, no hidden include fan-out, limit/deadline clamping, no search-until-found, cancellation, late result discard, and deterministic page mapping in `tests/layer4/unit/structured_retriever/test_retrieve_structured.py`.
- [x] T022 [P] [T] Add the complete L3 status/error and REQUIRED/OPTIONAL matrix, including contradictory non-OK items and OK-with-error integrity failure, in `tests/layer4/unit/structured_retriever/test_status_and_necessity.py`.
- [x] T023 [P] [T] Add atomic envelope/item validation tests for wrong organization/correlation/scope/manifest/checksum/membership/artifact/query identity and over-limit responses in `tests/layer4/unit/structured_retriever/test_response_integrity.py`.

**Checkpoint A**: the use case is fully testable with an injected fake public port; it still must not
be composed as available while T001 producer gates remain unresolved.

## Phase 4 - Public-contract adapters

- [x] T024 [P] [I] Implement the M02 plan/step/directive/full-binding adapter with strict contradiction detection and no query-family inference in `src/data_platform/layer4/structured_retriever/adapters/m02_step.py` after T003 and T010.
- [x] T025 [P] [I] Implement the M08 server-owned context adapter that preserves policy checksum and every mandatory obligation, rejecting any lossy projection to L3 authorization in `src/data_platform/layer4/structured_retriever/adapters/m08_context.py` after T003 and T011.
- [ ] T026 [I] Implement the L3-M01 public V1 request/visibility/query translator, response/error translator, membership/artifact/query validator, and lossless body-to-hit mapper in `src/data_platform/layer4/structured_retriever/adapters/l3_curated.py` after T019, T024, and T025; import only `layer3.curated_store.public.v1`.
- [ ] T027 [P] [T] Add adapter tests for one-to-one six-query translation, full CURRENT/PINNED visibility, initial cursor rejection, effective limits, and missing/contradictory M02 directive/full binding in `tests/layer4/unit/structured_retriever/test_m02_and_l3_adapters.py`.
- [ ] T028 [P] [T] Add authorization adapter tests for organization/purpose/policy equality, mandatory obligation preservation, field/classification/row/source gaps, and zero-call lossy mappings in `tests/layer4/security/structured_retriever/test_authorization_mapping.py`.
- [ ] T029 [P] [T] Add item-family golden tests proving exact type/state/reference preservation and no answer-confidence conversion in `tests/layer4/unit/structured_retriever/test_l3_item_mapping.py`.

**Checkpoint I**: adapters consume public DTOs only. No M03 migration exists. T026 cannot be treated as
runtime-ready until accepted M02/M08/L3 contracts satisfy T001.

## Phase 5 - Module and composition surface

- [x] T030 [P] [S] Export the reviewed M03 application/public factory surface and no internals from `src/data_platform/layer4/structured_retriever/__init__.py`.
- [x] T031 [P] [S] Document ownership, DRAFT contracts, disabled-by-default capability, failure semantics, operations, rollback, and current blockers in `src/data_platform/layer4/structured_retriever/README.md`.
- [x] T032 [S] Add a disabled-by-default `StructuredRetrieverFacade` factory with injected curated port, accepted capability proof, clock and cancellation dependencies in `src/data_platform/layer4/structured_retriever/composition.py` after T020 and T024-T026.
- [x] T033 [S] Wire M03 into the Layer 4 composition root only behind explicit accepted producer-capability flags and keep real structured execution disabled when any T001 dependency is absent in `src/data_platform/layer4/composition.py` after T032.
- [ ] T034 [P] [T] Add composition tests proving default-disabled behavior, explicit dependency injection, no call when producer capability is absent, one call when a fully accepted fixture is supplied, and no HTTP/worker side route in `tests/layer4/integration/structured_retriever/test_composition.py`.

**Checkpoint S**: local composition exists but advertises no real availability until producer and
real-target gates pass. No API endpoint, worker, database or management surface is added.

## Phase 6 - Required verification suites

- [x] T035 [P] [T] Add architecture tests forbidding L3 internal/application/infrastructure/repository/ORM/SQL imports, direct database access, Layer 2/raw source access, and framework dependencies in `tests/layer4/architecture/structured_retriever/test_module_boundaries.py`.
- [ ] T036 [P] [T] Add security negatives for forged/cross-tenant context, mixed field classifications, denied asset/source/row/field/classification, payload/error/log canaries, and non-enumerating errors in `tests/layer4/security/structured_retriever/test_fail_closed_and_redaction.py`.
- [ ] T037 [P] [T] Add initial cursor-disabled and future binding contract tests for changed tenant/policy/principal/purpose/filter/manifest, invalid cursor no-reset, and no page mixing in `tests/layer4/security/structured_retriever/test_cursor_binding.py`.
- [ ] T038 [P] [T] Add local fake-port acceptance coverage for L4-M03-AC01 through AC18, including C/O/T, PARTIAL, v1-to-v2, revoked, locator-unverified, exact miss, all statuses, budgets and deterministic replay in `tests/layer4/integration/structured_retriever/test_cp02_local_candidate.py`.
- [ ] T039 [P] [T] Add a locked 100-hit mapper/capability benchmark that records p50/p95, call/page counts and excludes real-serving claims in `tests/layer4/performance/structured_retriever/test_mapper_latency.py`.
- [ ] T040 [T] After T001 producer dependencies and an isolated PostgreSQL target are accepted, add real producer-consumer tests for >501 exact matches, first-ten-denied/eleventh-allowed pre-limit filtering, stable pages, CURRENT/PINNED/PARTIAL/revoked membership, receipt/projection tampering, artifact integrity and cursor context in `tests/layer4/integration/structured_retriever/test_real_postgresql_curated_read.py`; do not add skip/xfail placeholders before the prerequisites exist.
- [ ] T041 [T] After T040, add the real M02 -> M03 -> M06 -> M07 slice with M08 PRE/POST, exact Customer/Order/Ticket, Mongo record/PDF mention, snapshot pin, reference handoff, REQUIRED/OPTIONAL failure and citation verification in `tests/layer4/e2e/structured_retriever/test_cp02_structured_lineage.py`.
- [ ] T042 [T] After T040-T041, add real v1-to-v2, midflight revoke/policy change, deadline/cancellation, wrong-page binding, retry/restart, and late-result race tests in `tests/layer4/integration/structured_retriever/test_snapshot_cursor_races.py`.
- [ ] T043 [T] After T040-T042, add the locked-corpus real read benchmark for warm structured p50/p95, unauthorized-read count, calls/pages/rows and environment metadata in `tests/layer4/performance/structured_retriever/test_real_structured_latency.py`.

**Checkpoint T**: T035-T039 establish only a local candidate. T040-T043 are explicitly blocked until
accepted producer contracts and real targets exist; they must not be replaced with skipped tests.

## Phase 7 - Evidence and checkpoint truth

- [ ] T044 [E] Run schema/example validation, M03 unit/contract/security/architecture/local integration/performance lanes and capture exact SHA, dirty state, commands, results, skips and remaining producer blockers in `integration/layer4/evidence/CP02/l4-m03-local-candidate.md`; label it `local candidate PASS; integration BLOCKED` when real gates are absent.
- [ ] T045 [E] After T040-T043 pass on one immutable SHA, record real PostgreSQL/L3-M04/M08/M02/M06/M07 environment, fixtures, manifest/receipt/projection, commands/results, >501 and denied-first proofs, races and measured latency in `integration/layer4/evidence/CP02/l4-m03-real-structured-retrieval.md`.
- [ ] T046 [E] Run formatting, lint, mypy, architecture, contract verification and full pytest without `--no-cov`, then record exact outputs, failures/skips and coverage in `integration/layer4/evidence/CP06/l4-m03-quality-gates.md`.
- [ ] T047 [E] Update requirement -> code -> test -> evidence links and actual readiness without changing unresolved requirements in `specs/020-l4-m03-structured-data-retriever/traceability.md` after T044-T046.
- [x] T048 [E] Register only implemented DRAFT M03 contracts and their compatibility evidence in `integration/layer4/contract-registry.md`; never describe DRAFT as published/available.
- [x] T049 [E] Update L4-M03 rows, blockers, corrective tasks, retest date and evidence links in `integration/layer4/checkpoints.md` using actual results from one SHA; keep CP02/CP06 BLOCKED unless every mandatory real gate passed.

## Dependencies and parallel work

- T001 blocks any executable adapter/composition claim. T002 can run in parallel with T001; T003
  depends on both. T004-T007 may parallelize by file after T003; T008 closes C0.
- T009-T011 are parallel. T012 depends on all three; T013 depends on T010; T014 depends on T010-T013.
  Domain tests T015-T018 are parallel after their named domain dependencies.
- T019 depends on domain checkpoint. T020 depends on T019 and domain values. T021-T023 are parallel
  after T020.
- T024 and T025 are parallel. T026 depends on T019, T024 and T025. T027-T029 are parallel after the
  relevant adapter exists.
- T030-T031 are parallel. T032 depends on T020/T024-T026; T033 depends on T032; T034 follows T033.
- T035-T039 are parallel after surface completion and form local evidence only.
- T040 is externally blocked by T001 producer acceptance and real PostgreSQL/L3-M04 capability.
  T041 depends on T040; T042 depends on T040-T041; T043 depends on T040-T042.
- T044 follows local suites. T045 follows real suites. T046 follows all enabled gates. T047-T049 are
  evidence-last and use actual results; registry/checkpoint updates must never anticipate success.

## Requirement and acceptance coverage

| Requirements | Acceptance criteria | Implementation tasks | Test/evidence tasks |
| --- | --- | --- | --- |
| FR01, FR05 | AC01, AC10 | T010, T012, T020, T025 | T021, T028, T036, T044-T045 |
| FR02, FR03, FR14 | AC02, AC03, AC17 | T001, T003, T024, T026 | T005-T007, T027, T035, T038 |
| FR04 | AC11, AC12 | T011, T020, T025-T026 | T016, T028, T036, T040, T045 |
| FR06, FR07, FR12, FR15 | AC07-AC09 | T010, T020, T024, T026 | T023, T027, T038, T040-T042 |
| FR08, FR09, FR24 | AC01, AC03, AC15 | T012, T019-T020 | T015, T021, T038-T043 |
| FR10 | AC13 | T001, T003, T012 | T005, T027, T037, T040-T042 |
| FR11, FR13 | AC09, AC10, AC14 | T020, T026 | T006, T022-T023, T029, T038 |
| FR16, FR17 | AC05, AC06 | T010, T013, T026 | T017, T029, T038 |
| FR18, FR19 | AC03, AC04, AC16 | T013, T020, T026 | T017, T029, T038, T041 |
| FR20, FR21 | AC14 | T009, T012, T020 | T006, T022, T038, T041 |
| FR22 | AC10, AC11, AC13 | T009, T020, T025-T026 | T028, T036-T037, T044-T046 |
| FR23 | AC18 | T014, T020 | T018, T021, T038-T039, T043 |
| FR25 | AC01-AC18 | T002-T004, T019, T024-T026, T030-T033 | T005-T007, T035, T046-T049 |

## Done when

- [ ] Every task has an ID, architecture label, action and exact path.
- [ ] Contract checkpoint is machine-verifiable before implementation consumers.
- [ ] Domain precedes use case, ports precede adapters, and evidence is last.
- [ ] No M03 database/migration/API/worker task exists because the module owns none.
- [ ] No skipped/xfail test is counted as evidence.
- [ ] All FR01-FR25 and AC01-AC18 map to implementation, tests and evidence.
- [ ] DRAFT contracts are never described as published or runtime-ready.
- [ ] Local candidate, real CP02 and CP06 evidence remain explicitly separated.
