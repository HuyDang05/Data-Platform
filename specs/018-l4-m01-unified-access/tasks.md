# Tasks: L4-M01 Unified Knowledge Access & Orchestration

**Input**: Design documents from `specs/018-l4-m01-unified-access/`
**Prerequisites**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, project constitution

**Scope rule**: M01 owns only the governed Layer 4 ingress, orchestration, response, and capability boundary. Tasks in this file must consume public contracts from M02/M03/M04/M05/M06/M08 and Layer 5; they must not recreate those modules' business logic, policy data, ranking, retrieval, or storage ownership.

## Task format

Every implementation item uses:

`- [ ] T### [P?] [C|D|A|I|S|T|E] Action with exact file path`

- `[P]`: safe to execute in parallel after the preceding checkpoint because it changes a separate file and has no unfinished dependency.
- `[C]`: contract, `[D]`: domain, `[A]`: application/port, `[I]`: infrastructure/adapter, `[S]`: surface/composition, `[T]`: test/verification, `[E]`: evidence/checkpoint.

---

## Phase 1 — Contract foundation and CP00 decision closure

**Purpose**: Freeze the smallest honest v1 boundary before any domain or adapter implementation consumes it.

- [ ] T001 [C] Obtain named owner decisions for OQ-01 through OQ-05, replace every provisional disposition with accepted/rejected status, and record approver plus date in `specs/018-l4-m01-unified-access/research.md`.
- [ ] T002 [C] Register each v1 artifact, owning module, compatibility policy, maturity state, and CP00 approval dependency in `integration/layer4/contract-registry.md`.
- [ ] T003 [P] [C] Finalize bounded query fields, cross-field invariants, scope cardinality, text-byte limits, deadline semantics, and cursor exclusivity in `specs/018-l4-m01-unified-access/contracts/knowledge-query-v1.schema.json` (FR01, FR02, FR14, FR15; AC07, AC13, AC14).
- [ ] T004 [P] [C] Finalize outcome cardinality, per-scope provenance, evidence references, policy decision metadata, and top-level status invariants in `specs/018-l4-m01-unified-access/contracts/governed-knowledge-response-v1.schema.json` (FR11, FR12, FR13; AC04, AC10, AC12).
- [ ] T005 [P] [C] Finalize non-leaking stable codes, retryability, trace correlation, and HTTP mapping metadata in `specs/018-l4-m01-unified-access/contracts/safe-error-v1.schema.json` (FR11, FR13, FR14; AC01, AC02, AC11).
- [ ] T006 [P] [C] Finalize safe audit metadata, authority basis, snapshot bindings, outcome summary, and prohibited-content constraints in `specs/018-l4-m01-unified-access/contracts/audit-metadata-v1.schema.json` (FR12, FR13, FR16; AC09, AC12).
- [ ] T007 [P] [C] Finalize evidence-backed operation availability, dependency readiness, checkpoint identity, and disabled-reason semantics in `specs/018-l4-m01-unified-access/contracts/knowledge-capability-v1.schema.json` (FR17; AC08, AC11).
- [ ] T008 [C] Reconcile request, response, error, capability, bearer security, media type, and status mappings against the finalized schemas in `specs/018-l4-m01-unified-access/contracts/openapi-knowledge-v1.yaml` (FR01, FR11, FR17, FR18, FR19).
- [ ] T009 [P] [C] Implement shared v1 public primitives for identifiers, bounded values, trace/deadline context, provenance, and strict model configuration in `src/data_platform/layer4/unified_access/public/v1/common.py`.
- [ ] T010 [P] [C] Implement the strict `KnowledgeQuery` public model and all schema-declared cross-field validators in `src/data_platform/layer4/unified_access/public/v1/query.py` (FR01, FR02, FR04, FR15).
- [ ] T011 [P] [C] Implement governed result, branch outcome, evidence, provenance, snapshot, and status public models in `src/data_platform/layer4/unified_access/public/v1/response.py` (FR11, FR12, FR13).
- [ ] T012 [P] [C] Implement `SafeError` by reusing shared `ErrorEnvelope` semantics without exposing internal identities, topology, or policy internals in `src/data_platform/layer4/unified_access/public/v1/errors.py` (FR11, FR13, FR14, FR19).
- [ ] T013 [P] [C] Implement the safe audit metadata public model and prohibited-payload validators in `src/data_platform/layer4/unified_access/public/v1/audit.py` (FR16).
- [ ] T014 [P] [C] Implement the evidence-backed capability public model with explicit unavailable and degraded states in `src/data_platform/layer4/unified_access/public/v1/capability.py` (FR17).
- [ ] T015 [C] Export only the approved v1 public surface and record compatibility aliases, if any, in `src/data_platform/layer4/unified_access/public/v1/__init__.py` (FR19).
- [ ] T016 [P] [C] Add malformed, over-budget, duplicate-scope, pin-mismatch, unsafe-audit, and invalid-capability fixtures in `specs/018-l4-m01-unified-access/contracts/examples/invalid-boundaries-v1.json`.
- [ ] T017 [P] [T] Add JSON Schema versus runtime-model parity tests for all five v1 artifacts in `tests/layer4/contract/unified_access/test_schema_model_parity.py` (FR01, FR02, FR11, FR16, FR17, FR19).
- [ ] T018 [P] [T] Add negative contract tests for byte limits, cardinalities, referential integrity, pin bijection, outcome counts, and prohibited audit content in `tests/layer4/contract/unified_access/test_contract_invariants.py` (AC07, AC10, AC12, AC14).
- [ ] T019 [P] [T] Add OpenAPI component, authentication, status-code, media-type, and schema-reference parity tests in `tests/layer4/contract/unified_access/test_openapi_parity.py` (FR01, FR11, FR18, FR19).
- [ ] T020 [C] Register the M01 schemas, examples, runtime model mappings, and strict validation commands in `scripts/verify_contracts.py`.
- [ ] T021 [C] Replace planning-only language with accepted compatibility, versioning, deprecation, and schema-publication rules in `specs/018-l4-m01-unified-access/contracts/README.md` (FR19).
- [ ] T022 [C] Record CP00 entry criteria, approvers, required contract checks, and a blocking state until T001–T021 pass in `integration/layer4/checkpoints.md`.

