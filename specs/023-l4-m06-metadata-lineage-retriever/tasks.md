---
description: "Dependency-ordered implementation tasks for L4-M06 Metadata & Lineage Retriever"
---

# Tasks: L4-M06 - Metadata & Lineage Retriever

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `traceability.md`.
**Rule**: Tasks follow architecture dependencies, never user-story phases. L4-M06 owns no persistence, migration, API, worker, cache, or producer data.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 - Contract checkpoint

- [X] T001 [C] Implement strict shared V1 identifiers, version/checksum references, authorization context, filter proofs, capability proofs, budgets, and safe errors in `src/data_platform/layer4/metadata_lineage_retriever/public/v1/common.py`.
- [X] T002 [C] Implement `SnapshotAuthorityRequestV1` and `SnapshotAuthorityResultV1` DTOs with CURRENT, PINNED, and REVALIDATE discriminators and success/error exclusivity in `src/data_platform/layer4/metadata_lineage_retriever/public/v1/authority.py`.
- [X] T003 [C] Implement `MetadataLineageExecutionV1`, catalog/lineage directives, typed references, exact bindings, necessity, and failure-policy DTOs in `src/data_platform/layer4/metadata_lineage_retriever/public/v1/execution.py`.
- [X] T004 [C] Implement `MetadataLineageResultV1`, catalog items, evidence chains, nodes, edges, locator availability, completeness, M07 instructions, and closed terminal statuses in `src/data_platform/layer4/metadata_lineage_retriever/public/v1/result.py`.
- [X] T005 [C] Export only the reviewed V1 contract surface and stable contract names from `src/data_platform/layer4/metadata_lineage_retriever/public/v1/__init__.py`.
- [X] T006 [C] Create the public-contract package boundary without re-exporting producer internals in `src/data_platform/layer4/metadata_lineage_retriever/public/__init__.py`.
- [X] T007 [P] [T] Add schema-to-Python parity and six example-validation tests for all four V1 contracts in `tests/layer4/contract/metadata_lineage_retriever/test_v1_schema_parity.py`.
- [X] T008 [P] [T] Add strict unknown-field, unknown-enum, unknown-major, discriminator, success/error exclusivity, and additive-diagnostic compatibility tests in `tests/layer4/contract/metadata_lineage_retriever/test_public_contracts_v1.py`.
- [X] T009 [C] Record the implemented V1 symbols, DRAFT maturity, compatibility rules, consumer positions, and explicit no-publication decision in `specs/023-l4-m06-metadata-lineage-retriever/contracts/README.md`.

**Checkpoint C0**: T001-T009 pass review and machine validation before any domain or consumer implementation begins. DRAFT contracts remain non-published.

## Phase 2 - Domain

- [X] T010 [D] Define closed domain error/status categories, safe owner attribution, retryability, and content-free diagnostics in `src/data_platform/layer4/metadata_lineage_retriever/domain/errors.py`.
- [X] T011 [D] Implement immutable execution identities, authorized contexts, canonical sets, exact version/checksum references, locator availability, and bounded numeric values in `src/data_platform/layer4/metadata_lineage_retriever/domain/values.py`.
- [X] T012 [D] Implement CURRENT, PINNED, and revalidation intents plus exact serving-eligible snapshot-binding invariants in `src/data_platform/layer4/metadata_lineage_retriever/domain/bindings.py`.
- [X] T013 [D] Implement producer capability, selector, anchor, filter, receipt-attestation, locator-hydration, and disabled-cursor decisions in `src/data_platform/layer4/metadata_lineage_retriever/domain/capabilities.py`.
- [X] T014 [D] Implement typed ARTIFACT/RECORD/FACT/CHUNK/DOCUMENT_ELEMENT/GRAPH_NODE/GRAPH_RELATION/CITATION/CATALOG_OBJECT/SOURCE_REFERENCE identities without inferred fallback in `src/data_platform/layer4/metadata_lineage_retriever/domain/references.py`.
- [X] T015 [D] Implement catalog directives, projection allowlists, metadata minimization, classification checks, and catalog-item invariants in `src/data_platform/layer4/metadata_lineage_retriever/domain/catalog.py`.
- [X] T016 [D] Implement verified lineage nodes/edges, selector and membership validation, adjacency, exact-repeat/cycle handling, and traversal bounds in `src/data_platform/layer4/metadata_lineage_retriever/domain/lineage.py`.
- [X] T017 [D] Implement versioned PDF, Mongo, accepted-fact, vector-chunk, graph-node, graph-relation, and catalog completeness profiles with exact gap codes and M07 instructions in `src/data_platform/layer4/metadata_lineage_retriever/domain/completeness.py`.
- [X] T018 [D] Implement the request-local execution state machine, immutable deadline/call/page/retry budgets, terminal-result guards, and deterministic equality rules in `src/data_platform/layer4/metadata_lineage_retriever/domain/execution.py`.
- [X] T019 [D] Export the framework-free domain surface without importing public DTO, adapter, database, transport, or orchestration frameworks in `src/data_platform/layer4/metadata_lineage_retriever/domain/__init__.py`.
- [X] T020 [D] Document domain invariants INV01-INV15, ownership, forbidden fallbacks, initial no-cache/no-cursor profile, and safe observability fields in `src/data_platform/layer4/metadata_lineage_retriever/README.md`.

