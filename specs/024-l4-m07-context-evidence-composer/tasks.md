---
description: "Dependency-ordered implementation tasks for L4-M07 Context & Evidence Composer"
---

# Tasks: L4-M07 — Context & Evidence Composer

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `traceability.md`.
**Owning module**: `src/data_platform/layer4/context_evidence_composer/`.
**Architecture rule**: Contract → Domain → Application/Ports → Infrastructure/Adapters → Surface → Tests → Evidence.
**Scope guard**: M07 is stateless and owns no database, migration, cache, retrieval/hydration port, API, worker, RRF implementation, policy decision, or public response serializer.

## Task format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

`[P]` means the task can run in parallel only after its stated prerequisites are complete because it
touches a different file and consumes no unfinished artifact.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Freeze the strict Draft 2020-12 `data-platform.l4.m07.compose-request.v1` schema, including authority, plan, per-scope bindings, producer envelopes, profiles, budget bounds, forbidden unknown fields, and coherence constraints in `specs/024-l4-m07-context-evidence-composer/contracts/compose-request-v1.schema.json`.
- [X] T002 [P] [C] Freeze the strict Draft 2020-12 `data-platform.l4.m07.composed-context.v1` schema, including typed evidence/assertions/support links/conflicts/redaction addresses, content status, execution disposition, safe diagnostics, and fingerprint constraints in `specs/024-l4-m07-context-evidence-composer/contracts/composed-context-v1.schema.json`.
- [X] T003 [C] Align the HYBRID request fixture with the frozen request schema and preserve the single M04 fusion proof in `specs/024-l4-m07-context-evidence-composer/contracts/examples/compose-request-hybrid-v1.json`.
- [X] T004 [P] [C] Align the exact-order ANSWERED fixture with assertion-specific support, citation, artifact, manifest, policy, and binding semantics in `specs/024-l4-m07-context-evidence-composer/contracts/examples/exact-order-answered-v1.json`.
- [X] T005 [P] [C] Align the missing-edge fixture so node evidence cannot support a relation and the result remains explicitly INSUFFICIENT_EVIDENCE in `specs/024-l4-m07-context-evidence-composer/contracts/examples/missing-edge-insufficient-v1.json`.
- [X] T006 [C] Implement shared strict V1 DTO primitives, bounded identifiers, checksums, versioned references, enums, safe errors, snapshot bindings, and redaction paths in `src/data_platform/layer4/context_evidence_composer/public/v1/common.py`.
- [X] T007 [C] Implement the strict `ComposeEvidenceRequestV1` Pydantic boundary and cross-field validators without importing producer internals in `src/data_platform/layer4/context_evidence_composer/public/v1/request.py`.
- [X] T008 [P] [C] Implement the strict `ComposedContextV1` Pydantic boundary and coherence validators for disposition/content, support targets, redaction addresses, and safe diagnostics in `src/data_platform/layer4/context_evidence_composer/public/v1/context.py`.
- [X] T009 [C] Export only the two M07 V1 contracts and their public supporting types in `src/data_platform/layer4/context_evidence_composer/public/v1/__init__.py`.
- [X] T010 [T] Add schema/example validation, unknown-field rejection, version rejection, Pydantic/JSON-Schema parity, and round-trip tests for both V1 contracts in `tests/layer4/contract/context_evidence_composer/test_v1_schema_parity.py`.
- [X] T011 [T] Add producer/consumer contract fixtures for M02 plan, M03 structured, M04 pointer/fusion, M05 graph, M06 lineage, and the provisional M08 context/POST boundary in `tests/layer4/contract/context_evidence_composer/test_producer_consumer_compatibility.py`.
- [X] T012 [C] Register both M07 contracts as DRAFT with schema hashes, consumers, compatibility evidence, and the rule that registration does not enable runtime capability in `integration/layer4/contract-registry.md`.
- [X] T013 [C] Reconcile D-01 through D-08 against executable consumer coverage and retain every still-open producer gate without inventing closure in `specs/024-l4-m07-context-evidence-composer/contracts/producer-dependencies.md`.

