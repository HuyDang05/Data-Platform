---
description: "Dependency-ordered L1-M02 business-logic implementation tasks"
---

# Tasks: L1-M02 — Connector & Protocol Adapters

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `traceability.md`.  
**Owning module**: `L1-M02` (`data_platform.layer1.connector_adapters`).  
**Scope**: Business logic, versioned contracts, deterministic fakes/tests, and non-checkpoint evidence only. Provider transports/SDKs, environment, migrations, security hardening, performance engineering, production composition, and CP02 PASS are deferred.  
**Rule**: Tasks follow architecture dependencies, never user-story or provider-feature phases.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Record the reviewed owner/consumer/maturity outcome for L1-C03, L1-C04, L1-C05, L1-C10, ErrorV1, CursorV1, compatibility reports, and the M01-owned descriptor-reader port in `integration/layer1/contract-registry.md` without claiming deployment or CP02 completion.
- [X] T002 [P] [C] Finalize descriptor identity and SELECT/EXACT request semantics in `specs/002-l1-m02-connector-adapters/contracts/adapter-descriptor-v1.schema.json`, `specs/002-l1-m02-connector-adapters/contracts/adapter-descriptor-request-v1.schema.json`, `specs/002-l1-m02-connector-adapters/contracts/examples/adapter-descriptor-v1.json`, and `specs/002-l1-m02-connector-adapters/contracts/examples/adapter-descriptor-request-v1.json` (BR01, BR03, AC01–02).
- [X] T003 [P] [C] Finalize error and compatibility decisions, stable reason codes, status behavior, and examples in `specs/002-l1-m02-connector-adapters/contracts/normalized-adapter-error-v1.schema.json`, `specs/002-l1-m02-connector-adapters/contracts/adapter-compatibility-report-v1.schema.json`, `specs/002-l1-m02-connector-adapters/contracts/examples/normalized-adapter-error-v1.json`, and `specs/002-l1-m02-connector-adapters/contracts/examples/adapter-compatibility-report-v1.json` (BR01, BR06, BR13–14, AC02, AC10–12).
- [X] T004 [P] [C] Finalize cursor binding and M03-owned technical discovery shapes/examples in `specs/002-l1-m02-connector-adapters/contracts/provider-cursor-v1.schema.json`, `specs/002-l1-m02-connector-adapters/contracts/technical-discovery-v1.schema.json`, `specs/002-l1-m02-connector-adapters/contracts/examples/provider-cursor-v1.json`, and `specs/002-l1-m02-connector-adapters/contracts/examples/technical-discovery-v1.json` (BR02, BR05, BR07–12, AC03–09).
- [X] T005 [P] [C] Finalize technical validation success/failure invariants and example in `specs/002-l1-m02-connector-adapters/contracts/technical-validation-v1.schema.json` and `specs/002-l1-m02-connector-adapters/contracts/examples/technical-validation-v1.json` (BR02, BR04, BR13, AC09–11).
- [X] T006 [P] [C] Finalize L1-C10 open/handle/page/close union, reference binding, and Layer-2-only payload classification in `specs/002-l1-m02-connector-adapters/contracts/public-connector-sdk-v1.schema.json` and `specs/002-l1-m02-connector-adapters/contracts/examples/public-connector-sdk-v1.json` (BR02, BR14, AC12).
- [X] T007 [C] Implement strict immutable shared contract primitives, `AdapterPin`, enums, version checks, UUID/time validation, and forbidden-extra-field behavior in `src/data_platform/layer1/connector_adapters/contracts/v1/common.py`.
- [X] T008 [C] Implement L1-C03 descriptor plus M01 SELECT/EXACT request/response contract models in `src/data_platform/layer1/connector_adapters/contracts/v1/descriptors.py` (BR01, BR03, AC01–02).
- [X] T009 [P] [C] Implement `NormalizedAdapterErrorV1` and its closed code/category/retryability catalog in `src/data_platform/layer1/connector_adapters/contracts/v1/errors.py` (BR06, BR13, AC09–11).
- [X] T010 [P] [C] Implement `AdapterCompatibilityReportV1`, dimension results, reasons, and warnings in `src/data_platform/layer1/connector_adapters/contracts/v1/compatibility.py` (BR14, AC12).
- [X] T011 [P] [C] Implement L1-C04 validation outcome/fact models and error correlation in `src/data_platform/layer1/connector_adapters/contracts/v1/validation.py` (BR02, BR04, BR13, AC09–11).
- [X] T012 [P] [C] Implement M03-owned L1-C05 candidate DTOs, the closed technical-item union, ordering, and `ProviderCursorV1` in `src/data_platform/layer1/connector_adapters/contracts/v1/discovery.py` without M03 internal imports (BR02, BR05, BR07–12, AC03–09).
- [X] T013 [P] [C] Implement L1-C10 reference/open/handle/page/close models with payload legal only in `ReaderPageV1.items` in `src/data_platform/layer1/connector_adapters/contracts/v1/reader.py` (BR02, BR14, AC12).
- [X] T014 [C] Export only reviewed public v1 contract types from `src/data_platform/layer1/connector_adapters/contracts/v1/__init__.py` and `src/data_platform/layer1/connector_adapters/contracts/__init__.py`.
- [X] T015 [P] [T] Add Draft 2020-12 schema/example validation plus wrong-field, wrong-enum, wrong-checksum, payload-in-discovery, and cross-boundary cursor negatives in `tests/layer1/contract/connector_adapters/test_json_schemas.py` (BR01–03, BR05, BR13–14, AC01–02, AC09–12).
- [X] T016 [P] [T] Add strict Pydantic model/JSON-schema parity and serialization boundary tests in `tests/layer1/contract/connector_adapters/test_contract_models.py` (BR02, BR04, BR13–14, AC11–12).
- [X] T017 [C] Record contract review state, compatibility rules, ownership, examples, and deferred operational limits in `specs/002-l1-m02-connector-adapters/contracts/README.md`; keep every unapproved contract DRAFT.

