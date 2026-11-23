---
description: "Dependency-ordered implementation tasks for L4-M08 access policy enforcement"
---

# Tasks: L4-M08 — Access Policy Enforcement

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and
`traceability.md` in this feature directory.
**Owning module**: `src/data_platform/layer4/access_policy/`
**Rule**: execute tasks in architecture order. `[P]` means the task touches a different file and
does not consume another unfinished task in the same parallel group. Tests are mandatory because
the specification contains acceptance criteria.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Define strict frozen common identifiers, checksums, bounded codes, safe errors and version references in `src/data_platform/layer4/access_policy/public/v1/common.py`
- [X] T002 [P] [C] Define `PolicySnapshotV1`, typed grants, obligations and `PolicyDecisionV1` in `src/data_platform/layer4/access_policy/public/v1/policy.py`
- [X] T003 [P] [C] Define verified-principal handoff and immutable `AuthorizedQueryContextV1` in `src/data_platform/layer4/access_policy/public/v1/authorization.py`
- [X] T004 [P] [C] Define producer/stage/dimension enums and `FilterCapabilityProofV1` in `src/data_platform/layer4/access_policy/public/v1/capability.py`
- [X] T005 [P] [C] Define metadata-only `HitDescriptorV1` and `HitPolicyDecisionV1` in `src/data_platform/layer4/access_policy/public/v1/hit.py`
- [X] T006 [P] [C] Define typed redaction actions, receipts and `PostEnforcementResultV1` in `src/data_platform/layer4/access_policy/public/v1/post.py`
- [X] T007 [P] [C] Define policy/pin observations and `RevalidationResultV1` release/retry/deny semantics in `src/data_platform/layer4/access_policy/public/v1/revalidation.py`
- [X] T008 [P] [C] Define allowlisted `SafeAuditProjectionV1` and evidence classification in `src/data_platform/layer4/access_policy/public/v1/audit.py`
- [X] T009 [C] Export the complete V1 public surface without private implementation types in `src/data_platform/layer4/access_policy/public/v1/__init__.py`
- [X] T010 [P] [C] Align the policy/decision design schema with runtime DTO fields and DENY invariants in `specs/025-l4-m08-access-policy-enforcement/contracts/policy-decision-v1.schema.json`
- [X] T011 [P] [C] Align canonical context schema, bounds and fingerprint coverage with runtime DTOs in `specs/025-l4-m08-access-policy-enforcement/contracts/authorized-query-context-v1.schema.json`
- [X] T012 [P] [C] Align capability, hit and POST union schema with runtime DTOs in `specs/025-l4-m08-access-policy-enforcement/contracts/enforcement-v1.schema.json`
- [X] T013 [P] [C] Align revalidation and audit union schema with runtime DTOs in `specs/025-l4-m08-access-policy-enforcement/contracts/revalidation-audit-v1.schema.json`
- [X] T014 [P] [C] Add valid DENY, context, capability, hit, POST, revalidation and audit examples in `specs/025-l4-m08-access-policy-enforcement/contracts/examples/v1-examples.json`
- [X] T015 [C] Version M07 target identity, complete RFC 6901 address coverage, support links and policy/context binding in `src/data_platform/layer4/context_evidence_composer/public/v1/context.py`

**Contract checkpoint**: T001-T015 are reviewed as DRAFT, all four JSON Schemas parse under Draft
2020-12, examples validate, runtime DTO/schema parity is specified, and the M07 producer/consumer
handoff has an explicit compatibility decision. Do not start T016 until this gate passes. DRAFT is
not published or runtime-enabled.

## Phase 2 — Framework-free domain

