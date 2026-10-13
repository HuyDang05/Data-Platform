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

- [ ] Every task has an ID, architecture label, actionable description, and exact file path.
- [ ] Contract checkpoint is reviewed and machine-verifiable before domain/application work.
- [ ] Domain is framework-free and M02 owns no persistence/migration in this slice.
- [ ] M01 pre-DRAFT pin selection and exact publish validation preserve module ownership and L1-C02 v1 read compatibility.
- [ ] No provider SDK, external network, environment, security-hardening, performance, migration, global bootstrap, or production activation work entered scope.
- [ ] No skipped/xfail test or deterministic fake is counted as deferred operational evidence.
- [ ] All BR/AC/NFR items map to implementation/tests or an explicit deferred evidence statement.
- [ ] DRAFT contracts are not described as published, and L1-CP02 remains DRAFT.