**Contract checkpoint**: Do not start Phase 2 until owner decisions are recorded, schemas and runtime models agree, negative contract tests pass, and CP00 is marked accepted. A draft schema is not a released contract.

---

## Phase 2 — Domain kernel

**Purpose**: Implement deterministic, framework-independent invariants using only the approved contract vocabulary.

- [ ] T023 [P] [D] Define domain rejection, denial, deadline, cancellation, dependency, and invariant failures without transport codes in `src/data_platform/layer4/unified_access/domain/errors.py`.
- [ ] T024 [P] [D] Encode approved byte, scope, branch, page, deadline, response, cursor, and quota bounds as immutable value rules in `src/data_platform/layer4/unified_access/domain/limits.py` (FR02, FR14, FR15).
- [ ] T025 [D] Implement normalized query intent and trusted execution-input construction that excludes client-supplied authority in `src/data_platform/layer4/unified_access/domain/requests.py` (FR02, FR03; AC02).
- [ ] T026 [D] Implement immutable `SnapshotBinding` and `SnapshotSet` with one binding per authorized scope and exact pin validation in `src/data_platform/layer4/unified_access/domain/snapshots.py` (FR06; AC05, AC07).
- [ ] T027 [D] Implement required/optional branch outcomes, honest aggregate status, evidence/provenance preservation, and response-size accounting in `src/data_platform/layer4/unified_access/domain/outcomes.py` (FR10, FR11, FR12, FR13; AC04, AC10, AC11, AC12).
- [ ] T028 [D] Implement the monotonic query-attempt state machine, terminal states, transition guards, and late-result suppression in `src/data_platform/layer4/unified_access/domain/lifecycle.py` (FR05, FR08, FR09, FR10; AC16).
- [ ] T029 [D] Export only stable domain types and keep framework/adapter types out of the package in `src/data_platform/layer4/unified_access/domain/__init__.py`.
- [ ] T030 [P] [T] Add domain error classification and non-leakage tests in `tests/layer4/unit/unified_access/test_domain_errors.py` (FR13, FR14).
- [ ] T031 [P] [T] Add exact boundary, byte-counting, and over-budget tests for all approved limits in `tests/layer4/unit/unified_access/test_limits.py` (AC14).
- [ ] T032 [P] [T] Add query normalization and forged-authority rejection tests in `tests/layer4/unit/unified_access/test_requests.py` (AC02).
- [ ] T033 [P] [T] Add multi-scope, missing, duplicate, foreign, stale-pin, and immutable-snapshot tests in `tests/layer4/unit/unified_access/test_snapshots.py` (AC05, AC06, AC07).
- [ ] T034 [P] [T] Add required/optional failure, partial result, evidence preservation, masking, and response-size tests in `tests/layer4/unit/unified_access/test_outcomes.py` (AC04, AC10, AC11, AC12, AC14).
- [ ] T035 [P] [T] Add valid transition, illegal transition, terminal-state, cancellation, deadline, and late-completion tests in `tests/layer4/unit/unified_access/test_lifecycle.py` (FR09; AC16).