**Contract checkpoint**: T001–T017 must pass machine verification and receive the required Wave S2 review outcome before T018 begins. DRAFT files are non-executable and must not be described as published.

## Phase 2 — Domain

- [X] T018 [D] Create the M02 module/domain package boundaries and public module marker in `src/data_platform/layer1/connector_adapters/__init__.py` and `src/data_platform/layer1/connector_adapters/domain/__init__.py`.
- [X] T019 [D] Implement framework-free `AdapterDescriptor`, semantic version, status, capability, `AdapterPin`, and internal `AdapterBinding` invariants in `src/data_platform/layer1/connector_adapters/domain/descriptors.py` (BR01, BR03, BR14, AC01–02, AC12).
- [X] T020 [D] Implement immutable catalog construction, duplicate/conflicting-checksum rejection, unique ENABLED-family selection, exact resolution, and no-latest fallback in `src/data_platform/layer1/connector_adapters/domain/registry.py` (BR01, BR03, AC01–02).
- [X] T021 [P] [D] Implement pure compatibility dimensions and `COMPATIBLE`/`DEPRECATED`/`INCOMPATIBLE` decisions in `src/data_platform/layer1/connector_adapters/domain/compatibility.py` (BR01, BR14, AC02, AC12).
- [X] T022 [P] [D] Implement normalized domain error codes/categories/retryability and native-detail-free failure values in `src/data_platform/layer1/connector_adapters/domain/errors.py` (BR06, BR13, AC09–11).
- [X] T023 [P] [D] Implement cursor binding, checksum, expiry/corruption checks, and no-silent-restart rules in `src/data_platform/layer1/connector_adapters/domain/cursors.py` (BR05, BR14, AC04–09, AC12).
- [X] T024 [P] [D] Implement the closed canonical technical metadata union, deterministic qualified-name ordering, and absent/null-not-inferred rules in `src/data_platform/layer1/connector_adapters/domain/technical_metadata.py` (BR02, BR07–12, AC03–08).
- [X] T025 [P] [D] Implement reader reference/config/pin/scope/capability matching and OPEN→CLOSED state invariants in `src/data_platform/layer1/connector_adapters/domain/reader.py` without payload access from Layer 1 (BR02, BR14, AC12).
- [X] T026 [D] Define the provider-policy protocol and shared prohibited-operation vocabulary in `src/data_platform/layer1/connector_adapters/domain/provider_policies/__init__.py`.
- [X] T027 [P] [D] Implement pure PostgreSQL permitted-operation and metadata normalization policy in `src/data_platform/layer1/connector_adapters/domain/provider_policies/postgresql.py` (BR07, AC03).
- [X] T028 [P] [D] Implement pure MongoDB permitted-operation, validator-UNAVAILABLE, and metadata normalization policy in `src/data_platform/layer1/connector_adapters/domain/provider_policies/mongodb.py` (BR08, AC04).
- [X] T029 [P] [D] Implement pure S3-compatible permitted-operation and object-metadata normalization policy in `src/data_platform/layer1/connector_adapters/domain/provider_policies/s3_compatible.py` (BR09, AC05).
- [X] T030 [P] [D] Implement pure Google Drive permitted-operation and file-metadata normalization policy in `src/data_platform/layer1/connector_adapters/domain/provider_policies/google_drive.py` (BR10, AC06).
- [X] T031 [P] [D] Implement pure REST/OpenAPI permitted-operation, scoped descriptor, and no-business-response policy in `src/data_platform/layer1/connector_adapters/domain/provider_policies/rest_openapi.py` (BR11, AC07).
- [X] T032 [P] [D] Implement pure MCP descriptor-only operation policy that forbids resource/tool/prompt execution in `src/data_platform/layer1/connector_adapters/domain/provider_policies/mcp.py` (BR12, AC08).
- [X] T033 [D] Add the approved source-type→baseline-adapter-major rule used only before DRAFT creation in `src/data_platform/layer1/source_registry/domain/policies.py` (BR03, M02-CL-02).

