# Layer 1 operational gap report — Phase P0

Status: **BASELINE INVENTORIED / MODULE-LOCAL / INCOMPLETE**  
Assessed: 2026-10-13 (Asia/Saigon)  
Scope: P0 documentation and read-only inspection only. No business code, migration, frontend,
task checkbox, checkpoint status, or activation flag was changed.

P1 scope update (2026-10-13): the operator deferred Docker and real-PostgreSQL execution in favor
of validating the local deterministic baseline first. This does not remove or complete T089-T092;
it postpones their environment-backed proof and keeps dependent T097 open.

## 1. Baseline commit and working tree

| Item | Observed value |
| --- | --- |
| Repository | `https://github.com/HuyDang05/Data-Platform.git` |
| Branch | `main` |
| Baseline commit | `7ce2dd521a99da6a465f62eac13d923ca2a6d4fd` |
| Commit subject | `feat: l1-m03 connection validation & source discovery` |
| Commit time | `2026-10-13T07:43:57+07:00` |
| Initial working tree | clean (`git status --porcelain=v1 --untracked-files=all` returned no entries) |
| Working tree after P0 | one new gap report plus three status README edits; no code/migration/frontend change |
| Governing documents | `.specify/memory/constitution.md`, reviewed public contracts, then module specs/plans/tasks |

The attached recovery workplan uses the same baseline commit. This report records the state at that
commit before the P0 documentation changes listed at the end.

## 2. Current executable architecture

The executable application is still foundation-only:

1. `data_platform.bootstrap.build_runtime` constructs the foundation database, Redis/Celery shell,
   health/migration checks, audit, and smoke workflow.
2. `data_platform.bootstrap.create_api_process` calls only
   `data_platform.foundation.api.app.create_app`; it does not mount the M01 or M03 routers.
3. The worker process registers only `data_platform.foundation.smoke` and consumes only
   `foundation.smoke.v1`.
4. The `migrate` and `migration-status` roles use only the foundation migration runner/head reader.
5. `data_platform.layer1.composition.LAYER1_IMPLEMENTED` remains `False` and has no runtime builder.

Layer 1 code is therefore importable and testable only through module-local factories or direct
application calls. It is not reachable through the main API/worker process. There is no Layer 5
frontend (`package.json` and an application UI tree are absent).

## 3. Module inventory

### L1-M01 — Source Registry & Connection Configuration

Implemented module-locally:

- strict public contracts and management OpenAPI;
- framework-free source/config/lifecycle domain;
- commands, queries, authorization, idempotency, and public ports;
- seven SQLAlchemy tables, repositories, unit of work, outbox dispatcher, and `l1m01_0001`;
- a real module-local FastAPI adapter whose routes call container-provided use cases;
- an M01 outbox Celery registration function.

Operational gaps:

- no global router mount or worker registration;
- module composition requires externally supplied `OwnerDirectory`, `CredentialDirectory`, M02
  descriptor reader, M03 publish-fact reader, publisher, and SQL session factory; the global runtime
  supplies none of them;
- PostgreSQL tests named by T089–T092 are currently metadata/mapping/in-memory/mock checks rather
  than the required database transactions and races;
- no production owner/credential directory is present;
- Layer 1 migration execution is not part of the main `migrate` role.

Classification: **substantial module-local implementation, operational persistence unproven**.

### L1-M02 — Connector & Protocol Adapters

Implemented as pure/business logic:

- descriptor catalog, immutable exact-pin selection, compatibility and normalized error policy;
- provider-neutral contracts, cursor and reader invariants;
- pure allow/prohibit/normalization policies for six source types;
- M01 descriptor-reader facade and deterministic local composition.

Implemented as isolated PostgreSQL I/O:

- `PostgreSQLValidationDiscoveryAdapter` opens a real Psycopg connection, starts a read-only
  transaction, runs a database identity query for validation, and fetches one bounded page from
  `information_schema.columns` for discovery;
- `assert_metadata_only` rejects obvious mutation/business-table statements;
- `build_postgresql_validation_discovery` checks the descriptor key/version before construction.

Still policy/fake or incomplete operationally:

- MongoDB, S3-compatible, Google Drive, REST/OpenAPI, and MCP are pure policies only;
- the CP02 journey uses deterministic fakes and is correctly labelled `BUSINESS_LOGIC_ONLY`;
- no credential resolver/`SecretBundle`, TLS profile resolution, DNS/egress enforcement,
  cancellation, retry executor, telemetry, or runtime factory binding exists;