**Domain checkpoint**: T023–T035 pass without importing FastAPI, persistence clients, Layer 5 internals, or non-public contracts from another module.

---

## Phase 3 — Application orchestration and public ports

**Purpose**: Express the complete governed call order while preserving ownership boundaries.

- [ ] T036 [P] [A] Define the trusted-principal verification port with server-owned credential input and no client authority fields in `src/data_platform/layer4/unified_access/ports/identity.py` (FR03).
- [ ] T037 [P] [A] Define PRE authorization, POST authorization, masking obligations, and policy-version revalidation ports in `src/data_platform/layer4/unified_access/ports/policy.py` (FR05, FR10, FR13).
- [ ] T038 [P] [A] Define authoritative per-scope head resolution and head revalidation ports using M04 public types in `src/data_platform/layer4/unified_access/ports/heads.py` (FR06, FR10).
- [ ] T039 [P] [A] Define the M02 public planning port and opaque plan-reference types without embedding planning algorithms in `src/data_platform/layer4/unified_access/ports/planner.py` (FR07, FR08).
- [ ] T040 [P] [A] Define typed structured, vector, graph, curated, and lineage retrieval ports plus cancellation/deadline input in `src/data_platform/layer4/unified_access/ports/retrievers.py` (FR07, FR08, FR09).
- [ ] T041 [P] [A] Define the M06 composition port with opaque projections, evidence preservation, and response-budget input in `src/data_platform/layer4/unified_access/ports/composer.py` (FR07, FR12, FR14).
- [ ] T042 [P] [A] Define the safe metadata-only audit append-and-acknowledge port in `src/data_platform/layer4/unified_access/ports/audit.py` (FR16).
- [ ] T043 [P] [A] Define atomic principal and organization quota reservation ports without owning persistence in `src/data_platform/layer4/unified_access/ports/quota.py` (FR14).
- [ ] T044 [P] [A] Define cursor issue/verify ports with full principal, organization, policy, snapshot, filter, and expiry binding in `src/data_platform/layer4/unified_access/ports/cursor.py` (FR15).
- [ ] T045 [P] [A] Define monotonic clock, cancellation token, deadline budget, checkpoint evidence, and dependency readiness ports in `src/data_platform/layer4/unified_access/ports/runtime.py` (FR04, FR09, FR17).
- [ ] T046 [A] Export approved port protocols only and prevent concrete adapter exports in `src/data_platform/layer4/unified_access/ports/__init__.py`.
- [ ] T047 [A] Implement the single `ExecuteKnowledgeQuery` use case with validate → identity → quota → PRE → heads → plan → execute → compose → POST → revalidate → audit-ack → release order in `src/data_platform/layer4/unified_access/application/execute_query.py` (FR02–FR16; AC01–AC14, AC16).
- [ ] T048 [A] Implement capability projection exclusively from registered contract maturity, dependency readiness, and accepted checkpoint evidence in `src/data_platform/layer4/unified_access/application/capability.py` (FR17; AC08, AC11).
- [ ] T049 [A] Implement deterministic domain-to-public outcome and safe-error mappings, including denial concealment and truthful status selection, in `src/data_platform/layer4/unified_access/application/mapping.py` (FR11, FR13, FR14).
- [ ] T050 [A] Export the use case and capability query without exporting adapter implementations in `src/data_platform/layer4/unified_access/application/__init__.py`.
- [ ] T051 [P] [T] Add spy-port tests proving PRE precedes head lookup and no unauthorized discovery or downstream call occurs on anonymous, forged, denied, or unusable-policy requests in `tests/layer4/unit/unified_access/test_execute_query_ordering.py` (AC01, AC02, AC03).
- [ ] T052 [P] [T] Add planned required/optional branch, unsupported-operation, and honest aggregate outcome tests in `tests/layer4/unit/unified_access/test_execute_query_branches.py` (AC10, AC11).
- [ ] T053 [P] [T] Add whole-request retry, deadline propagation, cooperative cancellation, late-result rejection, and no-release-after-timeout tests in `tests/layer4/unit/unified_access/test_execute_query_runtime.py` (FR04, FR09; AC16).
- [ ] T054 [P] [T] Add deterministic safe-error, concealment, status, evidence, and nested masking mapping tests in `tests/layer4/unit/unified_access/test_application_mapping.py` (AC04, AC12).
- [ ] T055 [P] [T] Add capability tests proving that missing contracts, dependencies, or checkpoint evidence cannot be advertised as available in `tests/layer4/unit/unified_access/test_capability_projection.py` (AC08, AC11).