**Domain checkpoint**: T018–T033 complete framework-free invariants. No Pydantic, provider SDK, M01/M03 repository, network client, or ORM import is permitted in M02 domain files.

## Phase 3 — Application and ports

- [X] T034 [A] Implement provider-neutral application request/result mappings that translate public contracts to domain values in `src/data_platform/layer1/connector_adapters/application/models.py`.
- [X] T035 [A] Define deterministic provider-fact, factory-binding, technical-validation/discovery, and reader capability ports without provider SDK types in `src/data_platform/layer1/connector_adapters/application/ports.py` (BR02, BR04–06).
- [X] T036 [A] Implement pre-DRAFT descriptor selection against the immutable catalog in `src/data_platform/layer1/connector_adapters/application/select_adapter.py` (BR01, BR03, AC01–02).
- [X] T037 [P] [A] Implement exact source-type/key/version/checksum resolution and disabled/deprecated behavior in `src/data_platform/layer1/connector_adapters/application/resolve_adapter.py` (BR01, BR03, AC01–02).
- [X] T038 [P] [A] Implement side-effect-free compatibility assessment and report mapping in `src/data_platform/layer1/connector_adapters/application/assess_compatibility.py` (BR14, AC12).
- [X] T039 [P] [A] Implement deterministic validation-fact normalization into L1-C04 without owning M03 run state in `src/data_platform/layer1/connector_adapters/application/validate_technical_facts.py` (BR02, BR13, AC09–11 business portion).
- [X] T040 [P] [A] Implement deterministic six-source metadata/page normalization into M03-owned L1-C05 with cursor binding in `src/data_platform/layer1/connector_adapters/application/normalize_discovery.py` (BR02, BR05, BR07–12, AC03–09 business portion).
- [X] T041 [P] [A] Implement L1-C10 open/close business validation without provider payload retrieval in `src/data_platform/layer1/connector_adapters/application/open_reader.py` (BR02, BR14, AC12).
- [X] T042 [A] Implement the M02 façade that satisfies the M01-owned SELECT/EXACT descriptor-reader protocol without exposing factories in `src/data_platform/layer1/connector_adapters/application/descriptor_reader.py` (M02-CL-01/02).
- [X] T043 [A] Extend `AdapterDescriptorFact` status/capability data and replace source-type-only lookup with `select_for_new_config` plus `get_exact` in `src/data_platform/layer1/source_registry/application/ports/facts.py` (M02-CL-01/02).
- [X] T044 [A] Select or verify an exact pin before constructing configuration v1, preserve caller-intent idempotency hashing, and commit the pin with the new source/DRAFT in `src/data_platform/layer1/source_registry/application/commands/register_source.py` (BR03, AC01, M02-CL-02).
- [X] T045 [P] [A] Select or verify an exact pin before constructing the next immutable DRAFT and preserve replay semantics in `src/data_platform/layer1/source_registry/application/commands/create_config_version.py` (BR03, AC01, M02-CL-02).
- [X] T046 [A] Replace the publish-time source-type-only boolean check with exact pin/status/compatibility validation in `src/data_platform/layer1/source_registry/application/commands/publish_config_version.py` (BR01, BR03, AC01–02).

**Application checkpoint**: T034–T046 compile against reviewed contracts; M01 owns its consumer port and persistence transaction, while M02 owns selection/resolution behavior and never writes M01 state.

## Phase 4 — Infrastructure and provider adapters

No `[I]` task is authorized in this business-logic slice. Do not create provider SDK adapters, network clients, secret/TLS/egress runtime, retry executors, telemetry, database state, or migrations. Those require a later reviewed plan.

## Phase 5 — Public surface and local composition