- [X] T016 [D] Implement normalized identifiers, UTC/deadline values, enum states and finite bounds in `src/data_platform/layer4/access_policy/domain/values.py`
- [X] T017 [P] [D] Implement canonical checksum normalization, authority payload hashing and request/context/output fingerprints in `src/data_platform/layer4/access_policy/domain/fingerprints.py`
- [X] T018 [P] [D] Implement policy effectivity, revocation, checksum and unknown-semantic fail-closed invariants in `src/data_platform/layer4/access_policy/domain/policies.py`
- [X] T019 [P] [D] Implement typed grant sets, historical-access requirements and ordered obligations in `src/data_platform/layer4/access_policy/domain/grants.py`
- [X] T020 [D] Implement canonical non-widening client/policy filter intersection in `src/data_platform/layer4/access_policy/domain/filters.py`
- [X] T021 [D] Implement PRE decision and server-owned context issuance invariants in `src/data_platform/layer4/access_policy/domain/decisions.py`
- [X] T022 [P] [D] Implement required-dimension/stage capability evaluation and zero-call block outcomes in `src/data_platform/layer4/access_policy/domain/capabilities.py`
- [X] T023 [P] [D] Implement metadata completeness, binding and allow/deny rules for per-hit authorization in `src/data_platform/layer4/access_policy/domain/hits.py`
- [X] T024 [D] Implement RFC 6901 normalization, target indexing, complete coverage and deterministic deepest-first action ordering in `src/data_platform/layer4/access_policy/domain/redaction.py`
- [X] T025 [D] Implement support-graph repair and conservative DENIED/INSUFFICIENT/PARTIAL/NO_MATCH/ANSWERED transitions in `src/data_platform/layer4/access_policy/domain/revalidation.py`
- [X] T026 [P] [D] Implement safe audit allowlisting, count bounding and timing buckets in `src/data_platform/layer4/access_policy/domain/audit.py`
- [X] T027 [P] [D] Define stable domain error codes, retryability and concealment semantics in `src/data_platform/layer4/access_policy/domain/errors.py`
- [X] T028 [D] Export only framework-free domain values and services in `src/data_platform/layer4/access_policy/domain/__init__.py`

**Domain checkpoint**: T016-T028 enforce non-widening authority, immutable attempt binding,
deny-by-default, deterministic POST and honest status repair without Pydantic, HTTP, repository or
other module-private imports.

## Phase 3 — Application use cases and ports

- [X] T029 [A] Define verified-principal, policy snapshot, producer capability, snapshot authority, clock and audit ports in `src/data_platform/layer4/access_policy/application/ports.py`
- [X] T030 [A] Implement PRE organization/purpose/scope/mode/asset/source/classification/row/field/history evaluation and context issuance in `src/data_platform/layer4/access_policy/application/pre_authorize.py`
- [X] T031 [P] [A] Implement producer proof verification and mandatory zero-dispatch decisions in `src/data_platform/layer4/access_policy/application/evaluate_capabilities.py`
- [X] T032 [P] [A] Implement bounded metadata-only per-hit decisions before M07 in `src/data_platform/layer4/access_policy/application/authorize_hits.py`
- [X] T033 [A] Implement copy-on-write whole-output POST transformation, graph repair and leak assertions in `src/data_platform/layer4/access_policy/application/enforce_post.py`
- [X] T034 [A] Implement latest-policy plus pin/asset revalidation and whole-request retry request in `src/data_platform/layer4/access_policy/application/revalidate_authority.py`
- [X] T035 [A] Export the five use cases and their port-facing request/result values in `src/data_platform/layer4/access_policy/application/__init__.py`

**Application checkpoint**: T029-T035 depend only on M08 domain and declared ports. POST success is a
release candidate only; only `RevalidationResultV1.outcome == RELEASE` may reach a response surface.

## Phase 4 — Infrastructure and inter-module adapters