**Application checkpoint**: The use case runs with contract-conformant fakes, all call-order tests pass, and no application file imports a concrete adapter or another module's internal package.

---

## Phase 4 — Infrastructure adapters

**Purpose**: Bind approved public contracts to runtime dependencies without taking over their ownership or persistence.

- [ ] T056 [P] [I] Implement the server-trusted request-context identity adapter without importing Layer 5 management internals in `src/data_platform/layer4/unified_access/infrastructure/identity.py` (FR03).
- [ ] T057 [P] [I] Implement the M04 public head/lineage adapter with exact scope-to-binding validation and no direct metadata-store access in `src/data_platform/layer4/unified_access/infrastructure/m04_heads.py` (FR06, FR07).
- [ ] T058 [P] [I] Implement authenticated cursor encoding, key-id based verification, rotation support, constant-time MAC checks, expiry, and full context binding in `src/data_platform/layer4/unified_access/infrastructure/cursor_codec.py` (FR15; AC13).
- [ ] T059 [P] [I] Implement audit append/acknowledge adaptation with explicit unavailable/failure states and safe metadata serialization in `src/data_platform/layer4/unified_access/infrastructure/audit.py` (FR16).
- [ ] T060 [P] [I] Implement atomic quota adaptation with explicit unavailable/failure states and no M01-owned counter storage in `src/data_platform/layer4/unified_access/infrastructure/quota.py` (FR14).
- [ ] T061 [I] Export concrete adapters only from the infrastructure package and keep them out of public v1 exports in `src/data_platform/layer4/unified_access/infrastructure/__init__.py`.
- [ ] T062 [P] [T] Add request-context trust, missing principal, forged header, and cross-organization identity adapter tests in `tests/layer4/integration/unified_access/test_identity_adapter.py` (AC01, AC02).
- [ ] T063 [P] [T] Add consumer-driven M04 head contract tests for multiple scopes, missing heads, changed heads, and invalid pins in `tests/layer4/integration/unified_access/test_m04_heads_adapter.py` (AC05, AC06, AC07).
- [ ] T064 [P] [T] Add cursor tampering, expiry, rotation, wrong principal, wrong organization, changed policy, changed snapshot, and changed filter tests in `tests/layer4/security/unified_access/test_cursor_codec.py` (AC13).
- [ ] T065 [P] [T] Add audit acknowledgement, append failure, unsafe payload rejection, allowed-response fail-closed, and deny-preservation tests in `tests/layer4/integration/unified_access/test_audit_adapter.py` (AC03, AC09, AC12).
- [ ] T066 [P] [T] Add principal/org quota, atomic reservation, exhaustion, refund policy, and unavailable-backend tests in `tests/layer4/integration/unified_access/test_quota_adapter.py` (AC14).
- [ ] T067 [I] Aggregate adapter readiness without probing protected data or inferring capability from imports alone in `src/data_platform/layer4/unified_access/infrastructure/readiness.py` (FR17).

**Infrastructure checkpoint**: Adapters satisfy their public-port contract suites. No M01 migration or owned database is introduced; cursor keys are references to external secret material, not stored secrets.

---

## Phase 5 — REST surface and composition root

**Purpose**: Expose one thin initial transport and wire only capabilities proven ready.

