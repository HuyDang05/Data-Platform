---
description: "Dependency-ordered implementation tasks for L4-M02 Retrieval Planner & Router"
---

# Tasks: L4-M02 — Retrieval Planner & Router

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, `traceability.md`
**Owner**: Layer 4 M02
**Rule**: Contract → Domain → Application/Ports → Infrastructure/Adapters → Surface → Tests → Evidence.

## Format

`- [X] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Define strict shared V1 identifiers, checksums, enums, version references, safe diagnostics and contract base values in `src/data_platform/layer4/retrieval_planner/public/v1/common.py`.
- [X] T002 [C] Define immutable `PlanningRequestV1`, `PlanningDecisionV1`, `RetrievalPlanV1`, step, binding, filter, capability, profile and budget DTOs with cross-field validation in `src/data_platform/layer4/retrieval_planner/public/v1/planning.py` (FR01, FR14-FR17, FR22).
- [X] T003 [C] Export only the reviewed L4-M02 V1 public surface and contract identifiers from `src/data_platform/layer4/retrieval_planner/public/v1/__init__.py`.
- [X] T004 [P] [T] Add Pydantic-to-JSON-Schema parity and strict unknown-field/unknown-major tests in `tests/layer4/contract/retrieval_planner/test_v1_schema_parity.py` (FR01, FR22).
- [X] T005 [P] [T] Validate all design examples, PLANNED/non-plan exclusivity and stable reason-code grammar in `tests/layer4/contract/retrieval_planner/test_planning_examples_v1.py` (FR17, FR22; AC01, AC02, AC06).
- [X] T006 [P] [T] Add M01/M08/M03-M07 consumer-shape compatibility fixtures without importing their internals in `tests/layer4/contract/retrieval_planner/test_consumer_compatibility.py` (FR20, FR22).
- [X] T007 [P] [T] Add public-export and forbidden-private-import contract assertions in `tests/layer4/contract/retrieval_planner/test_public_surface_v1.py` (FR20).
- [X] T008 [C] Register all M02 DRAFT V1 contracts, producers, consumers, compatibility rules and unresolved producer blockers in `integration/layer4/contract-registry.md`.

**Checkpoint C0**: T001-T008 pass review and machine verification before any domain/application task is accepted. Contracts remain DRAFT; no runtime capability is enabled.

## Phase 2 — Framework-free domain

- [X] T009 [D] Define M02 domain exceptions and stable terminal/warning reason codes in `src/data_platform/layer4/retrieval_planner/domain/errors.py` (FR17, FR21).
- [X] T010 [P] [D] Define framework-free query kinds, modes, typed exact anchors, version references, snapshot bindings and rule-set identity in `src/data_platform/layer4/retrieval_planner/domain/values.py` (FR01-FR04, FR14).
- [X] T011 [P] [D] Implement authorized/client filter normalization, deterministic intersection and denied-value elimination in `src/data_platform/layer4/retrieval_planner/domain/filters.py` (FR13; AC08, AC09).
- [X] T012 [P] [D] Implement capability/profile states, supported-filter coverage and exact root/model/vocabulary compatibility in `src/data_platform/layer4/retrieval_planner/domain/capabilities.py` (FR06-FR09, FR12).
- [X] T013 [P] [D] Implement DRAFT V1 finite caps, effective-limit calculation and deterministic deadline allocation in `src/data_platform/layer4/retrieval_planner/domain/budgets.py` (FR15; AC13).
- [X] T014 [D] Define immutable retrieval step values, modality-specific inputs/outputs, necessity and failure invariants in `src/data_platform/layer4/retrieval_planner/domain/steps.py` (FR05-FR10, FR12, FR16).
- [X] T015 [D] Define immutable plan/decision aggregates and all-or-nothing validation in `src/data_platform/layer4/retrieval_planner/domain/plans.py` (FR01, FR12, FR14-FR17).
- [X] T016 [D] Implement safe canonical serialization, stable modality/scope ordering, step IDs and plan fingerprints that exclude raw/denied values in `src/data_platform/layer4/retrieval_planner/domain/canonicalization.py` (FR19, FR21; AC14).
- [X] T017 [D] Implement the closed versioned routing rule table for STRUCTURED, LINEAGE, text modes, GRAPH, AUTO minimality, explicit HYBRID no-degrade and unsupported order-mention path in `src/data_platform/layer4/retrieval_planner/domain/rules.py` (FR02-FR12; AC01-AC07, AC12).
- [X] T018 [P] [T] Add exact-anchor, query-kind, binding equality and missing/unknown/redacted identity unit tests in `tests/layer4/unit/retrieval_planner/test_values.py` (FR01, FR03, FR04, FR14; AC03, AC10, AC11, AC16).
- [X] T019 [P] [T] Add filter subset/property tests proving broader client filters never widen authority and denied canaries disappear before diagnostics in `tests/layer4/unit/retrieval_planner/test_filters.py` (FR13; AC08, AC09).
- [X] T020 [P] [T] Add capability/filter coverage, profile mismatch and selector-mode unit tests in `tests/layer4/unit/retrieval_planner/test_capabilities.py` (FR06-FR09, FR12; AC06, AC07, AC12).
- [X] T021 [P] [T] Add boundary, clamp/fail and impossible-deadline allocation tests for every V1 cap in `tests/layer4/unit/retrieval_planner/test_budgets.py` (FR15; AC13).
- [X] T022 [P] [T] Add closed-rule priority, AUTO minimality, explicit-mode fidelity and REQUIRED/OPTIONAL classification tests in `tests/layer4/unit/retrieval_planner/test_rules.py` (FR02-FR12; AC01-AC07, AC12).
- [X] T023 [T] Add DAG cycle/orphan/cardinality/output-kind, stable ordering and aggregate invariant tests in `tests/layer4/unit/retrieval_planner/test_plans.py` (FR12, FR14-FR16, FR19; AC04, AC05, AC10, AC14).

**Checkpoint D**: domain tests prove framework-free deterministic invariants; no adapter, store or transport is needed.

## Phase 3 — Application and ports

- [X] T024 [A] Define application input context, rule/canonicalizer abstractions and no-I/O planner protocol in `src/data_platform/layer4/retrieval_planner/application/ports.py` (FR20).
- [X] T025 [A] Implement the validate → intersect → classify → capability-check → rule-select → budget → DAG → canonicalize use case in `src/data_platform/layer4/retrieval_planner/application/plan_retrieval.py` (FR01-FR19, FR21).
- [X] T026 [P] [T] Add application validation-order and fail-closed zero-plan tests in `tests/layer4/unit/retrieval_planner/test_plan_retrieval_validation.py` (FR01, FR13-FR18; AC08, AC09, AC11, AC13, AC15).
- [X] T027 [P] [T] Add exact, relationship, provenance, text and AUTO application routing tests in `tests/layer4/unit/retrieval_planner/test_plan_retrieval_routes.py` (FR02-FR12; AC01-AC07, AC12).
- [X] T028 [P] [T] Add terminal decision owner/retryability/safe-diagnostic mapping tests in `tests/layer4/unit/retrieval_planner/test_planning_decisions.py` (FR04, FR07-FR09, FR12, FR17, FR21; AC02, AC03, AC06, AC07, AC11-AC13, AC16).

**Checkpoint A**: the use case is fully executable against immutable in-memory contexts and returns only a validated V1 plan or typed non-plan.

## Phase 4 — Public-context adapters

- [X] T029 [P] [I] Implement translation from accepted M08 server-owned context into M02 authorized values without widening filters in `src/data_platform/layer4/retrieval_planner/adapters/authorized_context.py` (FR01, FR13, FR20).
- [X] T030 [P] [I] Implement translation from accepted L3-M04 head/receipt facts into exact M02 bindings, rejecting incomplete/ineligible/mixed bindings in `src/data_platform/layer4/retrieval_planner/adapters/snapshot_context.py` (FR01, FR14, FR20).
- [X] T031 [P] [I] Implement translation from approved L3/profile metadata into modality/filter/profile descriptors while gating absent roots and CURRENT graph token mismatch in `src/data_platform/layer4/retrieval_planner/adapters/capability_profile.py` (FR06-FR09, FR20).
- [X] T032 [P] [T] Add M08 context spoof, narrowing and unsupported row/field/source obligation adapter tests in `tests/layer4/unit/retrieval_planner/test_authorized_context_adapter.py` (FR01, FR13, FR18, FR21; AC08, AC09, AC15).
- [X] T033 [P] [T] Add M04 CURRENT/PINNED, receipt/checksum/eligibility, multi-scope and no-fallback adapter tests in `tests/layer4/unit/retrieval_planner/test_snapshot_context_adapter.py` (FR01, FR14; AC10, AC11).
- [X] T034 [P] [T] Add text-profile and graph-token capability-gating adapter tests in `tests/layer4/unit/retrieval_planner/test_capability_profile_adapter.py` (FR06-FR09, FR12; AC02, AC06, AC07, AC12).

**Checkpoint I**: adapters translate public contracts only and perform no database/network/store read. No migration task exists because M02 owns no persistence.

## Phase 5 — Public surface and composition

- [X] T035 [P] [S] Document module ownership, public entry point, capability gates and explicit no-storage/no-retrieval boundary in `src/data_platform/layer4/retrieval_planner/README.md`.
- [X] T036 [S] Export only the M02 public V1 package and application composition entry point from `src/data_platform/layer4/retrieval_planner/__init__.py`.
- [X] T037 [S] Add capability-gated construction of the M02 use case and adapters without enabling unavailable text/CURRENT-graph paths in `src/data_platform/layer4/composition.py` (FR20; AC02, AC06, AC07).
- [X] T038 [S] Expose the retrieval-planner module namespace without exporting domain/infrastructure internals in `src/data_platform/layer4/__init__.py` (FR20).
- [X] T039 [T] Add composition tests proving M02 opens no database/store connection and unavailable dependencies yield typed capability states in `tests/layer4/integration/retrieval_planner/test_composition.py` (FR12, FR17, FR20; AC02, AC06, AC07, AC12).

**Checkpoint S**: a Layer 4 caller can invoke one M02 use case through reviewed public values; M02 exposes no HTTP route, worker, DB adapter or direct Layer 3 read.

## Phase 6 — Mandatory verification

- [X] T040 [P] [T] Add acceptance tests for exact order and ambiguous customer decisions in `tests/layer4/unit/retrieval_planner/test_acceptance_exact_and_ambiguity.py` (AC01, AC03, AC16; FR03-FR05).
- [X] T041 [P] [T] Add acceptance/security tests for denied source and client-filter intersection in `tests/layer4/security/retrieval_planner/test_authorized_filters.py` (AC08, AC09; FR13, FR21).
- [X] T042 [P] [T] Add acceptance tests for two-scope pins and rejected PINNED no-fallback in `tests/layer4/unit/retrieval_planner/test_acceptance_snapshots.py` (AC10, AC11; FR14).
- [X] T043 [P] [T] Add exact-reference lineage, filename-not-proof and bounded predecessor fan-out tests in `tests/layer4/unit/retrieval_planner/test_acceptance_lineage.py` (AC05; FR10, FR12, FR16).
- [X] T044 [P] [T] Add AUTO lexical-only warning, explicit DENSE/HYBRID no-degrade and profile mismatch tests in `tests/layer4/unit/retrieval_planner/test_acceptance_text_modes.py` (AC06, AC07; FR06-FR08, FR11, FR12).
- [X] T045 [P] [T] Add typed Customer-Order-Ticket DAG and unsupported `DocumentMention -> Order` negative tests in `tests/layer4/unit/retrieval_planner/test_acceptance_graph.py` (AC02, AC04; FR09, FR16).
- [X] T046 [P] [T] Add required-versus-optional capability loss and downstream warning-obligation tests in `tests/layer4/unit/retrieval_planner/test_acceptance_degradation.py` (AC12; FR08, FR11, FR12, FR17).
- [X] T047 [P] [T] Add V1 maxima, excessive request and too-short deadline acceptance/property tests in `tests/layer4/unit/retrieval_planner/test_acceptance_budgets.py` (AC13; FR15).
- [X] T048 [P] [T] Add randomized dictionary/set/scope/capability ordering replay tests with byte-equivalent normalized decisions in `tests/layer4/unit/retrieval_planner/test_determinism.py` (AC14; FR16, FR19).
- [X] T049 [P] [T] Add SQL/Cypher/prompt-injection/ignore-authorization negative corpus tests in `tests/layer4/security/retrieval_planner/test_injection_resistance.py` (AC15; FR18).
- [X] T050 [P] [T] Add raw-query/token/secret/denied-ID canary scans over plans, errors, fingerprints and diagnostics in `tests/layer4/security/retrieval_planner/test_data_minimization.py` (FR17, FR21; AC08, AC15).
- [X] T051 [P] [T] Add module-boundary checks forbidding framework, ORM, repository, DB driver and non-public Layer 3/retriever imports in `tests/layer4/architecture/retrieval_planner/test_module_boundaries.py` (FR20).
- [X] T052 [P] [T] Add exact normalized schema/example/DTO compatibility regression tests in `tests/layer4/contract/retrieval_planner/test_contract_drift.py` (FR22).
- [X] T053 [P] [T] Add locked 16-step fixture benchmark and p50/p95 reporting without claiming runtime latency in `tests/layer4/performance/retrieval_planner/test_planner_latency.py` (FR15, FR19; AC13, AC14).
- [X] T054 [T] Add CP02 real-target consumer tests for M08 context, L3-M01 exact structured and L3-M04 head/receipt/lineage in `tests/layer4/integration/retrieval_planner/test_cp02_structured_lineage.py` (AC01, AC05, AC08-AC11); keep test capability-gated and report BLOCKED rather than fake PASS when targets are unavailable.
- [X] T055 [T] Add CP03/CP04 capability-gated real consumer tests for profile/filter preparation, graph token mapping and typed path contracts in `tests/layer4/integration/retrieval_planner/test_cp03_cp04_modalities.py` (AC02, AC04, AC06, AC07, AC12); do not synthesize the missing order-mention relation.

**Checkpoint T**: all 22 FRs and 16 ACs have mandatory automated coverage. Local fixtures prove planner behavior; T054/T055 alone may supply real integration evidence when their declared targets actually run.

## Phase 7 — Verification records and checkpoint evidence

- [X] T056 [E] Record contract commands/results, reviewed budgets/reason codes, architecture decision and remaining producer blockers for L4-CP00 in `integration/layer4/evidence/CP00/l4-m02-contract-and-design.md`.
- [X] T057 [E] Record exact local unit/contract/security/architecture/performance commands, immutable SHA and `local candidate PASS; integration BLOCKED` status as applicable in `integration/layer4/evidence/CP02/l4-m02-local-candidate.md`.
- [X] T058 [E] Record T054 real M08/L3-M01/L3-M04 producer-consumer environment, pins, commands/results and truthful PASS/BLOCKED status in `integration/layer4/evidence/CP02/l4-m02-real-structured-lineage.md`.
- [X] T059 [P] [E] Record text profile/filter producer versions, AUTO/explicit-mode results and truthful CP03 status in `integration/layer4/evidence/CP03/l4-m02-text-routing.md`.
- [X] T060 [P] [E] Record graph selector/token compatibility, typed path results, unsupported order-mention discrepancy and truthful CP04 status in `integration/layer4/evidence/CP04/l4-m02-graph-routing.md`.
- [X] T061 [E] Run and record Ruff format/lint, mypy, contract verification, architecture, full pytest, security and one-SHA planner performance outcomes in `integration/layer4/evidence/CP06/l4-m02-quality-gates.md`; any skip/failure/upstream BLOCKED keeps CP06 BLOCKED.
- [X] T062 [E] Update every FR/AC row with implemented code, exact test and evidence link while preserving unbuilt/blocker status in `specs/019-l4-m02-retrieval-planner/traceability.md`.
- [X] T063 [E] Update L4-M02 checkpoint entries, owners, blockers, corrective tasks and retest dates without promoting from mock/local evidence in `integration/layer4/checkpoints.md`.

**Checkpoint E**: evidence is last, bound to one SHA/environment, contains no secrets/raw queries and never upgrades an upstream or L4 gate without its required real run.

## Dependencies and parallel work

### Exact dependencies

- T001 → T002 → T003; T004-T007 depend on T002/T003. T008 depends on T004-T007. **T008 closes C0 and blocks T009-T055.**
- T009 is required by T015/T017/T025. T010-T013 may run in parallel after C0.
- T014 depends on T010-T013. T015 depends on T009-T014. T016 depends on T010-T015. T017 depends on T009-T016.
- T018-T022 may run in parallel after their corresponding domain files; T023 depends on T014-T017.
- T024 depends on T010-T017. T025 depends on T024 and T017. T026-T028 depend on T025.
- T029-T031 may run in parallel after T002, T010-T013 and T024. T032-T034 depend on their matching adapters.
- T035 may run after C0. T036 depends on T003/T024/T025. T037 depends on T025 and T029-T031. T038 depends on T036. T039 depends on T037/T038.
- T040-T053 depend on the matching domain/application/adapter/surface tasks; they may run in parallel by file after those dependencies finish.
- T054 depends on T039-T043, T050-T052 and real M08/L3-M01/M04 availability. T055 depends on T039, T044-T052 and real L3-M02/M03/profile/token capabilities.
- T056 depends on C0. T057 depends on all local T004-T053. T058 depends on T054. T059/T060 depend on the corresponding successful real portions of T055 and may run in parallel.
- T061 depends on T054/T055 having truthful results (PASS or BLOCKED record). T062 depends on T056-T061. T063 is final and depends on T062.

### Parallel opportunities

- Contract tests T004-T007 touch separate files after T002/T003.
- Domain values/filters/capabilities/budgets T010-T013 and their focused tests T018-T021 are parallel.
- Adapters T029-T031 and tests T032-T034 are parallel after shared domain/application prerequisites.
- Acceptance/security files T040-T053 are parallel where they consume completed shared code.
- CP03/CP04 evidence T059/T060 is parallel only after corresponding real runs; evidence must still
  retain independent blockers and exact environments.

## Requirement coverage

- FR01-FR05: T002, T010, T015, T017-T018, T025-T028, T040, T054.
- FR06-FR12: T012, T014-T017, T020, T022-T023, T025, T027-T031, T034, T043-T046, T055.
- FR13-FR14: T011, T015, T019, T025-T026, T029-T030, T032-T033, T041-T042, T054.
- FR15-FR16: T013-T016, T021, T023, T025, T043, T045, T047-T048, T053.
- FR17-FR19: T009, T015-T017, T025-T028, T046, T048-T050, T053.
- FR20-FR22: T001-T008, T024, T029-T039, T050-T052, T056, T061-T063.
- AC01-AC16: explicitly covered by T040-T049 plus contract/integration coverage T004-T007, T054-T055.

## Done when

- [X] Every task has an ID, architecture label, action and exact file path.
- [X] Contract checkpoint closes before implementation tasks are accepted.
- [X] Domain precedes application; ports precede adapters; surface uses only public contracts.
- [X] No migration/DB/HTTP/worker is introduced for this stateless module.
- [X] All 22 FRs and 16 ACs map to implementation, mandatory tests and evidence.
- [X] No skipped/xfail/fake test is counted as real integration evidence.
- [X] DRAFT contracts/capabilities are not described as published or ready.
- [ ] Checkpoint evidence is last and reports PASS/BLOCKED truthfully on one immutable SHA (blocked until the implementation worktree is committed).