- [X] T036 [I] Declare adapter exports without side effects in `src/data_platform/layer4/access_policy/adapters/__init__.py`
- [X] T037 [P] [I] Implement bare-hex and `sha256:` boundary normalization with strict integrity checks in `src/data_platform/layer4/access_policy/adapters/checksums.py`
- [X] T038 [P] [I] Implement immutable fixture-scoped deny-by-default PoC policy catalog with no cache or write API in `src/data_platform/layer4/access_policy/adapters/poc_policy_catalog.py`
- [X] T039 [P] [I] Map the server-verified M01 identity handoff while rejecting client authority claims in `src/data_platform/layer4/access_policy/adapters/m01_principal.py`
- [X] T040 [P] [I] Implement lossless canonical-context mapping and capability interpretation for M02 planning in `src/data_platform/layer4/access_policy/adapters/m02_context.py`
- [X] T041 [P] [I] Implement lossless mapping and pre-limit proof interpretation for M03 structured retrieval in `src/data_platform/layer4/access_policy/adapters/m03_context.py`
- [X] T042 [P] [I] Implement lossless mapping and pre-top-k proof interpretation for M04 semantic retrieval in `src/data_platform/layer4/access_policy/adapters/m04_context.py`
- [X] T043 [P] [I] Implement lossless mapping and pre-path proof interpretation for M05 graph retrieval in `src/data_platform/layer4/access_policy/adapters/m05_context.py`
- [X] T044 [P] [I] Implement lossless mapping, catalog/lineage proof interpretation and pin authority mapping for M06 in `src/data_platform/layer4/access_policy/adapters/m06_context.py`
- [X] T045 [I] Implement accepted M07 contract/checksum/binding verification and complete target/address projection in `src/data_platform/layer4/access_policy/adapters/m07_post.py`
- [X] T046 [I] Combine latest policy observation with M06/L3-M04 snapshot authority results without CURRENT/PINNED fallback in `src/data_platform/layer4/access_policy/adapters/snapshot_revalidation.py`
- [X] T047 [I] Map release/retry/deny, safe errors and audit projections to M01 without individual-stage retry in `src/data_platform/layer4/access_policy/adapters/m01_handoff.py`

**Infrastructure checkpoint**: adapters may consume only versioned public contracts. An
unrepresentable obligation, missing dimension, wrong stage/checksum or absent authority becomes
`UNSUPPORTED`, `NOT_READY` or DENY before the affected call. No migration task exists because M08
owns no persisted state or schema.

## Phase 5 — Public surface and composition

- [X] T048 [S] Document ownership, supported local lane, disabled capabilities and replacement boundary for the PoC reader in `src/data_platform/layer4/access_policy/README.md`
- [X] T049 [P] [S] Expose the owning module namespace without leaking private adapters in `src/data_platform/layer4/access_policy/__init__.py`
- [X] T050 [S] Build the disabled-by-default M08 composition root with explicit ports, deadlines and no cache in `src/data_platform/layer4/access_policy/composition.py`
- [X] T051 [S] Register M08 capability wiring without enabling blocked producer or policy-authority lanes in `src/data_platform/layer4/composition.py`
- [X] T052 [S] Replace M07's boolean accepted bypass with the versioned M08 POST handoff in `src/data_platform/layer4/context_evidence_composer/adapters/m08_post.py`
- [X] T053 [S] Wire M07 provisional output through M08 POST and revalidation while preserving disabled-by-default release in `src/data_platform/layer4/context_evidence_composer/composition.py`

**Surface checkpoint**: every enabled REST/internal/MCP entry must use the same principal, PRE,
capability, hit, POST, revalidation and audit chain. No route may call M08 POST with a boolean bypass
or release POST output without final authority revalidation.

## Phase 6 — Mandatory tests

### Contract and architecture

- [X] T054 [P] [T] Verify strict V1 DTO behavior, bounds, enums, deny constraints and safe serialization in `tests/layer4/contract/access_policy/test_public_contracts_v1.py`
- [X] T055 [P] [T] Verify all runtime DTOs match the four JSON Schemas and every example validates in `tests/layer4/contract/access_policy/test_v1_schema_parity.py`
- [X] T056 [P] [T] Verify lossless M02-M07 mappings reject dropped obligations, wrong versions and unknown fields in `tests/layer4/contract/access_policy/test_producer_consumer_compatibility.py`
- [X] T057 [P] [T] Verify M07 target identity, citation/source resolvability, complete addresses and checksum binding in `tests/layer4/contract/access_policy/test_m07_post_contract.py`
- [X] T058 [P] [T] Enforce module ownership, public-only cross-module imports, framework-free domain and absence of persistence/cache in `tests/layer4/architecture/access_policy/test_module_boundaries.py`