- [ ] T068 [S] Implement thin REST query and capability handlers that delegate to application use cases and preserve trace/deadline context in `src/data_platform/layer4/unified_access/transport/rest.py` (FR01, FR04, FR11, FR17, FR18).
- [ ] T069 [S] Implement explicit dependency wiring, fake-versus-production separation, operation enablement, and fail-closed startup validation in `src/data_platform/layer4/unified_access/composition.py` (FR07, FR17).
- [ ] T070 [S] Export only module registration and public v1 contracts from `src/data_platform/layer4/unified_access/__init__.py`.
- [ ] T071 [S] Add bounded M01 configuration, checkpoint-controlled enable flags, timeout targets, and cursor-key references without secret values in `src/data_platform/foundation/infrastructure/configuration/settings.py` (FR14, FR15, FR17).
- [ ] T072 [S] Register the M01 REST router and composition provider additively without replacing existing bootstrap behavior in `src/data_platform/bootstrap.py` (FR01, FR18).
- [ ] T073 [S] Map M01 safe errors through the shared API envelope while preserving stable underscore codes and non-leaking status semantics in `src/data_platform/foundation/api/errors.py` (FR11, FR13, FR14, FR19).
- [ ] T074 [S] Document the owned surface, consumed public contracts, lifecycle order, non-owned algorithms, no-persistence decision, and initial REST-only availability in `src/data_platform/layer4/unified_access/README.md`.

**Surface checkpoint**: Only REST is enabled in the initial slice. Internal/MCP parity remains unavailable until a separately owned surface and its checkpoint evidence exist; capability output must say so.

---

## Phase 6 — Cross-layer verification and acceptance coverage

**Purpose**: Prove security, compatibility, determinism, integration, and performance behavior before claiming readiness.