**Checkpoint D0**: T010-T020 implement all request-local invariants with no framework or cross-module internal import.

## Phase 3 - Application and ports

- [X] T021 [A] Define `CurrentHeadAuthorityPort`, `PinnedSnapshotAuthorityPort`, `ReceiptEligibilityPort`, `CatalogReadPort`, `LineageReadPort`, `TypedReferenceResolverPort`, and `SnapshotRevalidationPort` protocols with bounded public inputs/results in `src/data_platform/layer4/metadata_lineage_retriever/application/ports.py`.
- [X] T022 [A] Implement zero-call authority validation, CURRENT resolution, exact PINNED verification, receipt eligibility, and closed binding outcomes in `src/data_platform/layer4/metadata_lineage_retriever/application/resolve_snapshot.py`.
- [X] T023 [A] Implement fail-before-read filter/capability validation, bounded catalog execution, safe projection, and catalog-only minimization in `src/data_platform/layer4/metadata_lineage_retriever/application/read_catalog.py`.
- [X] T024 [A] Implement typed-reference resolution, bounded producer traversal, exact response validation, claim classification, gap preservation, and M07 handoff in `src/data_platform/layer4/metadata_lineage_retriever/application/trace_lineage.py`.
- [X] T025 [A] Implement response-time head/receipt/policy revalidation with eligible-pin retention, whole-request retry, revoke/deny closure, and late-result discard in `src/data_platform/layer4/metadata_lineage_retriever/application/revalidate_snapshot.py`.
- [X] T026 [A] Export only the five use cases and seven port protocols from `src/data_platform/layer4/metadata_lineage_retriever/application/__init__.py`.

**Checkpoint A0**: T021-T026 depend only on the domain and declared ports; they do not import L3/M08 internals or infrastructure exceptions.

## Phase 4 - Infrastructure and adapters

- [X] T027 [I] Create adapter exports while keeping unavailable producer operations absent rather than stubbed as successful in `src/data_platform/layer4/metadata_lineage_retriever/adapters/__init__.py`.
- [X] T028 [I] Map the accepted M08 PRE/POST authorization context, policy checksum, filters, obligations, and safe denied outcomes into M06 values in `src/data_platform/layer4/metadata_lineage_retriever/adapters/m08_context.py`.
- [X] T029 [I] Map M01 CURRENT/PINNED/revalidation call positions and exact scope intents without granting authority from caller data in `src/data_platform/layer4/metadata_lineage_retriever/adapters/m01_binding.py`.
- [X] T030 [I] Map M02 LINEAGE/CATALOG steps, necessity, on-failure behavior, limits, and inherited deadline without adding fan-out in `src/data_platform/layer4/metadata_lineage_retriever/adapters/m02_step.py`.
- [X] T031 [I] Implement the capability-gated L3-M04 head/receipt/PINNED/revalidation adapter using only accepted public contracts, normalizing missing D-01/D-02/D-08 capabilities to closed NOT_READY outcomes in `src/data_platform/layer4/metadata_lineage_retriever/adapters/l3_head.py`.
- [X] T032 [I] Implement the capability-gated producer-filtered catalog adapter, returning FILTER_UNSUPPORTED with zero broad read while D-03/D-09 remain unmet in `src/data_platform/layer4/metadata_lineage_retriever/adapters/l3_catalog.py`.
- [X] T033 [I] Implement the capability-gated typed reference/lineage adapter, rejecting incomplete selector/node/edge/locator capabilities D-04-D-07 instead of using internal repositories in `src/data_platform/layer4/metadata_lineage_retriever/adapters/l3_lineage.py`.