- [X] T047 [S] Export only the reviewed M02 public contract and application façade symbols from `src/data_platform/layer1/connector_adapters/application/__init__.py` and `src/data_platform/layer1/connector_adapters/__init__.py`.
- [X] T048 [S] Build a module-local deterministic catalog/façade composition from supplied descriptor/factory bindings in `src/data_platform/layer1/connector_adapters/composition.py`; do not edit `src/data_platform/bootstrap.py` or enable global Layer 1 composition.

**Surface checkpoint**: T047–T048 expose no API route, worker, provider client, global bootstrap, or production activation. C10 remains a public contract boundary, not an operational Layer 2 reader.

## Phase 6 — Tests

- [X] T049 [P] [T] Add descriptor/status/duplicate/conflicting-checksum/selection/exact-resolution/no-upgrade tests in `tests/layer1/unit/connector_adapters/test_registry.py` (BR01, BR03, AC01–02).
- [X] T050 [P] [T] Add compatibility matrices for minor preservation, major breaks, runtime/protocol/capability/status decisions, and no pin mutation in `tests/layer1/unit/connector_adapters/test_compatibility.py` (BR14, AC12).
- [X] T051 [P] [T] Add normalized error classification and cursor binding/corruption/expiry/no-silent-restart tests in `tests/layer1/unit/connector_adapters/test_errors_and_cursors.py` (BR05–06, BR13, AC09–11 business portion).
- [X] T052 [P] [T] Add deterministic technical-item ordering, absent/null behavior, payload rejection, and reader-state separation tests in `tests/layer1/unit/connector_adapters/test_metadata_and_reader.py` (BR02, BR05, BR14, AC04–09, AC12 business portion).
- [X] T053 [P] [T] Add six-source permitted/prohibited operation and canonical metadata policy matrices in `tests/layer1/unit/connector_adapters/test_provider_policies.py` (BR07–12, AC03–08 business portion, L1-NFR-05 policy portion).
- [X] T054 [P] [T] Add selection, exact resolution, compatibility, validation-fact, discovery-page, and reader-open application tests with deterministic ports in `tests/layer1/unit/connector_adapters/test_application.py` (BR01–14 business portion).
- [X] T055 [T] Update descriptor fakes for SELECT/EXACT/status/capability behavior and zero-factory-call assertions in `tests/layer1/unit/source_registry/fakes.py`.
- [X] T056 [P] [T] Prove register selects/verifies before DRAFT construction, persists the exact pin, fails atomically, and replays the original pinned result in `tests/layer1/unit/source_registry/test_register_source.py` (AC01–02, M02-CL-02).
- [X] T057 [P] [T] Prove create-config selection/verification, immutable exact pin persistence, rollback, and replay behavior in `tests/layer1/unit/source_registry/test_version_and_update.py` (AC01–02, M02-CL-02).
- [X] T058 [P] [T] Prove publish uses source type plus exact key/version/checksum/status and rejects null/mismatch/disabled without implicit upgrade in `tests/layer1/unit/source_registry/test_publish.py` (BR01, BR03, AC01–02).
- [X] T059 [P] [T] Preserve historical L1-C02 v1 null-pin readability while asserting every new producer result includes a pin in `tests/layer1/contract/source_registry/test_consumer_compatibility.py` (BR14, AC12).
- [X] T060 [P] [T] Add module/dependency checks for framework-free domain, no provider SDKs, M01 consumer-only imports, M03-owned C05 boundary, and discovery/reader separation in `tests/layer1/architecture/test_connector_adapter_boundaries.py` (BR02, L1-NFR-18, L1-NFR-21).
- [X] T061 [T] Add the deterministic PostgreSQL business journey pin→exact resolution→fake validation/discovery→close in `tests/layer1/e2e/checkpoints/test_cp02_connector_business_journey.py`, label its result `BUSINESS_LOGIC_ONLY`, and keep CP02 DRAFT (BR01–07, BR13–14; AC01–03, AC12).

**Test checkpoint**: T049–T061 pass without network, provider account, secret, database, container, migration, benchmark, or global bootstrap. Tests may prove policy and contract portions of AC03–AC11 but must not claim their deferred operational assertions.

## Phase 7 — Verification and evidence