- the PostgreSQL adapter accepts an untyped `connection_info` dictionary and returns a dictionary or
  tuple rows, not the M03 `ConnectorPort` result contract;
- discovery calls only the columns query: schemas, tables/views, constraints, indexes, comments,
  scope filtering, cursor continuation, stable multi-page traversal, and normalized errors are not
  implemented;
- the concrete adapter is not registered in any global or M03 module-local composition.

Classification: **business-policy baseline plus isolated partial PostgreSQL adapter; not an
operational M02 runtime**.

### L1-M03 — Connection Validation & Source Discovery

Implemented module-locally:

- DRAFT contracts, domain policies/state machines, commands/queries and ports;
- thirteen SQLAlchemy table mappings, repository skeletons, publication coordinator, outbox logic,
  in-memory artefact store, worker registration shells, and `l1m03_0001`;
- a 14-operation FastAPI surface and Celery task factories.

Operational gaps:

- every HTTP handler is currently a contract stub and does not invoke the implemented application
  layer or persistence;
- `build_module_local_composition` only returns the stub FastAPI app and the supplied Celery object;
  it injects no repositories, gateways, security implementation, handlers, or tasks;
- the run repository/mappers persist only `ValidationRunRow`; `DiscoveryRunRow` is not selected or
  mapped by the `RunRepository` path;
- manifest persistence writes placeholder config/content values and candidate persistence discards
  provenance;
- only an in-memory artefact store exists;
- real database, worker, recovery, security, performance, restore, and CP03 journey evidence is
  incomplete.

Classification: **domain/application and persistence skeleton with stub transport/composition;
module-local incomplete**.

## 4. Hard-coded, stub, and no-op inventory

| Owner | File and symbol | Observed behavior | Impact |
| --- | --- | --- | --- |
| M03 | `api/validation_routes.py::request_validation` | discards inputs and returns `UUID(int=1)` | no run is persisted or queued |
| M03 | `api/validation_routes.py::get_validation_run` | fixed `QUEUED` with empty `steps` | reload/query never reflects durable state |
| M03 | `api/validation_routes.py::cancel_validation_run` | fixed `CANCELLED` | first-terminal-wins is not persisted |
| M03 | `api/discovery_routes.py::request_discovery` | discards inputs and returns `UUID(int=2)` | no validation-age/snapshot check or queueing |
| M03 | `api/discovery_routes.py::get_discovery_run` | fixed `QUEUED`, zero coverage | no checkpoint/candidate projection |
| M03 | `api/discovery_routes.py::cancel_discovery_run` | fixed `CANCELLED` | transition is not persisted |
| M03 | `api/discovery_routes.py::resume_discovery_run` | echoes run ID | no exact-snapshot resume or wake-up |
| M03 | `api/manifest_routes.py::publish_manifest_candidate` | discards body/key and returns `NO_CHANGE` | no gates, transaction, manifest, reference, receipt, or outbox |
| M03 | `api/manifest_routes.py::get_current_manifest` | fixed `CURRENT` | no repository read |
| M03 | `api/manifest_routes.py::list_manifest_history` | fixed empty page | no repository read/pagination |
| M03 | `api/manifest_routes.py::get_observed_health` | fixed `UNKNOWN` and empty warnings | no projection read |
| M03 | `api/reference_routes.py::get_read_reference_status` | fixed `ACTIVE` | no lifecycle/expiry lookup |
| M03 | `api/reference_routes.py::resolve_read_reference` | returns `UUID(int=3)` as credential ref | fabricated reference binding; only a literal audience check is real |
| M03 | `api/reference_routes.py::renew_read_reference` | fixed `ACTIVE` | no revoke/replacement transaction |
| M03 | `infrastructure/runtime.py::SystemRuntime.__init__` | default wake and publish callbacks are lambdas returning `None` | requests can appear accepted without work delivery |
| M03 | `infrastructure/runtime.py::SystemRuntime.metric` | deletes all inputs | metrics are a no-op |
| M03 | `composition.py::build_module_local_composition` | returns app/Celery without registering tasks or dependencies | “composition” does not compose executable M03 behavior |
| M03 | `infrastructure/db/artefact_repository.py::save_manifest` | stores `config_version_id=UUID(int=0)` and `content={}` | persisted manifest loses required binding/content |
| M03 | `infrastructure/db/mappers.py::candidate_to_row` | stores `provenance={}` | candidate provenance is discarded |
| M03 | `infrastructure/artefacts/store.py::InMemoryArtefactStore` | process-memory-only storage | externalized manifests are not durable across restart |
| M03 | `infrastructure/gateways.py::PublicFacadeGateway` | generic `getattr` forwarding only | no concrete M01/M02 runtime binding or shape validation |
| M01 | `infrastructure/db/query_repository.py::get_projection` | creates a synthetic context with two zero UUIDs for projection | not a fake API response, but loses authentic request/correlation context in this read path |