**Checkpoint I0**: T027-T033 contain all producer translation. No M06 migration exists because the module owns no durable state.

## Phase 5 - Public surface and composition

- [X] T034 [S] Build a capability-disabled composition root that wires only proven producer versions, enforces per-operation gates, and exposes safe health/readiness decisions in `src/data_platform/layer4/metadata_lineage_retriever/composition.py`.
- [X] T035 [S] Export the reviewed M06 public V1 symbols and composition entry points without leaking domain or adapter implementations in `src/data_platform/layer4/metadata_lineage_retriever/__init__.py`.
- [X] T036 [S] Convert the existing thin compatibility module into a deprecated delegation shim that preserves old behavior until parity and caller-migration gates pass in `src/data_platform/layer4/metadata_lineage.py`.
- [X] T037 [S] Register M06 as disabled-by-default in the Layer 4 composition boundary without changing checkpoint status or enabling unsupported operations in `src/data_platform/layer4/composition.py`.
- [X] T038 [S] Document composition inputs, capability enablement/removal conditions, rollout, rollback, and compatibility-shim retirement in `src/data_platform/layer4/metadata_lineage_retriever/README.md`.

**Checkpoint S0**: T034-T038 expose no API or worker because M06 has none; all D-01-D-10 affected paths remain disabled until proven.

## Phase 6 - Tests and verification