- [X] T062 [T] Run format, lint, strict typing, contract, unit, architecture, and existing M01 regression gates from `specs/002-l1-m02-connector-adapters/quickstart.md`, then record exact commands/results in `integration/layer1/evidence/l1-m02-business-logic-gates.md`.
- [X] T063 [T] Run the deterministic business journey from `tests/layer1/e2e/checkpoints/test_cp02_connector_business_journey.py` and append its `BUSINESS_LOGIC_ONLY` result to `integration/layer1/evidence/l1-m02-business-logic-gates.md` without marking CP02 PASS.
- [X] T064 [E] Replace planned mappings with task/code/test/result references and explicitly retain deferred AC/NFR portions in `specs/002-l1-m02-connector-adapters/traceability.md`.
- [X] T065 [E] Reconcile the stale module statement and add L1-M02 business-only requirement→contract→task→test→evidence mappings in `integration/layer1/traceability.md`.
- [X] T066 [E] Update `integration/layer1/checkpoints.md` to report only the verified business-logic status, keep `L1-CP02` DRAFT, and list provider integration, environment, security, performance, and production activation as pending.
- [X] T067 [E] Finalize `integration/layer1/evidence/l1-m02-business-logic-gates.md` with commit, contract versions, commands, results, deferred AC03–AC11 operational assertions, deferred L1-NFR-01, L1-NFR-02, L1-NFR-03, L1-NFR-05, L1-NFR-07, L1-NFR-08, L1-NFR-09, L1-NFR-14, L1-NFR-15, and L1-NFR-16 portions, and the explicit no-CP02-PASS statement.

**Evidence checkpoint**: T062–T067 are last. No skip, xfail, deterministic fake, or policy-only assertion may be presented as provider/security/performance/environment evidence.

## Dependencies

- T001–T017 are the blocking contract checkpoint. No production implementation starts before their reviewed outcome.
- T007 precedes T008–T014. T002–T006 precede their matching contract models and contract tests.
- T018 precedes all other M02 source files. T019 precedes T020–T025; T026 precedes T027–T032.
- T019–T033 complete before T034–T046. T020 precedes T036–T038 and T042; T022–T024 precede T039–T041.
- T043 precedes T044–T046. T036/T037/T042 precede the coordinated M01 command changes T044–T046.
- Phase 4 intentionally has no tasks; T047–T048 follow the application checkpoint and must not add deferred infrastructure.
- T015–T016 pass before domain implementation; T049–T061 follow T047–T048 and the corresponding source task.
- T055 precedes M01 tests T056–T059 and the deterministic journey T061.
- T062 follows all implementation and test tasks. T063 follows T061 and T062. T064–T067 follow T062–T063 and are the final tasks.

## Parallel opportunities

- T002–T006 can run in parallel after T001 because they touch separate schema/example groups.
- T009–T013 can run in parallel after T007; T015–T016 can run in parallel after T008–T014.
- T021–T025 can run in parallel after T019; T027–T032 can run in parallel after T026.
- T037–T041 can run in parallel after their domain/contract prerequisites; T044 and T045 can run in parallel after T043 and T042.
- T049–T054 and T056–T060 can run in parallel when their source files and T055 dependency are satisfied.
- Evidence tasks are deliberately sequential because they aggregate the same verified results and must remain last.

## Requirement coverage

| Requirement group | Implementation tasks | Test tasks | Evidence/deferred disposition |
| --- | --- | --- | --- |
| BR01/BR03, AC01–02 | T002, T008, T019–T020, T033, T036–T046 | T015, T049, T054–T059, T061 | T062–T067 |
| BR02, AC12 boundary | T004–T006, T011–T014, T024–T025, T035, T039–T041, T047 | T016, T050, T052, T054, T059–T061 | T064–T067 |
| BR04, AC11 | T005, T009, T011, T022, T035, T039 | T016, T051, T054 | Contract field exclusion now; runtime secret resolution/sink scanning deferred in T067. |
| BR05, AC04–09 | T004, T012, T023–T024, T040 | T015, T051–T054 | Cursor/page semantics now; timeout, cancellation cleanup, memory, and real pagination deferred in T067. |
| BR06, AC09–10 | T003, T009, T022, T039 | T051, T054 | Classification now; retry executor, backoff timing, cancellation, and hidden-SDK-retry evidence deferred in T067. |
| BR07–BR12, AC03–08 | T004, T012, T024, T026–T032, T040 | T053–T054, T061 PostgreSQL fake journey | Pure permitted/prohibited policy now; real provider statement/command/request/method audits deferred in T067. |
| BR13, AC09–11 | T003, T005, T009, T011, T022, T039 | T015–T016, T051, T054 | Stable business mapping now; native exception sanitization across runtime sinks deferred in T067. |
| BR14, AC12 | T003–T006, T010, T013, T019, T021, T025, T038, T041 | T015–T016, T050, T052, T059, T061 | T062–T067; future breaking schema-required pin uses a new major/migration plan. |
| L1-NFR-18, L1-NFR-20, and applicable L1-NFR-21 | T001–T017, T047–T048 | T015–T016, T050, T059–T060 | T062, T064–T067 |
| Deferred L1-NFR-01, L1-NFR-02, L1-NFR-03, L1-NFR-05, L1-NFR-07, L1-NFR-08, L1-NFR-09, L1-NFR-14, L1-NFR-15, L1-NFR-16, and operational parts of L1-NFR-19/L1-NFR-21 | No infrastructure task authorized | Policy/contract portions only in T015–T016 and T049–T061 | T067 records them as pending; no PASS claim. |