No equivalent hard-coded success response was found in M01 routes: those routes call injected
application services. Their problem is absent production composition, not fake handler output.

## 5. Unchecked task inventory

Task checkboxes were not changed. “Technical/evidence task” below means an ID-backed task;
“completion checklist” means an unnumbered Done-when assertion.

### M01

Technical/evidence tasks (5):

- T089 — real PostgreSQL mappings/constraints/queries/leases/projections.
- T090 — empty/foundation-baseline migration, heads, ownership, and downgrade isolation.
- T091 — transaction failure and lost-response replay proof.
- T092 — concurrent update/version/publish/receipt/outbox proof.
- T097 — full quality/evidence run and exact result recording.

Completion checklist (6):

- T001–T101 complete in dependency order with valid task metadata.
- contract ownership/compatibility reviewed; no unapproved DRAFT promotion.
- framework-free domain and public-port-only cross-module access.
- all BR01–BR12 and AC01–AC12 mapped to non-skipped tests/evidence.
- empty migration, atomicity, concurrency, authorization, sanitization, CP00 and CP01 pass.
- no provider I/O/secret resolution/internal cross-module access/premature activation.

### M02

Technical/evidence tasks: **none unchecked in the deliberately business-logic-only task scope**.
This does not mean operational M02 is complete; provider/runtime work was explicitly excluded from
that task set.

Completion checklist (8):

- every task has ID, label, action and exact path;
- contract checkpoint reviewed/machine-verifiable before domain/application;
- framework-free domain and no M02 persistence/migration in that slice;
- M01 pin selection/exact publish preserves ownership and L1-C02 v1 compatibility;
- no provider/network/environment/security/performance/migration/bootstrap/activation entered scope;
- no skip/xfail/fake counted as deferred operational evidence;
- all BR/AC/NFR items map to implementation/tests or explicit deferral;
- DRAFT contracts remain unpublished and CP02 remains DRAFT.

### M03

Technical/evidence tasks (16):

- T123 — real PostgreSQL coverage of thirteen mappings and persistence behavior.
- T124 — empty/M01-head migration, repeatability, head/version table and downgrade proof.
- T125 — database concurrency races.
- T126 — worker death/cursor/page/resume recovery faults.
- T127 — publication and dispatcher atomicity/failure injection.
- T128 — behavioral coverage of all 14 module-local routes.
- T129 — real PostgreSQL metadata-only/TLS/error/cleanup conformance.
- T130 — Celery redelivery, durable leases, wake-up, maintenance and outbox behavior.
- T131 — tenant/audience/TLS/egress/canary/prohibited-operation security proof.
- T132 — latency/resource/payload/cardinality performance proof.
- T133 — retention, immutable artefact, recomputation and backup/restore proof.
- T134 — complete PostgreSQL CP03 journey.
- T135 — static, test and coverage gates with immutable evidence.
- T137 — PostgreSQL integration evidence with database identity and effect counts.
- T138 — reference-environment security/performance evidence.
- T139 — final CP03 evidence and stop/go result after prerequisites are green.

Completion checklist (8):

- unique/actionable tasks with exact paths;
- reviewed contract checkpoint before implementation;
- framework-free domain, ports before adapters, migrations before dependent tests;
- M03-only writes to `m03_*` and reviewed coordinated ownership;
- real PostgreSQL proof for publication/page/reference/retention/delivery semantics;
- full BR01–BR14, AC01–AC14, NFR and CP03 traceability;
- no skip/xfail/fake/schema-only/manual-demo completion evidence;
- DRAFT contracts remain unpublished and CP03/global activation require approval.

## 6. Runtime/composition wiring matrix