**Checkpoint C0**: T001–T013 pass review and contract tests. Both schemas are machine-verifiable,
examples validate, compatibility gaps are explicit, and no domain/application implementation starts
against an unfrozen boundary.

## Phase 2 — Framework-free domain

- [X] T014 [P] [D] Define framework-free domain errors, integrity/policy/dependency/deadline reason codes, and safe diagnostic projection rules in `src/data_platform/layer4/context_evidence_composer/domain/errors.py`.
- [X] T015 [P] [D] Define immutable identifiers, typed scalar values, seven field states, version/checksum references, classifications, score namespaces, rule/template refs, and execution budget values in `src/data_platform/layer4/context_evidence_composer/domain/values.py`.
- [X] T016 [D] Implement full versioned canonical evidence identities and kind-specific discriminators without text/name/score-based identity in `src/data_platform/layer4/context_evidence_composer/domain/identity.py`.
- [X] T017 [D] Implement immutable structured, semantic, graph, lineage, citation, membership, and source evidence variants while preserving only producer-published fields and explicit gaps in `src/data_platform/layer4/context_evidence_composer/domain/evidence.py`.
- [X] T018 [D] Implement typed assertions, claim-support profiles, support roles, citation/source exactness, finite statement templates, wording-strength limits, and typed redaction addresses in `src/data_platform/layer4/context_evidence_composer/domain/assertions.py`.
- [X] T019 [P] [D] Implement conflict keys/groups, validity-overlap handling, version-history distinction, and material conflict preservation without score-based winner selection in `src/data_platform/layer4/context_evidence_composer/domain/conflicts.py`.
- [X] T020 [P] [D] Implement content-status and execution-disposition precedence for policy, integrity, deadline, required dependency, ambiguity, empty, insufficient, optional degradation, and answered outcomes in `src/data_platform/layer4/context_evidence_composer/domain/status.py`.
- [X] T021 [D] Implement authority/result consistency checks, binding and membership admission, exact dedupe, immutable-mismatch rejection, deterministic ordering, and support-target validation in `src/data_platform/layer4/context_evidence_composer/domain/canonicalization.py`.
- [X] T022 [D] Implement namespace-prefixed canonical JSON UTF-8 SHA-256 IDs and output fingerprints that exclude runtime timing/timestamps in `src/data_platform/layer4/context_evidence_composer/domain/fingerprint.py`.
- [X] T023 [D] Export the stable framework-free domain surface without Pydantic, storage, network, producer-private, or fusion dependencies in `src/data_platform/layer4/context_evidence_composer/domain/__init__.py`.

**Checkpoint D0**: Domain objects encode INV01–INV18 without framework/store dependencies. Identity,
support, status, conflict, ordering, and fingerprint semantics are complete before orchestration.

## Phase 3 — Application and ports

- [X] T024 [A] Define only pure boundary translation/validation and provisional POST-handoff protocols; explicitly provide no retrieval, hydration, persistence, cache, retry, or RRF port in `src/data_platform/layer4/context_evidence_composer/application/ports.py`.
- [X] T025 [A] Implement `ComposeEvidence` as the deterministic state sequence from authority validation through fingerprinting, terminating atomically on policy/integrity/deadline/required-dependency guards in `src/data_platform/layer4/context_evidence_composer/application/compose_evidence.py`.
- [X] T026 [A] Export the application use case, request context, result type, and approved protocols in `src/data_platform/layer4/context_evidence_composer/application/__init__.py`.

**Checkpoint A0**: The use case depends only on domain values and declared protocols, performs no I/O,
and preserves M02 necessity/order/budget plus honest M07 disposition semantics.

## Phase 4 — Public-contract adapters