### Domain and application

- [X] T059 [P] [T] Test normalized values, finite bounds, checksum normalization and deterministic fingerprints in `tests/layer4/unit/access_policy/test_values_and_fingerprints.py`
- [X] T060 [P] [T] Test policy effectivity/revoke/checksum failure and grant/obligation invariants in `tests/layer4/unit/access_policy/test_policy_and_grants.py`
- [X] T061 [P] [T] Test canonical intersection never widens client or policy authority across every filter dimension in `tests/layer4/unit/access_policy/test_filter_intersection.py`
- [X] T062 [P] [T] Test PRE matrix, zero-call denials, context issuance and request/attempt replay rejection in `tests/layer4/unit/access_policy/test_pre_authorize.py`
- [X] T063 [P] [T] Test wrong/missing dimension, stage, contract and checksum proofs block dispatch deterministically in `tests/layer4/unit/access_policy/test_capability_evaluation.py`
- [X] T064 [P] [T] Test malformed/stale hit metadata is denied before M07 and cannot alter eligible counts in `tests/layer4/unit/access_policy/test_hit_authorization.py`
- [X] T065 [P] [T] Test RFC 6901 normalization, address resolution, conflicts, coverage and deepest-first action order in `tests/layer4/unit/access_policy/test_redaction_graph.py`
- [X] T066 [P] [T] Test required/optional support removal and conservative final-status transitions in `tests/layer4/unit/access_policy/test_post_status_repair.py`
- [X] T067 [P] [T] Test policy/pin state matrix, deadline handling, immutable attempts and at-most-one whole retry in `tests/layer4/unit/access_policy/test_revalidation.py`
- [X] T068 [P] [T] Test safe error concealment, audit allowlist, bounded counts and forbidden-field rejection in `tests/layer4/unit/access_policy/test_safe_audit_and_errors.py`

### Adapter, integration and acceptance

- [X] T069 [P] [T] Test PoC catalog fixture scope, immutable checksums, effectivity/revoke behavior and lack of stale fallback in `tests/layer4/integration/access_policy/test_poc_policy_catalog.py`
- [X] T070 [P] [T] Test all M02-M07 adapters preserve context bindings and return zero-call unsupported outcomes for current producer gaps in `tests/layer4/integration/access_policy/test_context_and_capability_adapters.py`
- [X] T071 [P] [T] Cover AC01-AC06, AC18 and AC21 through the composed CP01 local PRE/POST lane in `tests/layer4/integration/access_policy/test_cp01_local_candidate.py`
- [X] T072 [P] [T] Cover AC10-AC12 and AC15 with structured/catalog/lineage pre-limit filtering and historical pin rules in `tests/layer4/e2e/access_policy/test_cp02_structured_lineage.py`
- [X] T073 [P] [T] Cover AC07-AC08 and AC21 with semantic exclusion before top-k and denied-candidate rank/count isolation in `tests/layer4/e2e/access_policy/test_cp03_semantic_prefilter.py`
- [X] T074 [P] [T] Cover AC08-AC09 and AC21 with graph exclusion before traversal/path selection and topology concealment in `tests/layer4/e2e/access_policy/test_cp04_graph_prefilter.py`
- [X] T075 [P] [T] Cover AC06 and AC15-AC17 with accepted M07 addresses, all obligations, graph repair and optional/required failures in `tests/layer4/e2e/access_policy/test_cp05_post_enforcement.py`
- [X] T076 [P] [T] Cover AC13-AC14 and AC17-AC19 with policy/head/asset races, transport parity, cursor isolation and one whole retry in `tests/layer4/e2e/access_policy/test_cp06_revalidation_and_transport.py`
- [X] T077 [P] [T] Cover AC01-AC05 and AC19-AC20 with forgery, enumeration, cursor/cache mismatch and response/audit/log/error leak scans in `tests/layer4/security/access_policy/test_authorization_isolation_and_leaks.py`
- [X] T078 [P] [T] Mutation-test duplicate sensitive values across facts, statements, snippets, graph, citations, sources and lineage in `tests/layer4/security/access_policy/test_post_redaction_mutations.py`
- [X] T079 [P] [T] Verify 20 proofs, 500 hits and 5,000 actions remain deadline-aware and POST traversal is indexed O(n) within p95 budgets in `tests/layer4/performance/access_policy/test_enforcement_latency.py`
- [X] T080 [T] Run formatting, Ruff, mypy, full M08 unit/contract/architecture/security suites and the CP01 local lane using commands in `specs/025-l4-m08-access-policy-enforcement/quickstart.md`
- [ ] T081 [T] Run CP02-CP05 only against accepted producer/handoff contracts and CP06 only against real same-SHA policy authority plus four-store dependencies using `specs/025-l4-m08-access-policy-enforcement/quickstart.md`