- [ ] T075 [T] Extend import-ownership and forbidden-dependency rules for M01 public, domain, application, ports, infrastructure, and transport packages in `scripts/check_architecture.py`.
- [ ] T076 [P] [T] Add architecture tests preventing Layer 5 internal imports, downstream internal imports, adapter-to-domain leakage, public-to-infrastructure imports, and M01 algorithm ownership in `tests/layer4/architecture/unified_access/test_module_boundaries.py` (FR07).
- [ ] T077 [P] [T] Add REST authentication, validation, trace/deadline propagation, truthful status, capability, shared-error-envelope, and shared-use-case parity tests; also prove unimplemented internal/MCP transports remain disabled in `tests/layer4/integration/unified_access/test_rest_surface.py` (FR01, FR04, FR11, FR17, FR18, FR19; AC15).
- [ ] T078 [P] [T] Add ingress fuzz and boundary tests for bytes, Unicode, scopes, filters, pagination, deadlines, unknown fields, and malformed JSON in `tests/layer4/security/unified_access/test_ingress_validation.py` (FR02, FR14; AC14).
- [ ] T079 [P] [T] Add anonymous, forged-authority, denied-scope, policy-unavailable, and no-discovery assertions across the full composition in `tests/layer4/security/unified_access/test_identity_policy_isolation.py` (AC01, AC02, AC03).
- [ ] T080 [P] [T] Add multi-scope pinning and exact snapshot propagation tests across planner, retriever, composer, response, audit, and cursor fakes in `tests/layer4/integration/unified_access/test_snapshot_propagation.py` (AC05, AC07).
- [ ] T081 [P] [T] Add head-change and policy-version-change race tests proving revalidation occurs after composition and before audit/release in `tests/layer4/integration/unified_access/test_release_revalidation.py` (AC06, AC09).
- [ ] T082 [P] [T] Add required versus optional dependency failure and unsupported-operation acceptance tests using M02-authored plan fixtures in `tests/layer4/integration/unified_access/test_branch_outcomes.py` (AC10, AC11).
- [ ] T083 [P] [T] Add nested field, evidence, provenance, and metadata masking tests proving no prohibited value survives serialization in `tests/layer4/security/unified_access/test_nested_masking.py` (AC12).
- [ ] T084 [P] [T] Add end-to-end pagination tests for cursor tampering and cross-principal, cross-organization, cross-policy, cross-snapshot, and cross-filter reuse in `tests/layer4/security/unified_access/test_cursor_binding.py` (AC13).
- [ ] T085 [P] [T] Add audit-log and application-log redaction tests for query text, credentials, raw rows, embeddings, graph payloads, and internal exception details in `tests/layer4/security/unified_access/test_observability_redaction.py` (FR13, FR16).
- [ ] T086 [T] Implement the CP01 fake-boundary acceptance suite covering one allowed result, all deny/failure terminals, deterministic replay, cancellation, and honest capability in `tests/layer4/e2e/unified_access/test_cp01_fake_boundary.py` (AC01–AC04, AC08–AC12, AC14, AC16).
- [ ] T087 [T] After M02, M03, M04, and M06 public contracts are accepted, implement the real structured-plus-lineage producer/consumer integration suite in `tests/layer4/integration/unified_access/test_cp02_structured_lineage.py` (AC04–AC11).
- [ ] T088 [T] After T087 passes with release-eligible snapshots, implement the real REST structured-plus-lineage journey with safe audit acknowledgement in `tests/layer4/e2e/unified_access/test_cp02_rest_journey.py` (AC04, AC05, AC09, AC10).
- [ ] T089 [P] [T] Add concealment tests proving safe errors never reveal resource existence, scope membership, snapshot topology, policy internals, dependency addresses, or stack details in `tests/layer4/security/unified_access/test_error_concealment.py` (FR13; AC01, AC02, AC03, AC11).
- [ ] T090 [P] [T] Add organization, principal, scope, policy-version, and cursor isolation tests under concurrent requests in `tests/layer4/security/unified_access/test_cross_context_isolation.py` (FR03, FR05, FR15).
- [ ] T091 [P] [T] Add identical-input replay tests with fixed clock, fixed public-contract responses, stable ordering, and byte-identical safe output in `tests/layer4/e2e/unified_access/test_deterministic_replay.py` (FR20; AC16).
- [ ] T092 [P] [T] Add deadline exhaustion and cancellation stress tests proving bounded work, ignored late completions, no post-timeout audit-release path, and no hidden retry amplification in `tests/layer4/performance/unified_access/test_deadline_cancellation.py` (FR09, FR14).
- [ ] T093 [P] [T] Add request/response byte-budget and configured-load tests for accepted CP06 latency, throughput, and resource ceilings in `tests/layer4/performance/unified_access/test_cp06_budgets.py` (FR14).
- [ ] T094 [T] Run contract verification, architecture checks, focused M01 tests, full project tests, lint, and type checks using the commands documented in `specs/018-l4-m01-unified-access/quickstart.md`; fix only M01-owned failures before evidence capture.

**Verification checkpoint**: CP01 may be accepted from fake-boundary evidence. CP02 may be accepted only from real producer/consumer execution; blocked or skipped integration tests are not evidence. Vector, graph, curated, extra transport, and performance capability flags remain unavailable until their own gates pass.

---

## Phase 7 — Evidence, traceability, and truthful publication

**Purpose**: Capture reproducible proof and update status only after the corresponding checks actually pass.

- [ ] T095 [P] [E] Capture CP00 owner approvals, contract hashes, parity results, negative-test results, and exact commands in `integration/layer4/evidence/CP00/README.md`.
- [ ] T096 [P] [E] Capture CP01 fake-boundary environment, dependency versions, command output, acceptance mapping, and known unavailable capabilities in `integration/layer4/evidence/CP01/README.md`.
- [ ] T097 [E] After T087 and T088 pass without skips, capture real producer/consumer versions, snapshot identities, contract hashes, audit acknowledgement, results, and rollback check in `integration/layer4/evidence/CP02/README.md`.
- [ ] T098 [P] [E] After T093 passes against the approved workload, capture CP06 workload, environment, percentile latency, throughput, error rate, resource ceilings, and raw-result references in `integration/layer4/evidence/CP06/README.md`.
- [ ] T099 [E] Update checkpoint states, approvers, evidence links, blocked dependencies, and expiry/revalidation conditions without promoting an unproven gate in `integration/layer4/checkpoints.md`.
- [ ] T100 [E] Update artifact maturity, producer/consumer compatibility, verified versions, and checkpoint evidence links in `integration/layer4/contract-registry.md`.
- [ ] T101 [E] Map every FR01–FR20, BR01–BR10, NFR, and AC01–AC16 to implementing task IDs, test task IDs, and evidence task IDs in `specs/018-l4-m01-unified-access/traceability.md`.
- [ ] T102 [E] Publish only evidence-backed readiness, disabled operations, rollback steps, and remaining owner dependencies in `src/data_platform/layer4/unified_access/README.md`; do not mark M01 complete while required gates are blocked.