## Done when

- [x] Every task has an ID, architecture label, actionable description, and exact file path.
- [x] Contract checkpoint is reviewed and machine-verifiable before domain/application work.
- [x] Domain is framework-free and M02 owns no persistence/migration in this slice.
- [x] M01 pre-DRAFT pin selection and exact publish validation preserve module ownership and L1-C02 v1 read compatibility.
- [x] No provider SDK, external network, environment, security-hardening, performance, migration, global bootstrap, or production activation work entered scope.
- [x] No skipped/xfail test or deterministic fake is counted as deferred operational evidence.
- [x] All BR/AC/NFR items map to implementation/tests or an explicit deferred evidence statement.
- [x] DRAFT contracts are not described as published, and L1-CP02 remains DRAFT.

## 2026-10-15 Catalog and capability-policy delta

### Phase C — Contract checkpoint

- [X] T068 [C] Add machine-verifiable connector definition, 15-item catalog and capability-decision v1 schemas/examples in `specs/002-l1-m02-connector-adapters/contracts/connector-definition-v1.schema.json`, `connector-catalog-v1.schema.json`, `connector-capability-decision-v1.schema.json` and `contracts/examples/` (CAT-FR-001–007, CAT-SC-001/004).
- [X] T069 [P] [C] Add strict public catalog models and exports in `src/data_platform/layer1/connector_adapters/contracts/v1/catalog.py` and `contracts/v1/__init__.py` (CAT-FR-001/002/007/010).
- [X] T070 [P] [T] Add schema/model/legacy compatibility tests in `tests/layer1/contract/connector_adapters/test_connector_catalog_contract.py` (CAT-SC-001/004).
- [X] T071 [E] Record catalog contract ownership, v1 compatibility and DRAFT maturity in `integration/layer1/contract-registry.md` and `specs/002-l1-m02-connector-adapters/contracts/README.md`.

**Catalog contract checkpoint**: T068–T071 must be machine-verifiable before catalog/domain consumers are complete.

### Phase D — Domain

- [X] T072 [D] Implement framework-free catalog vocabulary, exact 15/6/9 invariants, legacy mapping and capability policy in `src/data_platform/layer1/connector_adapters/domain/catalog.py` (CAT-FR-001–006/011/012).
- [X] T073 [P] [D] Implement eligibility decisions, conservative file default and audited override invariants in `src/data_platform/layer1/validation_discovery/domain/eligibility.py` (CAT-FR-009).
- [X] T074 [P] [T] Prove catalog/action invariants and all catalog-only negative actions in `tests/layer1/unit/connector_adapters/test_connector_catalog.py` (CAT-SC-001–003).
- [X] T075 [P] [T] Prove NEEDS_REVIEW default, complete HITL evidence and publication blocking in `tests/layer1/unit/validation_discovery/test_asset_eligibility.py` (CAT-FR-009).

### Phase A — Application and ports

- [X] T076 [A] Implement list/detail/evaluate application service in `src/data_platform/layer1/connector_adapters/application/catalog.py` (CAT-FR-001/003/011).
- [X] T077 [A] Extend the M01-owned public consumer port and M02 facade with capability decisions in `src/data_platform/layer1/source_registry/application/ports/facts.py` and `src/data_platform/layer1/connector_adapters/application/descriptor_reader.py` (CAT-FR-008/010).
- [X] T078 [A] Guard M01 register, create-config and publish commands before adapter/provider work in `src/data_platform/layer1/source_registry/application/commands/_connector_policy.py`, `register_source.py`, `create_config_version.py` and `publish_config_version.py` (CAT-FR-003/004/006/008).
- [X] T079 [A] Guard M03 manifest publication against non-eligible assets in `src/data_platform/layer1/validation_discovery/domain/manifests.py` and `application/commands/publish_candidate.py` (CAT-FR-009).

### Phase S/T — Surface and verification