**Test checkpoint**: no skipped/xfail/placeholder test counts as evidence. Local fixtures establish
only `LOCAL_CANDIDATE`. T072-T075 remain BLOCKED until their producer contracts are accepted; T076,
T079 real budgets and T081 CP06 remain BLOCKED until real same-SHA dependencies are available.

## Phase 7 — Traceability and evidence

- [X] T082 [E] Map every FR01-FR29 and AC01-AC21 to final code, test IDs and actual results in `specs/025-l4-m08-access-policy-enforcement/traceability.md`
- [X] T083 [P] [E] Register reviewed M08 DRAFT contracts, checksums, producers, consumers and compatibility decisions in `integration/layer4/contract-registry.md`
- [X] T084 [E] Record CP00 contract/design review, exact SHA, commands, artifact hashes and unresolved owner acceptances in `integration/layer4/evidence/CP00/l4-m08-contract-and-design.md`
- [X] T085 [E] Record CP01 PRE/POST results as local candidate without promoting real integration in `integration/layer4/evidence/CP01/l4-m08-local-candidate.md`
- [ ] T086 [E] Record CP02 structured/catalog/lineage evidence only after accepted contracts and zero-call assertions pass in `integration/layer4/evidence/CP02/l4-m08-structured-lineage.md`
- [ ] T087 [P] [E] Record CP03 semantic pre-top-k isolation evidence only after accepted producer capability passes in `integration/layer4/evidence/CP03/l4-m08-semantic-prefilter.md`
- [ ] T088 [P] [E] Record CP04 graph pre-path isolation evidence only after accepted producer capability passes in `integration/layer4/evidence/CP04/l4-m08-graph-prefilter.md`
- [ ] T089 [E] Record CP05 accepted M07 POST coverage, graph repair and leak-scan evidence in `integration/layer4/evidence/CP05/l4-m08-post-enforcement.md`
- [ ] T090 [E] Record CP06 real same-SHA policy/revoke/four-store/transport/performance evidence and remaining blockers in `integration/layer4/evidence/CP06/l4-m08-release-candidate.md`
- [X] T091 [E] Update M08 checkpoint status only from accepted evidence while preserving BLOCKED/local-candidate labels elsewhere in `integration/layer4/checkpoints.md`

## Dependencies

1. T001-T015 are the blocking contract checkpoint.
2. T016-T028 depend on the accepted DRAFT shapes from T001-T015; T020 depends on T016 and T019;
   T021 depends on T017-T020; T024-T025 depend on T016-T019 and T017.
3. T029 depends on T001-T009 and T016-T028. T030-T034 depend on T029 plus their matching domain
   services; T035 depends on T030-T034.
4. T036-T047 depend on T001-T035. T045 additionally depends on T015; T046 depends on T007, T025,
   T029 and T044; T047 depends on T008, T034 and T046.
5. T048-T053 depend on T036-T047. T052 depends specifically on T015 and T045; T053 depends on
   T050-T052. Runtime capabilities remain disabled until evidence permits them.
6. T054-T079 depend on the implementation files they verify. T080 depends on T054-T079. T081
   depends on T080 and on accepted external producer/authority contracts and environments.