| Required edge | Available pieces | Runtime state | Owner |
| --- | --- | --- | --- |
| Main API → M01 router | M01 router and real use-case container factory | not mounted | assembly/bootstrap |
| Main API → M03 router | 14-operation router | not mounted; handlers are stubs | M03, then assembly/bootstrap |
| Main worker → M01 outbox | `register_outbox_task` | not registered/routed | assembly/bootstrap |
| Main worker → M03 run tasks | `register_run_tasks` shell | not registered; no durable handlers supplied | M03, then assembly/bootstrap |
| Main worker → M03 maintenance | `register_maintenance_tasks` shell | not registered; no handlers supplied | M03, then assembly/bootstrap |
| M01 → M02 descriptors | M01 `AdapterDescriptorReader`; M02 `CatalogDescriptorReader` | module-local only; no production catalog/bindings | M02 + assembly |
| M01 → credential metadata | M01 `CredentialDirectory` | no production implementation | secret-provider support |
| M01 → owner directory | M01 `OwnerDirectory` | no production implementation | assembly/foundation support |
| M01 → M03 publish facts | M01 `PublishFactReader` and M03 contracts | no concrete facade/binding | M03 + assembly |
| M03 → M01 snapshot/health | `SourceRegistryPort`; generic facade gateway | no concrete facade/binding | M01/M03 + assembly |
| M03 → M02 validate/discover | M03 `ConnectorPort`; partial Psycopg adapter | signatures/DTOs differ; not bound | M02/M03 compatibility + assembly |
| M03 → secret/TLS/egress | `SecurityPort` protocol | no implementation | secret-provider support |
| M03 → durable artefact store | `ArtefactPort`; in-memory store | no durable implementation | M03/assembly |
| M03 → atomic M01/M03 publish | SQL coordinator + M01 participant | pieces exist, no runtime participant composition/evidence | M01/M03 + assembly |
| M01 revoke intent → M03 consumer | contracts/application logic exist | no broker route/consumer binding | M03 + assembly |
| Layer 1 migrations → process role/readiness | migration files and dormant runner classes exist | bootstrap runs/checks foundation only | assembly/bootstrap |
| L5 → public management API | M01/M03 OpenAPI candidates | no L5 app; main API exposes neither module | L5 after backend activation |

Exact unmounted routers:

- `data_platform.layer1.source_registry.api.router.router`
- `data_platform.layer1.validation_discovery.api.router.router`

Exact unregistered worker task names:

- `layer1.m01.dispatch_outbox`
- `layer1.m03.execute_validation`
- `layer1.m03.execute_discovery`
- `layer1.m03.consume_revoke`
- `layer1.m03.expire_references`
- `layer1.m03.cleanup_retention`
- `layer1.m03.dispatch_outbox`

Principal unwired ports are M01 `OwnerDirectory`, `CredentialDirectory`,
`AdapterDescriptorReader`, `PublishFactReader`, and `EventPublisher`; and M03
`SourceRegistryPort`, `SourcePublicationParticipant`, `ConnectorPort`, `SecurityPort`,
`ArtefactPort`, `RuntimePort`, `AtomicPublicationCoordinator`, and production
`UnitOfWorkFactory` construction.

## 7. Contract maturity and compatibility gaps

Registry maturity observed:

- `IMPLEMENTATION_BASELINE`: L1-C01, L1-C02, M01 management API v1, M01 lifecycle/revoke-intent
  events, ProblemDetailsV1; L1-C03/L1-C04/cursor/compatibility/C10 only with
  `BUSINESS_LOGIC_ONLY` qualification.
- `REVIEWED_DEPENDENCY`: ConnectorReadReferenceV1, ReferenceRevokeOutcomeV1, validation/discovery
  publish-fact dependency.
- `DRAFT`: SourceManifestV1, ValidationResultV1, DiscoveryResultV1, ObservedHealthV1,
  M03PublicationFactV1, ReferenceRevokeOutcomeV2, M03 events, ProblemDetailsV2, M03 management and
  Layer 2 control API.
- L1-C05 remains a **DRAFT consumer candidate**.

Concrete compatibility gaps:

1. M02 still defines/normalizes the older `TechnicalDiscoveryV1`, while M03's connector port
   consumes `TechnicalDiscoveryPageV1`. M02 re-exports the M03 page type but its operational
   normalization path does not produce it.
2. M02 concrete PostgreSQL method inputs/outputs do not implement either its own declared
   `TechnicalValidator`/`TechnicalDiscoverer` protocols or M03's `ConnectorPort` as written.