- [X] T039 [P] [T] Add immutable value, authorization-context, canonicalization, exact checksum, binding, capability, and budget unit tests in `tests/layer4/unit/metadata_lineage_retriever/test_values_bindings_and_capabilities.py`.
- [X] T040 [P] [T] Add claim-profile tests for PDF, Mongo, accepted fact, vector chunk, graph node/relation, catalog, explicit availability, required/optional gaps, and M07 instructions in `tests/layer4/unit/metadata_lineage_retriever/test_completeness_profiles.py`.
- [X] T041 [P] [T] Add state-machine, terminal immutability, retry/deadline/call/page bounds, cycle termination, exact-version deduplication, and deterministic equality tests in `tests/layer4/unit/metadata_lineage_retriever/test_execution_and_bounds.py`.
- [X] T042 [P] [T] Add CURRENT/PINNED/receipt/omission/stale/revoke/zero-call application tests for FR01-FR07 in `tests/layer4/unit/metadata_lineage_retriever/test_resolve_snapshot.py`.
- [X] T043 [P] [T] Add producer-filter-before-count/limit, metadata-only projection, denied-field, no-broad-read, and cursor-disabled application tests for FR08-FR09 in `tests/layer4/unit/metadata_lineage_retriever/test_read_catalog.py`.
- [X] T044 [P] [T] Add exact typed reference, node/edge/membership/checksum/locator/code-point validation and safe-subchain tests for FR10-FR18 in `tests/layer4/unit/metadata_lineage_retriever/test_trace_lineage.py`.
- [X] T045 [P] [T] Add eligible-pin, head replacement, receipt loss, policy drift, revoke, whole-request retry, and late-result discard tests for FR24 in `tests/layer4/unit/metadata_lineage_retriever/test_revalidate_snapshot.py`.
- [X] T046 [P] [T] Add M01/M02/M08 mapping tests proving caller fields cannot widen authority, budgets, selectors, filters, or failure policy in `tests/layer4/unit/metadata_lineage_retriever/test_orchestration_adapters.py`.
- [X] T047 [P] [T] Add L3 adapter status-normalization, capability negotiation, unsupported-operation zero-call, selector/max-edge, and no-internal-fallback tests in `tests/layer4/unit/metadata_lineage_retriever/test_l3_adapters.py`.
- [X] T048 [P] [T] Automate AC01-AC04 for PDF, Mongo, accepted-fact, and vector-map evidence using exact public fixtures in `tests/layer4/integration/metadata_lineage_retriever/test_document_record_fact_vector.py`.
- [X] T049 [P] [T] Automate AC05-AC07 for relation-specific edge proof, required gaps, optional gaps, and assertion-support decisions in `tests/layer4/integration/metadata_lineage_retriever/test_graph_and_gap_handoff.py`.
- [X] T050 [P] [T] Automate AC08-AC10 for PARTIAL omissions, CURRENT/PINNED isolation, v1-to-v2 race, eligible pin, retry, and revoke in `tests/layer4/integration/metadata_lineage_retriever/test_snapshot_selection_and_races.py`.
- [X] T051 [P] [T] Automate AC11-AC13 for tenant denial, catalog-only output, filter unsupported, and zero title/locator/count/cursor/timing leakage in `tests/layer4/security/metadata_lineage_retriever/test_catalog_authorization_and_minimization.py`.
- [X] T052 [P] [T] Automate AC14-AC19 for cycles, deterministic isolation, missing dependency, REQUIRED/OPTIONAL timeout, code-point offsets, and midflight revoke in `tests/layer4/integration/metadata_lineage_retriever/test_resilience_and_revalidation.py`.
- [X] T053 [P] [T] Add producer/consumer compatibility tests for D-01-D-10, including accepted-version matrices and closed behavior for every unavailable DRAFT capability, in `tests/layer4/contract/metadata_lineage_retriever/test_producer_consumer_compatibility.py`.
- [X] T054 [P] [T] Add forbidden framework, persistence, raw-source, internal Layer 1/2/3/M08, cross-module repository, and dependency-direction import tests in `tests/layer4/architecture/metadata_lineage_retriever/test_module_boundaries.py`.
- [X] T055 [P] [T] Add safe telemetry, producer-exception redaction, cross-tenant indistinguishability, cursor/cache rejection, injection-resistant identifiers, and secret/PII non-leakage tests in `tests/layer4/security/metadata_lineage_retriever/test_redaction_and_isolation.py`.
- [X] T056 [P] [T] Add disabled-default, selective-capability wiring, rollback, compatibility-shim parity, and no-persistence composition tests in `tests/layer4/integration/metadata_lineage_retriever/test_composition.py`.
- [X] T057 [P] [T] Add local candidate M03-hit -> M06-lineage -> M07-instruction flows through M08 PRE/POST for CP02 and compound structured/vector/graph cases for CP05 in `tests/layer4/integration/metadata_lineage_retriever/test_cp02_cp05_local_candidates.py`.
- [X] T058 [P] [T] Add warm structured/lineage p50/p95 measurement with corpus, pins, call count, cache-disabled state, and component breakdown in `tests/layer4/performance/metadata_lineage_retriever/test_local_latency.py`.
- [X] T059 [T] Run formatting, lint, typing, contract, unit, architecture, security, integration, and performance gates over `src/data_platform/layer4/metadata_lineage_retriever/` and `tests/layer4/`, fixing all failures without skips or xfails.

**Checkpoint T0**: T039-T059 automate all 19 acceptance scenarios and FR01-FR30. Fake/local candidates remain local evidence and cannot promote CP02/CP05/CP06.

## Phase 7 - Evidence and traceability

- [X] T060 [E] Record the reviewed operation/owner/consumer/version/field/error/policy/maturity/unlock matrix, contract commands, immutable SHA, and remaining D-01-D-10 blockers in `integration/layer4/evidence/CP00/l4-m06-contract-matrix.md`.
- [X] T061 [E] When real L3-M04 and M01/M02/M07/M08 dependencies are available, record CURRENT/PINNED/receipt/checksum/selector/omission/revoke real-flow commands and results without overstating blocked status in `integration/layer4/evidence/CP02/l4-m06-lineage-flow.md`.
- [X] T062 [E] When real compound producers are available, record structured/vector/graph node-and-edge support, gaps, assertion decisions, environment, fixtures, and immutable SHA in `integration/layer4/evidence/CP05/l4-m06-compound-evidence.md`.
- [X] T063 [E] When real stores are available, record v1-to-v2, denied-first-page, catalog-only, dependency failure, midflight policy/revoke, p50/p95, corpus, pins, cache/call state, and breakdown without promoting unmet gates in `integration/layer4/evidence/CP06/l4-m06-real-stores-and-performance.md`.
- [X] T064 [E] Update every FR/AC/SC row with implemented code, automated test, evidence path, and honest checkpoint status in `specs/023-l4-m06-metadata-lineage-retriever/traceability.md`.
- [X] T065 [E] Update reproducible validation, focused test, enablement, rollback, and known-blocker commands after implementation in `specs/023-l4-m06-metadata-lineage-retriever/quickstart.md`.