---

## Dependency graph and execution order

1. **T001 → T002–T022**: Owner decisions precede final contract publication. T003–T007 and T009–T014 can fan out after T001; T008, T015, T020–T022 converge them.
2. **CP00 → T023–T035**: Domain types consume accepted v1 vocabulary and limits only.
3. **Domain checkpoint → T036–T055**: Ports may be authored in parallel; `ExecuteKnowledgeQuery` starts after the relevant domain types and port protocols exist.
4. **Application checkpoint → T056–T067**: Independent adapters can run in parallel; each adapter must pass its own contract/security suite.
5. **Infrastructure checkpoint → T068–T074**: Composition and transport wiring follow adapter readiness and must fail closed.
6. **Surface checkpoint → T075–T094**: Cross-layer suites can fan out by file. T086 is the CP01 critical path. T087 waits for accepted upstream public contracts; T088 waits for T087.
7. **Verification → T095–T102**: Evidence records facts after checks pass. T099–T102 converge accepted evidence; they must not convert a blocked or skipped result into success.

**Critical path**: T001 → T008 → T020 → T022/CP00 → T028 → T047 → T069 → T086 → T096 → T099 → T101 → T102.
**CP02 path**: accepted M02/M03/M04/M06 contracts → T057 → T087 → T088 → T097 → T099/T100.
**CP06 path**: approved workload and ceilings → T093 → T098 → T099.

## Parallel execution opportunities

- Contract schemas T003–T007, public models T009–T014, and contract suites T017–T019 are separate-file work after their stated prerequisites.
- Domain implementation T023–T024 can start in parallel, followed by separate-file unit suites T030–T035.
- Port definitions T036–T045 and their independent fakes may be developed concurrently before T047 integrates them.
- Infrastructure adapters T056–T060 and adapter suites T062–T066 are independent except for their matching port and contract.
- Security and integration suites T076–T085 and T089–T093 can fan out after the composition checkpoint; CP02 tasks remain gated by real upstream readiness.
- Evidence T095, T096, and T098 may be captured independently after their respective gates; T097 must wait for real CP02 execution.

## Coverage and completion rules

- Domain invariant coverage is explicit: BR01 → T037/T047/T051/T079/T096; BR02 → T026/T038/T033/T080/T081/T097; BR03 → T057/T063/T087/T097; BR04 → T037/T047/T051/T083/T096; BR05 → T027/T041/T034/T082/T097; BR06 → T039/T041/T076/T087/T097; BR07 → T024/T027/T028/T031/T052/T092/T093/T098; BR08 → T012/T013/T049/T054/T083/T085/T089/T096; BR09 → T044/T058/T064/T084/T097; BR10 → T038–T041/T047/T076/T087/T097.
- Non-functional coverage is explicit: NFR01 → T012/T013/T037/T049/T079/T083/T085/T089/T096/T097; NFR02 → T026–T028/T047/T053/T080/T081/T091/T097; NFR03 → T045/T067/T077/T085/T096/T098; NFR04 → T024/T028/T043/T047/T053/T092/T093/T098; NFR05 → T045/T048/T055/T067/T077/T099/T102; NFR06 → T003–T022/T036–T046/T068–T077/T095/T100.
- Every FR, BR, NFR, and AC receives an implementation, verification, and evidence mapping in T101.
- Tests are mandatory; no production task is considered complete solely because a unit test passes when its acceptance criterion requires a real boundary.
- A skipped, quarantined, mocked, or blocked producer/consumer test cannot satisfy CP02 or enable its capability.
- M01 introduces no owned database, migration, policy seed, retrieval index, ranking algorithm, graph traversal, composition algorithm, or cache.
- Capability publication is fail-closed: absence of accepted contract, dependency readiness, or checkpoint evidence means `unavailable`, not inferred readiness.
- Contract → Domain → Application/Ports → Infrastructure/Adapters → Surface → Tests → Evidence order is mandatory unless a task is explicitly marked `[P]` within an already-open phase.