- [X] T027 [P] [I] Translate and validate the accepted M02 `RetrievalPlanV1` step order, necessity, failure action, exact bindings, profiles, and remaining deadline in `src/data_platform/layer4/context_evidence_composer/adapters/m02_plan.py`.
- [X] T028 [P] [I] Translate only accepted M03 structured public fields, typed values, seven field states, memberships, dispositions, evidence/source refs, and explicit gaps in `src/data_platform/layer4/context_evidence_composer/adapters/m03_structured.py`.
- [X] T029 [P] [I] Translate M04 pointer-only candidates, preserve lexical/dense/fused namespaces, and validate `L4_M04_RRF_V1`, `k=60`, `applied_once=true` without importing or invoking fusion code in `src/data_platform/layer4/context_evidence_composer/adapters/m04_semantic.py`.
- [X] T030 [P] [I] Translate M05 nodes, relations, paths, identity/version/checksum/direction, and actual edge evidence while emitting an explicit gap for evidence-free relations in `src/data_platform/layer4/context_evidence_composer/adapters/m05_graph.py`.
- [X] T031 [P] [I] Translate M06 verified chains, claim-specific completeness, missing-link codes, exact refs, and locator availability without guessing missing locators in `src/data_platform/layer4/context_evidence_composer/adapters/m06_lineage.py`.
- [X] T032 [P] [I] Narrow the server-owned M08 PRE context into exact organization/scopes/purpose/policy/obligations and fail closed for missing or divergent authority in `src/data_platform/layer4/context_evidence_composer/adapters/m08_context.py`.
- [X] T033 [P] [I] Implement the disabled-until-accepted provisional M08 POST handoff mapping with typed mask/drop addresses and unchanged policy/binding references in `src/data_platform/layer4/context_evidence_composer/adapters/m08_post.py`.
- [X] T034 [I] Export only the seven public-contract adapters and no producer-private object in `src/data_platform/layer4/context_evidence_composer/adapters/__init__.py`.

**Checkpoint I0**: Every cross-module value enters through a versioned public DTO. D-02–D-08 remain
fail-closed capability gates; adapters do not query stores or repair missing producer evidence.

## Phase 5 — Disabled composition surface

- [X] T035 [S] Implement the stateless `ContextEvidenceComposerFacade` and builder with composition disabled by default and safe NOT_READY/UNSUPPORTED behavior in `src/data_platform/layer4/context_evidence_composer/composition.py`.
- [X] T036 [S] Publish the module-owned facade and V1 contract surface without exposing domain/application internals in `src/data_platform/layer4/context_evidence_composer/__init__.py`.
- [X] T037 [S] Document ownership, consumed/published contracts, disabled capabilities, no-I/O/no-state guarantees, validation commands, producer blockers, and rollback in `src/data_platform/layer4/context_evidence_composer/README.md`.
- [X] T038 [S] Add the disabled M07 builder/facade to the Layer 4 composition root without enabling a public API or worker in `src/data_platform/layer4/composition.py`.
- [X] T039 [S] Export the M07 module and facade from the Layer 4 package while preserving existing M02–M06 exports in `src/data_platform/layer4/__init__.py`.

**Checkpoint S0**: M07 is reachable only as an in-process, capability-gated provisional composer. It
does not publish `GovernedKnowledgeResponseV1` and cannot bypass M08 POST or M01 serialization.

## Phase 6 — Verification