- [X] T080 [S] Keep the catalog module-local and expose no frontend/provider/global-runtime activation; verify composition separation in `src/data_platform/layer1/connector_adapters/composition.py`.
- [X] T081 [P] [T] Add direct M01 command denial test and policy fake in `tests/layer1/unit/source_registry/test_connector_policy_guard.py` and `tests/layer1/unit/source_registry/fakes.py` (CAT-SC-002/003).
- [X] T082 [P] [T] Extend architecture tests in `tests/layer1/architecture/test_connector_adapter_boundaries.py` to enforce framework-free catalog and no duplicated authoritative catalog imports (CAT-FR-011).
- [X] T083 [T] Run contract verifier, focused Layer 1 regression suites, architecture tests, Ruff and mypy; record exact results without provider/CP03 claims.
- [X] T084 [E] Update canonical specs `001`/`003` consumer deltas, contract registry, Layer 1 traceability and catalog evidence in `specs/001-l1-m01-source-registry/spec.md`, `specs/003-l1-m03-validation-discovery/spec.md`, `integration/layer1/traceability.md` and `integration/layer1/evidence/l1-m02-catalog-policy-gates.md`.

## 2026-10-16 Convergence — Wave A executable adapters

- [ ] T085 [C] Extend the canonical M02 spec/contracts for MongoDB, S3-compatible and Google Drive configuration schemas, credential-reference schemas, executable evidence and `AVAILABLE` promotion rules in `specs/002-l1-m02-connector-adapters/spec.md`, `data-model.md` and `contracts/`.
- [ ] T086 [D] Add provider-neutral Wave A validation/discovery values, bounded cursors, normalized errors, timeout/retry/cancellation/resource cleanup and safe operation audit in `src/data_platform/layer1/connector_adapters/domain/` and `application/ports.py`.
- [ ] T087 [I] Implement MongoDB technical validation and metadata-only database/collection/declared-schema discovery in `src/data_platform/layer1/connector_adapters/infrastructure/mongodb/`.
- [ ] T088 [I] Implement S3-compatible technical validation and paged metadata-only bucket/prefix/object discovery in `src/data_platform/layer1/connector_adapters/infrastructure/s3_compatible/`.
- [ ] T089 [I] Implement Google Drive authorization-reference validation and paged file/folder metadata-only discovery in `src/data_platform/layer1/connector_adapters/infrastructure/google_drive/`.
- [ ] T090 [A] Register reviewed Wave A bindings and promote only connectors backed by executable conformance evidence in `src/data_platform/layer1/connector_adapters/composition.py` and `domain/catalog.py`.
- [X] T091 [T] Add conformance, credential failure, timeout, pagination, cleanup, prohibited-payload and optional live-provider tests in `tests/layer1/unit/connector_adapters/` and `tests/layer1/integration/connector_adapters/`.
- [ ] T092 [E] Record exact Wave A status/evidence, optional provider setup and rollback without treating skipped live tests as PASS in `specs/002-l1-m02-connector-adapters/traceability.md` and `integration/layer1/evidence/l1-m02-wave-a-adapters.md`.

**Wave A dependency**: T085 → T086 → T087/T088/T089 → T090 → T091 → T092. No provider receives a separate spec.

### Delta dependencies

T068–T071 → T072/T073 → T076/T077 → T078/T079 → T080–T082 → T083 → T084.
Tasks marked `[P]` touch independent files after their blocking contract/domain input. T083 and T084
remain last. No provider infrastructure, frontend or migration task is authorized.

### Delta requirement coverage

| Requirement | Implementation tasks | Test/evidence tasks |
| --- | --- | --- |
| CAT-FR-001/002/005/011/012 | T068/069/072/076 | T070/074/082/083/084 |
| CAT-FR-003/004/006/008/010 | T072/077/078 | T074/081/083/084 |
| CAT-FR-007 | T068–071 | T070/083/084 |
| CAT-FR-009 | T073/079 | T075/083/084 |
| CAT-SC-001–005 | T068–082 | T083/084 |

## Phase 10: Convergence — Wave B and six-connector conformance

- [X] T093 [C] Extend the M02 contract/spec for DynamoDB, Cassandra and SharePoint descriptors, config/credential references, metadata discovery and pagination per H01/H02.
- [X] T094 [I] Implement DynamoDB, Cassandra and SharePoint provider adapters with bounded validation/discovery, normalized failures, cleanup and observability in `src/data_platform/layer1/connector_adapters/infrastructure/` per H01.
- [ ] T095 [T] Create one parameterized six-core-connector conformance suite for descriptor, config, credential, TLS, pagination, retry/deadline, cancellation, cleanup, eligibility and serialization in `tests/layer1/connector_adapters/` per H02 (validate/discover/cleanup/payload exclusion complete; retry/deadline/cancellation/eligibility/serialization remain).
- [ ] T096 [T] Add opt-in live-provider integration profiles for Wave B without fake availability promotion in `tests/layer1/integration/connector_adapters/` per H01/H09 (missing).
- [X] T097 [E] Publish the 15-connector support matrix and per-core evidence/status in `integration/layer1/evidence/l1-m02-six-connector-conformance.md` per H08.
- [ ] T098 [T] Run dependency, secret-canary, error/log redaction and performance-budget gates for all connector adapters per H03/H05 (partial).
- [X] T099 [E] Record exact Wave B rollback and retain non-passing connectors as locked `BETA`/`NOT_IMPLEMENTED` in M02 traceability per H07/H08.