7. T082-T091 are last. T084 depends on CP00 review; T085 depends on T080; T086-T089 depend on their
   accepted integration runs; T090 depends on T081; T091 depends on T084-T090 and may not promote a
   checkpoint whose required evidence is absent.

## Parallel opportunities

- After T001 establishes common primitives, T002-T008 and T010-T014 can proceed in parallel; T009
  and T015 close the contract phase.
- After T016, independent domain files T017-T019, T022-T023 and T026-T027 can proceed in parallel;
  T020-T021 and T024-T025 retain their listed dependencies.
- T031 and T032 can proceed in parallel after T029; T033 and T034 proceed after their domain inputs.
- T037-T044 can proceed in parallel after ports/use cases are stable; T045-T047 form the ordered
  M07-to-release path.
- T054-T079 are parallel by file once corresponding code exists. This does not waive producer
  acceptance or real-environment gates.
- T087 and T088 evidence packs can proceed independently after their respective CP03/CP04 runs;
  checkpoint mutation T091 remains last.

## Requirement coverage

| Requirements | Implementation tasks | Verification/evidence tasks |
|---|---|---|
| FR01-FR04 | T002, T018, T021, T030, T038-T039 | T054, T060, T062, T069, T071, T077, T084-T085, T090 |
| FR05-FR08 | T003, T019-T021, T030 | T054-T055, T061-T062, T071-T072, T084-T086 |
| FR09 | T003, T040-T045 | T056-T057, T070, T075, T084, T089 |
| FR10-FR11 | T004, T022, T031, T040-T044 | T056, T063, T070, T072-T074, T086-T088 |
| FR12 | T007, T021, T030, T044, T046 | T062, T067, T072, T076, T086, T090 |
| FR13-FR14 | T005, T023, T032 | T064, T072-T076, T086-T090 |
| FR15-FR18 | T006, T024-T025, T033, T045, T052-T053 | T057, T065-T066, T075, T078-T079, T085, T089-T090 |
| FR19-FR21 | T007, T025, T034, T046-T047 | T067, T075-T076, T081, T089-T090 |
| FR22-FR25 | T001, T003, T008, T026-T027, T039, T047, T050-T053 | T068, T071, T076-T077, T085, T090 |
| FR26-FR27 | T016-T017, T022-T025, T030-T034, T050 | T059, T063-T067, T079-T081, T085, T090 |
| FR28-FR29 | T001-T015, T048-T053 | T054-T058, T080-T091 |

## Acceptance coverage

| Acceptance scenarios | Mandatory test tasks | Evidence tasks |
|---|---|---|
| AC01-AC05 | T062, T071, T077 | T085, T090 |
| AC06 | T065-T066, T071, T075, T078 | T085, T089-T090 |
| AC07 | T063, T073 | T087, T090 |
| AC08-AC09 | T063, T073-T074 | T087-T088, T090 |
| AC10-AC12 | T062, T067, T072 | T086, T090 |
| AC13-AC14 | T067, T076 | T090 |
| AC15 | T064, T072, T075 | T086, T089 |
| AC16-AC17 | T066, T075-T076 | T089-T090 |
| AC18 | T071, T076 | T085, T090 |
| AC19 | T076-T077 | T090 |
| AC20 | T068, T077-T078 | T085, T090 |
| AC21 | T063, T071, T073-T074 | T085, T087-T088 |

## Done when

- [ ] Every task has an ID, architecture label, action and exact file path.
- [ ] Contract checkpoint is reviewed and machine-verifiable before implementation.
- [ ] Domain precedes use cases, ports precede adapters, surfaces precede full verification, and
      evidence is last.
- [ ] No migration or cache exists; no private cross-module import or boolean POST bypass remains.
- [ ] FR01-FR29 and AC01-AC21 have implementation, mandatory test and honest evidence coverage.
- [ ] No skip, xfail, fake, PoC fixture or compatibility shim is used to claim real acceptance.
- [ ] DRAFT contracts are not described as published and checkpoint status changes only from
      accepted same-SHA evidence.