**Checkpoint E0**: Evidence is last. A missing producer, skipped test, fake adapter, compatibility shim, schema-only result, or local benchmark cannot be reported as a real checkpoint PASS.

## Dependencies and parallel work

- T001 is the shared V1 foundation; T002-T004 depend on T001. T005-T006 depend on T002-T004. T007-T008 may run in parallel after T005-T006. T009 and checkpoint C0 depend on T007-T008.
- T010-T020 start only after C0. Their implementation order is T010 -> T011 -> T012/T013/T014 -> T015/T016 -> T017 -> T018 -> T019/T020.
- T021 depends on D0. T022-T025 depend on T021 and their relevant domain values; T026 depends on T022-T025.
- T027-T033 start only after A0. T028-T030 may be developed in parallel; T031-T033 may be developed in parallel but must remain capability-gated for unmet D-01-D-10 rows.
- T034 depends on I0. T035-T037 depend on T034; T038 depends on T035-T037. No API, worker, migration, or cache task is required.
- T039-T058 start only after S0. Every `[P]` test task writes a different file and may run in parallel against the frozen surface. T059 depends on all of them.
- T060-T065 start only after T0. T061-T063 additionally depend on their named real external capabilities; when unavailable, record BLOCKED with evidence rather than fabricate success. T064-T065 depend on T060-T063.

## Requirement coverage

| Requirements | Implementation tasks | Test tasks | Evidence tasks |
|---|---|---|---|
| FR01-FR07; AC08-AC10, AC16 | T011-T013, T018, T021-T022, T025, T028-T031, T034 | T039, T041-T042, T045-T047, T050, T052-T053, T056 | T060-T061, T064 |
| FR08-FR09; AC11-AC13 | T013, T015, T021, T023, T028, T030, T032, T034 | T043, T046-T047, T051, T053, T055-T056 | T060, T063-T064 |
| FR10-FR18; AC01-AC07, AC18 | T011, T014, T016-T017, T021, T024, T028, T030, T033 | T039-T040, T044, T046-T049, T052-T053, T057 | T060-T062, T064 |
| FR19-FR20; AC14-AC15 | T013, T016, T018, T021, T024, T032-T034 | T039, T041, T044, T047, T052-T053, T055 | T061-T062, T064 |
| FR21-FR23; AC06, AC16-AC17 | T010, T017-T018, T021-T025, T031-T034 | T040-T047, T049, T052-T053, T055-T057 | T061-T062, T064 |
| FR24; AC10, AC19 | T012, T018, T021, T025, T028-T031, T034 | T041, T045-T047, T050, T052, T056-T057 | T061, T063-T064 |
| FR25-FR29; AC11, AC13, AC15-AC16, AC19 | T001-T009, T013, T018-T020, T021, T027-T038 | T007-T008, T039, T041, T047, T051-T056 | T060, T063-T065 |
| FR30; AC01-AC07, AC17 | T004, T017, T024, T030, T033-T035 | T040, T044, T048-T049, T052, T057 | T061-T062, T064 |
| SC01-SC07 | T001-T059 | T007-T008, T039-T059 | T060-T062, T064 |
| SC08-SC09 | T034, T058-T059 | T050-T058 | T061-T064 |

## Done when

- [ ] Every task has an ID, phase label, action, and exact repository path.
- [ ] Contracts and compatibility pass before consumers; domain precedes use cases; ports precede adapters; evidence is last.
- [ ] All 30 FRs, 19 ACs, nine SCs, INV01-INV15, and D-01-D-10 have implementation, test, or honest evidence coverage.
- [ ] No skipped/xfail test, fake adapter, shim, schema-only validation, local benchmark, or design artifact is counted as real checkpoint evidence.
- [ ] DRAFT contracts are not described as published, accepted, or runtime-ready.
- [ ] All unsupported producer capabilities remain disabled and fail closed without internal fallback.