**Dependency**: T093 → T094 → T095/T096/T098 → T097/T099. No provider receives a separate spec.

## Phase 11: Exact runtime registry and Google Drive metadata contract

- [X] T100 [D] Add an exact-pin `ConnectorRuntimeRegistry` binding connector, adapter version/checksum, config schema/parser, credential resolver, runtime factory, policy and cleanup.
- [X] T101 [I] Move MongoDB construction into `MongoDBRuntimeFactory` and add a dependency-injected, development-gated `GoogleDriveRuntimeFactory` with no Google SDK dependency in common orchestration.
- [X] T102 [C] Lock `google-drive-metadata` 1.0.0 and the Drive/folder/file metadata vocabulary while retaining catalog status `BETA`.
- [X] T103 [T] Prove duplicate rejection, exact resolution, fail-closed `L1-CONNECTOR-NOT-AVAILABLE`, shared-drive metadata requests and architecture boundaries.
- [X] T104 [E] Record runtime support separately from catalog maturity; production Google Drive remains unavailable by default.

**Dependency**: T100 → T101/T102 → T103 → T104. There is no implicit latest-adapter fallback.

## Phase 12: Restricted Google Drive provider runtime

- [X] T105 [C] Define reviewed Google Drive metadata-only client and traversal contracts, including safe normalized provider failures.
- [X] T106 [I] Add pinned Google auth/API dependencies and implement the restricted Drive v3 client with only `files.get` and `files.list`, metadata-readonly scope and bounded transient retry.
- [X] T107 [D] Implement root validation plus BFS discovery for My Drive/Shared Drive, pagination, deduplication, depth and shortcut-cycle protection.
- [X] T108 [T] Prove operation allow-list, field mask, root validation, multi-level traversal, pagination, shared-drive parameters and 401/403/404/429/5xx/timeout normalization.
- [X] T109 [E] Retain Google Drive as development-gated until live evidence is supplied.

**Dependency**: T105 → T106 → T107 → T108 → T109.

## Phase 13: Provider-aware normalized assets and eligibility v1

- [X] T110 [D] Normalize Drive root/folder/file and MongoDB database/collection/index with stable provider identity, UTC timestamps, nullable metadata and deterministic ordering.
- [X] T111 [C] Implement table-driven `asset-eligibility-v1` without filename/extension inference and keep folders non-publishable.
- [X] T112 [I] Exclude trashed Drive items with metrics and enforce metadata-only/no-content provider boundaries.
- [X] T113 [T] Prove MIME decisions, folder/file mapping, stable identity, deterministic output and MongoDB metadata-only regression.
- [X] T114 [E] Record sanitized automated evidence while retaining the production Drive gate.

**Dependency**: T110/T111 → T112 → T113 → T114.

## 2026-10-24 closure reconciliation

The earlier Wave A rows T085–T092 are `SUPERSEDED` by T100–T114 for MongoDB and Google Drive.
S3-compatible execution is `OUT_OF_CURRENT_SCOPE` and remains BETA/view-only. T095/T098 have
deterministic conformance/security/budget coverage but are not six-provider live evidence; T096
remains `PENDING_EXTERNAL`. Production Google Drive activation is not authorized.

## 2026-10-27 local usability delta

- [X] T115 [I] [T] Enable the Google Drive runtime automatically for ordinary `development` and
  `test` launchers, retain explicit-disable support and CI fail-closed behavior, and prove the
  profile matrix in `src/data_platform/foundation/infrastructure/configuration/settings.py`,
  `scripts/dev.py`, and the Foundation settings/process/topology tests.

## Phase 15: MongoDB per-collection identity observation (2026-11-14)

- [X] T116 [C] Amend the MongoDB discovery boundary to permit only a bounded projection of `_id`, never business fields or sampled values in candidate/public responses.
- [X] T117 [I] Infer `objectId|string|int|long|uuid|auto` per collection from at most 32 projected identities and persist only the type plus observation source in `connector_adapters/infrastructure/`.
- [X] T118 [T] Prove Atlas scope bounds, projection-only reads, mixed/empty collection fallback, secret safety and deterministic closure in connector adapter tests.