3. ProblemDetailsV2 and ReferenceRevokeOutcomeV2 have implementations/contracts but remain DRAFT;
   v1 readability and explicit consumer migration must be preserved.
4. Checked M03 tasks T100–T108 describe implemented route/worker/composition behavior more strongly
   than the source demonstrates. Contract shape exists, but runtime delegation/persistence does not.
5. README/reset documents still described Layer 1 as empty; the status READMEs are corrected in this
   P0 without changing the historical reset report or checkpoint claims.

## 8. Database and migration status

- Foundation head: `f000_0001` in the foundation namespace.
- Layer 1 chain: `l1m01_0001 -> l1m03_0001` in `migrations/layer1`.
- M01 declares seven `m01_*` tables; M03 declares thirteen `m03_*` tables in
  `layer1_integration`.
- Recorded evidence shows a real isolated upgrade to `l1m03_0001`, M03-only downgrade preserving
  M01 tables, and re-upgrade. It does not prove the full persistence/concurrency/recovery matrix.
- `bootstrap.main(["migrate"])` invokes only `MigrationRunner` for `alembic.ini`; it never invokes
  `Layer1MigrationRunner`.
- `alembic-layer1.ini` and `migrations/layer1/env.py` place `alembic_version_layer1` in
  `layer1_integration`, but `SqlLayer1MigrationHeadReader` and `Layer1MigrationRunner` are configured
  to read `public.alembic_version_layer1`. These dormant support classes are inconsistent with the
  actual migration environment and would misread post-migration state if wired unchanged.
- The M01 and M03 integration test filenames exist, but several assert metadata/source text or use
  mocks rather than executing the required PostgreSQL behavior. File existence is not completion.

## 9. Test and evidence status

| Area | Recorded evidence | Honest status |
| --- | --- | --- |
| CP00/M01 contracts | contract verification and focused tests passed | PASS for implementation baseline |
| CP01/M01 lifecycle | deterministic public-port fake journey passed | module-local business logic only; environment proof pending |
| M01 repository quality | 186-test historical suite, 85.34% coverage | T089–T092/T097 still unchecked; no real PostgreSQL races |
| M02 | 217-test historical suite, 86.09%; fake CP02 journey | `BUSINESS_LOGIC_ONLY`; CP02 DRAFT |
| M03 contracts | schema/OpenAPI/model verification passed | DRAFT verification only; not published |
| M03 targeted tests | 45 passed | module-local; several tests only assert surface shape |
| M03 coverage | 74.17% module; 81.23% repository | below 90%/85% gates |
| M03 migration | real isolated upgrade/downgrade/re-upgrade passed | partial integration evidence |
| Security/performance | deterministic local tests only | reference-environment proof missing |
| CP03 | no complete PostgreSQL journey or approval | **DRAFT / NOT PASS** |

No skip/xfail decorators were found under `tests/layer1`. However, deterministic fakes, `MagicMock`,
metadata compilation, and route-shape tests are present and cannot substitute for the unchecked
environment-backed tasks.

## 10. Risks and dependency order

Highest risks:

1. **False operability:** OpenAPI routes and checked surface tasks can be mistaken for working
   behavior although M03 returns fabricated values and global runtime exposes none of them.
2. **Migration readiness split:** Layer 1 migrations can be run manually, but bootstrap migration
   and head-reading paths are absent/inconsistent.
3. **Secret boundary absent:** no credential resolver/TLS/egress implementation exists, so a real
   PostgreSQL connection cannot be assembled safely from an M01 config.
4. **Contract drift:** two discovery DTO generations and mismatched adapter ports prevent safe
   M02↔M03 wiring.
5. **Persistence correctness:** M03 discovery-run mapping and manifest/provenance placeholders can
   silently lose required state.
6. **Evidence inflation:** many integration-named tests are deterministic structure checks.

Required dependency order after P0:

1. **P1a / M01 local-first:** run deterministic M01 and repository gates, fix production code only
   if a failing test demonstrates a defect, and record honest local evidence. Completed on
   2026-10-13 with all 262 collected local tests passing by marker groups; coverage remains below
   the repository threshold.
2. **P1b / M01 PostgreSQL (deferred):** make migration/persistence/atomicity/concurrency evidence
   real and close T089-T092/T097 without global activation. PostgreSQL may be supplied locally or
   by Docker; Docker itself is not an acceptance criterion.