- [X] T040 [P] [T] Add unit coverage for typed scalar values, all seven field states, score namespaces, budgets, refs, classifications, and invalid/coercion cases in `tests/layer4/unit/context_evidence_composer/test_values_and_field_states.py`.
- [X] T041 [P] [T] Add identity, exact-dedupe, immutable-mismatch, cross-scope/current-pinned isolation, deterministic ordering, and absent-field mutation tests for FR04/FR06/FR07 and AC11–AC13 in `tests/layer4/unit/context_evidence_composer/test_identity_and_canonicalization.py`.
- [X] T042 [P] [T] Add structured/semantic/graph/lineage/citation evidence invariant and membership-admission tests for FR05/FR06/FR09/FR10 in `tests/layer4/unit/context_evidence_composer/test_evidence_variants.py`.
- [X] T043 [P] [T] Add assertion-support bijection, claim-profile mandatory/optional links, citation/artifact mismatch, locator fidelity, and missing-lineage tests for AC01/AC06–AC08/AC14 in `tests/layer4/unit/context_evidence_composer/test_assertions_and_support.py`.
- [X] T044 [P] [T] Add overlap/version-history conflict tests plus finite-template conditional wording and forbidden business-inference cases for AC03/AC05/AC09/AC18 in `tests/layer4/unit/context_evidence_composer/test_conflicts_and_templates.py`.
- [X] T045 [P] [T] Add exhaustive decision-table tests for policy/integrity/deadline/required outage/ambiguity/valid empty/insufficient/optional degradation/answered outcomes and AC15–AC16 in `tests/layer4/unit/context_evidence_composer/test_status_decisions.py`.
- [X] T046 [P] [T] Add canonical JSON golden vectors, Unicode/code-point handling, stable IDs, tie ordering, and 100 identical replay assertions for AC19 and SC-03 in `tests/layer4/unit/context_evidence_composer/test_fingerprint_and_determinism.py`.
- [X] T047 [P] [T] Add `ComposeEvidence` tests for plan/policy/step/result/binding coherence, PRE-authorized-only admission, required dependency atomicity, and zero factual output on tamper for FR01–FR05/FR17–FR20 in `tests/layer4/unit/context_evidence_composer/test_compose_evidence.py`.
- [X] T048 [P] [T] Add deadline, bounded collections, late-result immutability, no fetch/retry/write, and safe diagnostic tests for FR02/FR22/FR23 in `tests/layer4/unit/context_evidence_composer/test_bounds_and_diagnostics.py`.
- [X] T049 [P] [T] Add M02 and M08 adapter tests for necessity/order/failure semantics, policy narrowing, multi-scope bindings, and authority mismatch in `tests/layer4/unit/context_evidence_composer/test_m02_m08_adapters.py`.
- [X] T050 [P] [T] Add M03 adapter tests for accepted/review/rejected/omitted/revoked membership, typed facts, source/evidence refs, and seven-state fidelity in `tests/layer4/unit/context_evidence_composer/test_m03_structured_adapter.py`.
- [X] T051 [P] [T] Add M04 consumer tests for lexical/dense duplicate collapse, pointer-only preservation, named scores, exactly one valid producer fusion proof, and forbidden re-fusion for AC02 in `tests/layer4/unit/context_evidence_composer/test_m04_semantic_adapter.py`.
- [X] T052 [P] [T] Add M05 adapter tests for original direction, relation identity/version/checksum, actual edge evidence, and rejection of node-evidence substitution for AC04/AC14 in `tests/layer4/unit/context_evidence_composer/test_m05_graph_adapter.py`.
- [X] T053 [P] [T] Add M06 adapter tests for COMPLETE/PARTIAL/MISSING claim-specific chains, exact locators, optional gaps, and no fabricated lineage/citation in `tests/layer4/unit/context_evidence_composer/test_m06_lineage_adapter.py`.
- [X] T054 [P] [T] Add wrong-organization/scope/manifest/artifact/checksum, revoked-head, policy-race, denied-identifier, and boundary-tamper tests for AC12/AC13/AC20 and SC-02 in `tests/layer4/security/context_evidence_composer/test_authorization_and_isolation.py`.
- [X] T055 [P] [T] Add nested PII canaries across facts/snippets/labels/titles/metadata/citations/locators/warnings/errors, POST addressability, safe-log scans, and prompt-injection inertness for AC17/AC21 in `tests/layer4/security/context_evidence_composer/test_redaction_and_injection.py`.
- [X] T056 [P] [T] Add architecture tests forbidding framework/store/network/private-module/fusion imports, feature-number packages, migrations, cache, persistence, API, worker, and placeholder implementations in `tests/layer4/architecture/context_evidence_composer/test_module_boundaries.py`.
- [X] T057 [P] [T] Add local compound composition tests for exact order, pointer-only semantic context, directed graph evidence, lineage gaps, conflicts, optional/required outages, honest status, and all AC01–AC18 outcomes in `tests/layer4/integration/context_evidence_composer/test_compound_composition.py`.
- [X] T058 [P] [T] Add provisional M07→M08 POST→M01 handoff candidate tests for mask/drop, final-status recalculation, policy/head revalidation discard, and no client-safety claim in `tests/layer4/integration/context_evidence_composer/test_post_handoff_and_revalidation.py`.
- [X] T059 [P] [T] Add bounded local composition benchmarks, 100-replay stability, p50/p95 compose-versus-POST reporting, and fixture-size metadata without claiming the Layer 4 SLO in `tests/layer4/performance/context_evidence_composer/test_local_composition_latency.py`.