3. **P2 / M02 + secret-provider support:** converge the discovery port, implement safe connection
   resolution and complete the PostgreSQL metadata adapter.
4. **P3 / M03:** replace every stub route, repair persistence mappings/placeholders, compose use
   cases, and register real worker handlers in module-local tests.
5. **P4 / assembly:** mount routers, register queues/tasks/outbox roles, wire public ports, and make
   Layer 1 migration/readiness behavior coherent.
6. **P5 / checkpoint/evidence:** run the real PostgreSQL journey, races, recovery, restore,
   security, performance and explicit CP03 review.
7. **P6 / L5:** build UI only against the stabilized public API.

Gap ownership summary:

| Owner | Assigned gaps |
| --- | --- |
| M01 | real persistence/atomicity/concurrency proof; operational external-fact boundary behavior |
| M02 | canonical discovery DTO production; complete PostgreSQL metadata/validation adapter and normalized failure behavior |
| M03 | replace route stubs; repair discovery-run/manifest/provenance persistence; build durable handlers and artefact behavior |
| assembly/bootstrap | router mounts, task/queue registration, outbox roles, public-port composition, Layer 1 migration/readiness integration |
| secret-provider support | credential metadata/material resolution, TLS profile, pre/post-DNS egress checks, cleanup trust boundary |
| L5 | management console, browser-safe identity model, polling/reload/error/action UX after backend API stabilizes |
| checkpoint/evidence | real PostgreSQL tests, races/faults/restore, canary/security/performance, coverage, CP03 journey and explicit approval |

## 11. Planned P1 file set — not modified in P0

The initial P1 change set should be limited to M01 operational proof and the minimum migration
support needed to execute it. Exact production edits remain test-driven.

Primary test/evidence files:

- `tests/layer1/integration/source_registry/conftest.py`
- `tests/layer1/integration/source_registry/test_persistence.py`
- `tests/layer1/integration/source_registry/test_migrations.py`
- `tests/layer1/integration/source_registry/test_atomicity_and_recovery.py`
- `tests/layer1/integration/source_registry/test_concurrency.py`
- `integration/layer1/evidence/l1-m01-quality-gates.md`
- `specs/001-l1-m01-source-registry/tasks.md` only after corresponding evidence passes

Production files that may require narrow fixes only when a failing P1 test proves them:

- `src/data_platform/layer1/source_registry/infrastructure/db/models.py`
- `src/data_platform/layer1/source_registry/infrastructure/db/mappers.py`
- `src/data_platform/layer1/source_registry/infrastructure/db/source_repository.py`
- `src/data_platform/layer1/source_registry/infrastructure/db/query_repository.py`
- `src/data_platform/layer1/source_registry/infrastructure/db/command_receipts.py`
- `src/data_platform/layer1/source_registry/infrastructure/db/audit_repository.py`
- `src/data_platform/layer1/source_registry/infrastructure/db/outbox_repository.py`
- `src/data_platform/layer1/source_registry/infrastructure/db/archive_confirmations.py`
- `src/data_platform/layer1/source_registry/infrastructure/db/external_projections.py`
- `src/data_platform/layer1/source_registry/infrastructure/db/unit_of_work.py`
- `src/data_platform/foundation/infrastructure/db/migrations.py`
- `migrations/layer1/env.py`
- `migrations/layer1/versions/l1m01_0001_source_registry.py`
- `alembic-layer1.ini`

P1 must not mount global routes, activate M03, implement L5, or mark CP03 PASS.

## 12. Blocking decisions

There is **no blocking decision for starting P1**: constitution/spec/code already define M01
ownership and the required PostgreSQL evidence.

Two decisions must be reviewed before their later phases:

1. **Before P2:** approve one canonical L1-C05 runtime shape—prefer the M03-owned
   `TechnicalDiscoveryPageV1` already named by the current M03 port—and define compatibility/removal
   treatment for M02's older `TechnicalDiscoveryV1`.
2. **Before P2/P4 local runtime:** select the concrete credential/secret-provider support profile
   and trust boundary. The recovery plan proposes a git-ignored file-backed `.secrets/` option for
   local demo, but the repository contains only the abstract `SecurityPort`/`CredentialDirectory`.

## P0 conclusion

Layer 1 is not empty, but it is not operational. M01 is the strongest module-local slice; M02 is a
business-policy baseline with a partial isolated PostgreSQL adapter; M03 has extensive domain and
persistence scaffolding behind stub HTTP/runtime surfaces. Global API, worker, migration, secret,
and inter-module wiring remain absent. L1-CP03 remains **DRAFT / NOT PASS**, and
`LAYER1_IMPLEMENTED` correctly remains `False`.

P0 validation executed after the documentation changes:

- `git diff --check` — PASS; only line-ending notices were emitted by Git on Windows.
- `.venv\Scripts\python.exe scripts/check_architecture.py --json` — PASS, zero violations.
- `.venv\Scripts\python.exe scripts/verify_contracts.py --json` — PASS, 31 schemas and 11
  executable registry entries; executable HTTP paths remain the three foundation paths.
- structural report check — all twelve required report topics are present; no task checkbox was
  edited.

## P1 local-first outcome

No production code, migration, bootstrap, M02, M03, or L5 file was changed. The local run produced
the following evidence:

- M01 focused behavior: 68 tests passed across contract, unit, architecture, integration, security,
  and CP01 paths.
- Repository behavior: 233 non-integration/e2e tests passed and 29 integration/e2e tests passed.
- Dependency lock, M01-scoped formatting, lint, strict typing, architecture, contract verification,
  and static migration topology passed.
- M01-focused coverage was 81.87% and repository non-integration/e2e coverage was 81.23%, both below
  the configured 85% gate.
- Repository-wide formatting remains red because one M03 route file would be reformatted; it was
  left untouched because M03 is outside this phase.

Therefore the local deterministic baseline is healthy, but P1 is **not complete**. T089-T092 and
T097 remain unchecked until a real PostgreSQL environment is provided and the full quality gate is
green. No global route/task wiring was added, CP03 was not changed, and `LAYER1_IMPLEMENTED` remains
`False`.

## Targeted P2 PostgreSQL adapter outcome — 2026-10-14

The PostgreSQL-only operational slice requested after Demo-5 is now available module-locally:

- M02 and M03 share typed `ConnectorOperationV1`, `TechnicalValidationV1`, descriptor and
  `TechnicalDiscoveryPageV1` boundaries; the older demo adapter remains compatible but is not the
  operational M03 port.
- Credential material is resolved in memory from the configured `credential_ref_id`, username and
  file-backed password; the operation contract, result DTOs and credential `repr` contain no secret.
- Validation maps success plus authentication, network/DNS/timeout, metadata-authorization and TLS
  failures to normalized adapter results.
- Discovery reads only PostgreSQL system metadata and emits relations/views,
  columns/types/nullability/defaults, primary/foreign/unique constraints and indexes, with bounded
  pages and bound cursors.
- Live Supabase evidence returned validation `SUCCEEDED` and one terminal page containing one
  relation, one column, one constraint and one index from the configured `public` scope.

This outcome does not wire M03 routes/workers, persist M03 runs/manifests/references, mount global
Layer 1, promote CP02/CP03, or change `LAYER1_IMPLEMENTED`.

## 2026-10-15 L5-M01 / operational composition refresh

The obsolete boolean skeleton is replaced by capability-gated composition. Main bootstrap mounts
L5-M01, registers durable M03 run tasks, consumes the Layer 1 queue and runs Foundation then Layer 1
migrations. The Layer 1 head reader now uses the actual `layer1_integration` schema. Catalog and
dashboard reads are real; uncomposed operations fail explicitly with 503.

This closes global absence but not full operability: M01/M03 aggregation, maintenance/outbox,
provider-success handlers and real database restart/migration rehearsal remain pending. All
connectors remain NOT_IMPLEMENTED. CP03-v2 remains NOT PASS; see
`evidence/l5-m01-operational-composition.md`.

## 2026-10-15 L5-M01 / operational composition refresh

The obsolete boolean skeleton is replaced by capability-gated composition. Main bootstrap mounts
L5-M01, registers durable M03 run tasks, consumes the Layer 1 queue and runs Foundation then Layer 1
migrations. The Layer 1 head reader now uses the actual `layer1_integration` schema. Catalog and
dashboard reads are real; uncomposed operations fail explicitly with 503.

This closes global absence but not full operability: M01/M03 aggregation, maintenance/outbox,
provider-success handlers and real database restart/migration rehearsal remain pending. All
connectors remain NOT_IMPLEMENTED. CP03-v2 remains NOT PASS; see
`evidence/l5-m01-operational-composition.md`.