**Checkpoint T0**: Focused unit, contract, security, architecture, integration, and performance suites
pass with no skips/xfails counted as evidence. Run the full Ruff, mypy, contract registry, pytest, and
>=85% branch-coverage gates from `quickstart.md` before recording CP06 evidence.

## Phase 7 — Checkpoint evidence and traceability

- [X] T060 [E] Record CP00 schema hashes, exact validation commands/results, contract maturity, producer/consumer acceptance status, D-01–D-08 state, SHA, and dirty state without promoting DRAFT contracts in `integration/layer4/evidence/CP00/l4-m07-contract-and-design.md`.
- [X] T061 [P] [E] Record the real-or-explicitly-blocked structured+lineage Customer/Order/Ticket lane, seven field states, PARTIAL manifest, CURRENT/PINNED, and support/insufficiency results in `integration/layer4/evidence/CP02/l4-m07-structured-lineage.md`.
- [X] T062 [P] [E] Record the real-or-explicitly-blocked M04 pointer-only handoff, named scores, single fusion proof, zero M07 fusion, deterministic replay, and corpus/profile identity in `integration/layer4/evidence/CP03/l4-m07-semantic-no-refusion.md`.
- [X] T063 [P] [E] Record the real-or-explicitly-blocked M05 directed path, relation identity, edge-evidence gap/full-evidence cases, Neo4j target identity, and no node-evidence substitution in `integration/layer4/evidence/CP04/l4-m07-graph-evidence.md`.
- [X] T064 [E] Record the real-or-explicitly-blocked compound M03–M08 slice covering conflicts, conditional wording, dependency semantics, POST addressability, mask/drop, and revalidation races in `integration/layer4/evidence/CP05/l4-m07-compound-context.md`.
- [ ] T065 [E] Record one immutable-SHA CP06 run with environment/service versions, four modalities, CURRENT/PINNED, v1→v2, revoke/policy change, PARTIAL manifests, outages, leak scan, full quality/coverage results, and p50/p95 breakdown in `integration/layer4/evidence/CP06/l4-m07-quality-real-stores-and-performance.md`.
- [X] T066 [E] Update M07 checkpoint rows with actual local/real status and remaining named blockers; never convert local candidate success into checkpoint PASS in `integration/layer4/checkpoints.md`.
- [X] T067 [E] Reconcile FR01–FR26, AC01–AC21, SC-01–SC-08, implementation paths, automated tests, evidence paths, and final BLOCKED/PASS facts in `specs/024-l4-m07-context-evidence-composer/traceability.md`.

**Checkpoint E0**: Evidence is last, reproducible, tied to one SHA where required, and truthfully
distinguishes local candidates from accepted producer/real-store results. Capability remains disabled
until every applicable producer/context/POST gate and CP00/CP02–CP06 criterion passes.

## Dependencies

- **C0 blocks all implementation**: T001–T013 → T014–T059.
- **Domain foundation**: T015 → T016; T015–T016 → T017; T017 → T018–T019; T014–T019 → T020–T021; T018–T021 → T022–T023.
- **Application**: T014–T023 → T024; T024 → T025 → T026.
- **Adapters**: T006–T009 and T014–T026 → T027–T033; T027–T033 → T034.
- **Surface**: T025–T034 → T035 → T036–T037; T035–T036 → T038 → T039.
- **Verification**: T039 blocks T040–T059 except the already-required contract checkpoint tests T010–T011.
- **Evidence**: T010–T011 and T040–T059 → T060–T065; T060–T065 → T066 → T067.
- **No migration dependency**: M07 owns no schema or durable data, so no migration task exists and no integration test may introduce one.

## Parallel opportunities

- After T001–T002, T003–T005 can proceed in parallel on independent example files.
- After T006, T007 and T008 can proceed in parallel; T009 waits for both.
- After C0, T014 and T015 can start in parallel; T019 and T020 can proceed independently once their domain prerequisites exist.
- After A0, T027–T033 are independent adapter files and can proceed in parallel against frozen contracts.
- After S0, T040–T059 are split by file and may proceed in parallel; each test must consume completed implementation, never a placeholder.
- After all required automated gates, T061–T063 may collect independent CP02/CP03/CP04 evidence in parallel. T064 depends on those handoffs, and T065 is the final one-SHA aggregate gate.

## Requirement coverage

| Requirement / acceptance group | Implementation tasks | Verification tasks | Evidence tasks |
| --- | --- | --- | --- |
| FR01–FR05; AC11–AC13/AC20 | T007, T015–T017, T021, T025, T027–T028, T032 | T041–T042, T047, T049–T050, T054 | T060–T061, T064–T067 |
| FR06–FR07; AC02/AC06/AC13/AC14 | T016–T018, T021, T028–T031 | T041–T043, T050–T053 | T061–T064, T067 |
| FR08; AC02/AC18/AC19 | T015, T017, T021–T022, T029 | T046, T051, T056–T057 | T062, T064–T065, T067 |
| FR09; AC10 | T015, T017, T028 | T040, T042, T050 | T061, T064–T065, T067 |
| FR10–FR13; AC01/AC04/AC06–AC08/AC14 | T017–T018, T021, T028, T030–T031 | T042–T043, T052–T053, T057 | T061, T063–T065, T067 |
| FR14–FR16; AC03/AC05/AC09/AC18 | T018–T021, T025 | T044, T057 | T064–T065, T067 |
| FR17–FR18; AC15–AC16 | T020–T021, T025, T027 | T045, T047, T057 | T061, T064–T065, T067 |
| FR19–FR20; AC12–AC13/AC17/AC20 | T007–T008, T018, T025, T032–T033 | T043, T047, T054–T055, T058 | T060–T061, T064–T065, T067 |
| FR21; AC02/AC19 | T016, T021–T022, T025 | T041, T046, T051, T057, T059 | T062, T064–T065, T067 |
| FR22–FR24; AC15/AC20/AC21 | T014–T015, T020, T024–T025, T032 | T045, T047–T049, T054–T056 | T064–T065, T067 |
| FR25–FR26; all applicable | T001–T013, T035–T039 | T010–T011, T056–T059 | T060–T067 |
| SC-01–SC-08 | T014–T039 | T040–T059 | T060–T067 |

## Done when

- [ ] Every task has a unique ID, architecture label, action, and exact repository path.
- [ ] Both DRAFT contracts are strict, versioned, registered, schema-parity tested, and explicitly not described as published.
- [ ] Domain and application preserve INV01–INV18 and pass AC01–AC21 without store/network/private imports.
- [ ] No skip, xfail, compatibility shim, fake store, SQLite twin, or multi-SHA aggregate is counted as real checkpoint evidence.
- [ ] Every FR, AC, and SC maps to implementation, automated verification, and truthful evidence.
- [ ] M07 remains capability-disabled until accepted producer, M08 context/POST, real-store, security, performance, and one-SHA evidence gates pass.
