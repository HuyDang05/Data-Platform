# Layer 1 and Management UI — Master Transition Plan

## 1. Document metadata

| Field | Value |
| --- | --- |
| Status | PLANNING BASELINE — implementation not authorized by this document |
| Prepared | 2026-10-15, Asia/Saigon |
| Repository | https://github.com/HuyDang05/Data-Platform |
| Branch / HEAD | main / 160b189cc01f64df4634dbcd966bdd316eb1910a |
| Governing change document | KLTN_Data platform, tab Bổ sung các thay đổi cho hệ thống và layer 1, revision AHj4eMSNA2E5UARX28HWZTVIo3kCpsU1-gk3ktZCN02vsxrC-rr1c2pmKOgoZ7eipK0JDvT5w8wLWOq0jmYaPRBMK0H-wmYzOFGDK5bCyQ |
| Governing constitution | .specify/memory/constitution.md, version 2.0.0 |
| Scope | Repository assessment, contract/domain convergence, dependency plan, migration/cutover plan, tests and evidence |
| Out of scope now | Business-code changes, contract edits, migrations, frontend rewrite, global Layer 1 activation, legacy deletion, production configuration changes |
| Priority | Business terminology, invariants, workflows, ownership and contracts first. Security, performance and environment hardening remain release gates but follow the business checkpoints. |
| Transition decisions | DEC-02, DEC-03, DEC-05, DEC-06 and DEC-09 confirmed by the project owner on 2026-10-15 |

### 1.1 Authority and conflict order

This plan uses the following precedence:

1. The tab Bổ sung các thay đổi cho hệ thống và layer 1.
2. The project constitution.
3. Reviewed contracts and still-effective architecture decisions.
4. Detailed Layer 1 design and Layer 1 development process.
5. Current source and tests.
6. Demo code and legacy documentation.

No observed conflict is silently resolved. Section 13 records each material conflict, the proposed
decision, compatibility impact, migration work and whether project-owner confirmation is required.

### 1.2 Locked transition outcome

- Layer 1 continues to contain exactly L1-M01, L1-M02 and L1-M03.
- The browser-facing slice belongs to L5-M01 and L5-M02.
- The official catalog contains exactly 15 connector definitions.
- Six connectors are THESIS_CORE: MongoDB, DynamoDB, Cassandra, S3/S3-compatible, Google Drive and SharePoint.
- Nine connectors are CATALOG_ONLY: PostgreSQL, MySQL, Snowflake, BigQuery, Kafka, Salesforce, REST API, Tableau and Power BI.
- Only NOSQL and UNSTRUCTURED_FILE are accepted by the thesis processing path.
- Catalog presence, thesis scope, runtime readiness and adapter existence are separate facts.
- Only THESIS_CORE + AVAILABLE + executable adapter + non-empty accepted data kind permits source creation, validation, discovery or publication.
- Asset eligibility is ELIGIBLE, NEEDS_REVIEW or OUT_OF_SCOPE.
- Operational PostgreSQL remains platform infrastructure. External PostgreSQL is catalog-only.
- Refresh, page mount and read requests never start validation or discovery.
- Legacy remains recoverable until target parity and explicit cutover approval.
- `L1-CP03-v1 — Legacy PostgreSQL` is `SUPERSEDED / HISTORICAL / NOT PASS FOR CURRENT SCOPE`.
- `L1-CP03-v2 — Thesis-Core Operational E2E` is the current Layer 1 completion checkpoint and
  requires two independent golden paths: one NoSQL source and one unstructured-file source.
- The synchronous M03 transition path is `TRANSITION_REFERENCE / DO_NOT_ACTIVATE`; it must be
  preserved for review without being wired into production composition or called by the browser.
- File assets whose structure cannot be established safely from metadata default to NEEDS_REVIEW;
  only evidence-backed or authorized human decisions can make them ELIGIBLE.
- L5-M02 uses React + TypeScript + Vite, React Router, TanStack Query, React Hook Form, Zod, Ant
  Design custom tokens and an OpenAPI-generated client. Next.js is outside the thesis scope.
- Exactly two Layer 5 canonical module specs are permitted: `004-l5-m01-management-gateway` and
  `005-l5-m02-management-web-app`. Layer 1 continues to update canonical specs `001`, `002`, `003`.

## 2. Verified repository baseline

### 2.1 Git state

| Item | Verified value |
| --- | --- |
| Branch | main, tracking origin/main; both currently point to 160b189 |
| HEAD | 160b189cc01f64df4634dbcd966bdd316eb1910a |
| Commit | fix: wire demo through synchronous M03 workflow |
| Commit time | 2026-10-15T12:02:33+07:00 |
| Working tree during this decision update | One modified tracked file: this master plan; no feature-code changes |
| Baseline interpretation | The synchronous workflow and previously dirty files are now in a 30-file commit on main/origin/main; no `review/m03-sync-transition` branch exists locally or remotely |

This documentation update did not reset, stage, reformat or modify the committed feature files. The
new HEAD materially advances the demo path: M03 routes delegate to an injected synchronous
PostgreSQL workflow that persists validation/discovery/manifest state, and demo publication uses the
M03 path. However, the commit also changes the browser demo, contracts, schema, runtime, scripts and
tests. It is therefore not yet proven to be the exact-file transition-only commit required by DEC-03,
and its presence on main/origin/main conflicts with the requested review-branch isolation.

### 2.2 Files contained in transition commit 160b189

The commit contains the following formerly modified tracked files, plus this master plan:

- frontend/management-console/app.js
- integration/layer1/contract-registry.md
- scripts/dev_local.py
- specs/001-l1-m01-source-registry/contracts/source-config-version-v1.schema.json
- src/data_platform/demo/management_console.py
- src/data_platform/demo/runtime.py
- src/data_platform/layer1/contracts/v1/source_registry.py
- src/data_platform/layer1/source_registry/domain/enums.py
- src/data_platform/layer1/source_registry/infrastructure/db/publication_participant.py
- src/data_platform/layer1/validation_discovery/api/dependencies.py
- src/data_platform/layer1/validation_discovery/api/discovery_routes.py
- src/data_platform/layer1/validation_discovery/api/manifest_routes.py
- src/data_platform/layer1/validation_discovery/api/reference_routes.py
- src/data_platform/layer1/validation_discovery/api/validation_routes.py
- src/data_platform/layer1/validation_discovery/application/ports/source_registry.py
- src/data_platform/layer1/validation_discovery/composition.py
- src/data_platform/layer1/validation_discovery/contracts/v1/__init__.py
- src/data_platform/layer1/validation_discovery/infrastructure/db/artefact_repository.py
- tests/demo/test_demo_runtime.py
- tests/demo/test_dev_local.py
- tests/demo/test_management_console_api.py
- tests/demo/test_management_console_service.py
- tests/layer1/integration/validation_discovery/test_management_api.py
- docs/change-plans/layer1-management-ui-transition-master-plan.md

The commit also added these formerly untracked files:

- scripts/verify_m03_workflow.py
- src/data_platform/demo/seed_data.py
- src/data_platform/layer1/source_registry/infrastructure/db/m03_gateway.py
- src/data_platform/layer1/validation_discovery/contracts/v1/source_config.py
- src/data_platform/layer1/validation_discovery/infrastructure/synchronous_workflow.py
- tests/demo/test_seed_data.py

### 2.3 Baseline findings

1. data_platform.bootstrap is foundation-only. Its API mounts health and smoke routes; its worker
   registers data_platform.foundation.smoke on foundation.smoke.v1; its migrate role runs only the
   foundation Alembic chain.
2. data_platform.layer1.composition.LAYER1_IMPLEMENTED is False and has no builder.
3. M01 is a substantial module-local implementation with a real FastAPI adapter, application
   commands, seven owned tables, an isolated migration and an outbox task factory. It is not mounted
   or registered by the main runtime.
4. M02 provides immutable descriptor selection and policy logic for six legacy source types. Only
   PostgreSQL has executable provider I/O. MongoDB, S3, Google Drive, REST/OpenAPI and MCP are policy
   code, not operational adapters. DynamoDB, Cassandra and SharePoint are absent.
5. M03 has extensive contracts/domain/application/persistence code, thirteen owned tables, task
   factories and a module-local API. In commit 160b189, its routes delegate to a synchronous
   PostgreSQL workflow when composed by the demo. Global worker wiring, durable asynchronous
   execution, full cancellation/retry and target eligibility semantics remain absent.
6. The static frontend is one HTML/CSS/JavaScript page. It has no package.json, React, TypeScript,
   Vite, router, generated client or frontend test stack.
7. app.js line 197 refreshes sources with autoDiscover=true and line 202 does the same after page
   initialization. This violates the locked command/read separation.
8. DemoManagementService is PostgreSQL-specific. Its discovery path can implicitly validate first,
   and the demo mounts both /demo/api routes and the M03 /api/v1 router.
9. The current demo publication is materially closer to M03 publication than older documentation
   states, but commit 160b189 is synchronous, PostgreSQL-only, demo-composed and not isolated on the
   required review branch. It is not evidence that production M03 or either current-scope CP03 path
   is complete.
10. M01 and public v1 contracts encode provider identity as SourceType. They do not separate
    connector_key, native category, accepted data kind, project scope and runtime status.
11. M03 classifies manifest structural change (INITIAL, NO_CHANGE, NON_BREAKING, BREAKING,
    CONFIG_ONLY). It does not model per-asset eligibility ELIGIBLE, NEEDS_REVIEW or OUT_OF_SCOPE.
12. Operational PostgreSQL tables and migrations must remain. The external PostgreSQL adapter and
    catalog card must not be joined in the target path.

### 2.4 Synchronous M03 transition-reference preservation

The intended review branch is `review/m03-sync-transition`. The branch is a preservation and review
vehicle only; its contents are classified `TRANSITION_REFERENCE / DO_NOT_ACTIVATE`. Creating the
branch or another commit is not authorized by this documentation update. At the time of this update,
the branch does not exist and commit 160b189 has already put the workflow on main/origin/main together
with a 30-file change set. Because that commit crosses workflow, browser, contract, schema, demo,
test and documentation concerns, provenance must be established before it can be accepted or cleanly
extracted. This is a stop condition, not permission to rewrite, revert, delete or recommit the work.

| File group | Classification | Preservation rule |
| --- | --- | --- |
| `validation_discovery/infrastructure/synchronous_workflow.py` | DEPRECATE | Preserve as the central transition reference; never mount in production; remove only after durable provider-neutral parity |
| `validation_discovery/contracts/v1/source_config.py` | ADAPT | Preserve contract ideas, then reconcile/version through canonical spec `003`; DRAFT status does not authorize activation |
| `source_registry/infrastructure/db/m03_gateway.py` and `publication_participant.py` | ADAPT | Preserve M01/M03 integration evidence; review ownership and transaction boundaries before reuse |
| M03 route/dependency/composition changes and `artefact_repository.py` | ADAPT | Retain reusable delegation/persistence behavior, but replace synchronous request execution with durable commands before activation |
| `demo/runtime.py`, `demo/management_console.py`, `demo/seed_data.py`, `scripts/dev_local.py`, `scripts/verify_m03_workflow.py` and their focused tests | KEEP | Preserve as labeled regression/evidence fixtures; `REMOVE_AFTER_PARITY` after CP03-v2 and rollback sign-off |
| `contracts/v1/__init__.py`, `application/ports/source_registry.py` and contract-registry edits | ADAPT | Include only after diff review proves they belong to this workflow and do not silently baseline a DRAFT contract |
| `frontend/management-console/app.js` | DEPRECATE | Exclude from the preservation commit unless hunk-level provenance proves a required workflow fixture; auto-discovery must not survive |
| Source enum/schema changes and any file with unrelated or inseparable hunks | REVIEW_REQUIRED | Do not stage, commit, delete or split automatically; stop and report mixed/unclear provenance |

Preservation procedure:

1. Treat a677245 as the pre-transition base and 160b189 as the unreviewed mixed transition commit;
   record `git status`, name-status and every per-file/hunk diff before any branch/staging operation.
2. Establish an explicit allowlist from the table above and owner-reviewed provenance. Never use
   `git add -A`, `git add .` or an equivalent broad stage.
3. If one file contains both synchronous-workflow work and unrelated changes, stop and ask the owner
   to approve a hunk split or provide a clean source commit. Do not guess authorship.
4. After owner direction, either extract a clean allowlisted commit from base a677245 onto
   `review/m03-sync-transition`, or explicitly accept a reviewed subset by another non-destructive
   method. Do not merely point the review branch at the mixed commit and claim exact-file compliance.
   Label the preserved result `TRANSITION_REFERENCE / DO_NOT_ACTIVATE` and record both SHAs and tests.
5. Keep production composition, L5-M01 and L5-M02 free of the synchronous workflow. Browser requests
   may submit durable commands through L5-M01, but may never invoke a provider synchronously.
6. Later target work may adapt provider-neutral rules. Delete the reference only through a separate
   `REMOVE_AFTER_PARITY` change after CP03-v2, recovery and rollback evidence are approved.

## 3. Source inventory

| Group | Files / main symbols | Executable state | Current tests/evidence | Limitation | Correct owner | Disposition |
| --- | --- | --- | --- | --- | --- | --- |
| Foundation/bootstrap | src/data_platform/bootstrap.py: build_runtime, create_api_process, main; foundation/api/app.py: create_app | Active production baseline | foundation unit/contract/integration tests; architecture and contract gates | Foundation only; no Layer 1 route/task/migration activation | Foundation / assembly root | KEEP, then ADAPT composition only after gates |
| Foundation queue | foundation/infrastructure/queue/celery_app.py: FOUNDATION_QUEUE; foundation/workers/smoke_task.py | Active; only smoke task routed | process-shell and smoke tests | No Layer 1 queues or task routes | Foundation | KEEP |
| L1-M01 | layer1/source_registry domain, application, infrastructure, api; build_source_registry_container | Module-local executable | contract/unit/API tests; deterministic CP01; partial persistence tests | Provider-based SourceType; missing target connector/action contract; no global composition | L1-M01 | ADAPT |
| L1-M01 persistence | models.py; l1m01_0001_source_registry.py; SqlUnitOfWork | Seven m01_* tables and migration | mapping/migration-shape tests; limited real DB evidence | v1 shape lacks connector_key/data-kind separation; several integration tests use mocks | L1-M01 | KEEP tables/history, ADDITIVE migration later |
| L1-M02 core | connector_adapters/domain/registry.py: AdapterCatalog; descriptor/application services | Deterministic business logic | contract/unit and fake CP02 journey | Catalog is runtime binding catalog for six legacy SourceType values, not the required 15-card product catalog | L1-M02 | ADAPT into ConnectorDefinition catalog plus executable registry |
| L1-M02 policies | provider_policies/*.py | Pure policy only for PostgreSQL, MongoDB, S3, Drive, REST and MCP | provider policy tests | Not executable adapters; target removes REST/MCP/PostgreSQL from core and adds DynamoDB/Cassandra/SharePoint | L1-M02 | SALVAGE selectively; DO_NOT_USE as readiness evidence |
| PostgreSQL provider adapter | connector_adapters/infrastructure/postgresql/* | Real metadata-only adapter, module-local/demo | mock-based adapter integration tests; prior live Supabase evidence documented | External PostgreSQL is now CATALOG_ONLY; cannot back official catalog action | L1-M02 legacy/reference | DEPRECATE as reference/fixture |
| L1-M03 domain/application | validation_discovery/domain, application, contracts/v1 | Importable and broadly implemented | unit/contract tests; M03 evidence files | No asset eligibility/data-kind routing; many public contracts remain DRAFT | L1-M03 | ADAPT |
| L1-M03 persistence | validation_discovery/infrastructure/db; l1m03_0001 | Thirteen m03_* tables | mapping/migration tests and partial real migration evidence | Current schema lacks target asset eligibility/read models; some older repository paths remain incomplete | L1-M03 | KEEP immutable history, ADDITIVE migration later |
| L1-M03 API | api/router.py and four route modules; WorkflowDependency | Delegates to workflow in dirty tree; module-local/demo only | management API tests | No L5 gateway, no production composition; direct M03 management surface is not browser contract | L1-M03 public adapter | ADAPT behind L5-M01 |
| L1-M03 workers | workers/run_tasks.py; maintenance_tasks.py | Registration factories only | worker-shell tests | Not registered, no queue routing or production handlers | L1-M03 | ADAPT |
| Synchronous M03 workflow | infrastructure/synchronous_workflow.py: SynchronousPostgreSQLWorkflow | Untracked, real inline demo path | demo and module-local management tests | Inline provider I/O, PostgreSQL-specific, weak cancellation, not target durable worker path | Demo / transition reference | DEPRECATE after extracting reusable orchestration rules |
| Demo runtime | demo/runtime.py: build_demo_runtime, create_demo_process | Opt-in local path; mounts static UI and M03 | demo tests and smoke script | Composes operational PostgreSQL as external source; not production ownership | Demo only | DEPRECATE and retain for rollback |
| Demo management API | demo/management_console.py: DemoManagementService, create_demo_app | Synchronous PostgreSQL workflow | demo API/service tests | Provider-specific DTO, duplicate API, implicit validation before discovery, no target catalog/eligibility | Demo only | REMOVE_AFTER_PARITY |
| Static frontend | frontend/management-console/* | Served by demo app | source-string/API tests only | One viewport, dead controls, English-only, no routing/client generation, auto-discovery | Legacy demo; target is L5-M02 | REMOVE_AFTER_PARITY; DO_NOT_EXTEND |
| Migrations | migrations/versions/f000_0001; migrations/layer1 l1m01_0001 → l1m03_0001 | Foundation main role; Layer 1 only demo/manual | migration-head check and partial migration tests | main migrate role omits Layer 1; dormant runner points at public version-table schema while Alembic uses layer1_integration | Owning module per namespace | KEEP; ADAPT runner before activation |
| Contracts/OpenAPI | three spec contract directories; integration/layer1/contract-registry.md | Machine-verifiable candidates; mixed maturity | verify_contracts reports 31 schemas, 11 executable registry entries | Runtime registry exposes only foundation/M01 entries; M03 DRAFT; no L5 contract; target concepts absent | Contract owner per module | VERSION / EXTEND before code |
| Scripts/local dev | scripts/dev.py, dev_local.py, demo_smoke.py, verify_m03_workflow.py | Foundation CLI plus opt-in demo | script tests | docs/comments partly stale; demo path may touch configured provider DB; no one-command target stack | Assembly / developer experience | ADAPT |
| Tests/evidence | tests/*; integration/layer1/evidence/* | 304 deterministic tests collected in audited runs | See section 16 | Fake/mock and shape tests cannot prove provider, DB race, restart or CP03 | Each module + checkpoint owner | KEEP and expand honestly |

## 4. AS-IS runtime topology

~~~text
Main roles
  data_platform.bootstrap api
    -> foundation FastAPI
       -> GET /health
       -> POST/GET /api/v1/smoke-runs

  data_platform.bootstrap worker
    -> Celery queue foundation.smoke.v1
       -> data_platform.foundation.smoke

  data_platform.bootstrap migrate
    -> alembic.ini
       -> f000_0001 only

Opt-in demo role
  scripts/dev_local.py
    -> foundation migration + direct Layer 1 Alembic upgrade
    -> DemoRuntime
       -> M01 module-local container
       -> PostgreSQL M02 adapter bound to operational DB credential
       -> SynchronousPostgreSQLWorkflow writing M03 tables
       -> /demo/api/* + module-local /api/v1 M03 routes
       -> static frontend/management-console
~~~

Key consequence: the demo proves a narrow technical route but bypasses the target product
boundaries. It must never be used to claim official PostgreSQL support, global Layer 1 activation,
the 15-connector catalog or a completed management application.

## 5. Target topology

~~~text
Browser
  -> L5-M02 Management Web Application
     -> generated client from L5-M01 OpenAPI
        -> L5-M01 Management Gateway
           -> L1-M02 Connector Catalog query + server-side allowed actions
           -> L1-M01 Source commands/queries
           -> L1-M03 Validation/Discovery/Asset/Approval/Publication commands/queries

Layer 1 worker plane
  -> versioned Layer 1 queues
     -> durable validation/discovery handlers
        -> M02 executable adapter selected by exact pin
        -> M03 run/checkpoint/asset/candidate state
        -> M03 immutable published manifest + read reference
           -> versioned Layer 2 handoff

Operational PostgreSQL
  -> foundation, M01 and M03 owned schemas/tables
  -> never presented as an external thesis-core source
~~~

Target business invariants:

- ConnectorDefinition is product/catalog truth; executable binding is a separate deployment truth.
- M01 creates a source only after M02 returns allowed create_source=true.
- M03 accepts only a source/config snapshot whose connector remains executable and whose intended
  data kind is supported.
- Discovery may inventory out-of-scope assets, but publication filters them by explicit eligibility.
- Metadata-only evidence that cannot establish unstructured-file eligibility produces NEEDS_REVIEW,
  not an optimistic ELIGIBLE result.
- A steward override records actor, time, old/new status, rule version and reason.
- Candidate publication is an explicit command and creates an immutable manifest version and receipt.
- Layer 2 routes by data_kind, not provider name.

## 6. Locked glossary

| Term | Definition and invariant | Owner |
| --- | --- | --- |
| Connector | Reusable definition of how the platform can connect to a technology/service. It has no organization endpoint or credential. | L1-M02 |
| Source | Organization-configured instance of a connector, with identity, owner, environment, endpoint/location, credential reference, scope and lifecycle. | L1-M01 |
| Data kind | Pipeline routing class accepted by the thesis: NOSQL or UNSTRUCTURED_FILE. It is not a vendor or file extension. | Cross-contract; validated by M02/M03 |
| Data format | Concrete representation such as BSON, JSON document, PDF, DOCX, TXT, PPTX, PNG or JPEG. | M03 asset descriptor |
| Asset | Stable discovered technical unit such as database, collection, table, bucket, prefix, folder or file. It contains metadata only in Layer 1. | L1-M03 |
| Data model | Structured projection of assets and parent-child relationships for browsing and scope review. No single SQL hierarchy is imposed on all providers. | L1-M03; L5 projection |
| Validation run | Durable, explicit command execution that evaluates configuration, connectivity, authentication/authorization and capability. | L1-M03 |
| Discovery run | Durable, explicit metadata discovery with pages/checkpoints, coverage and terminal state. | L1-M03 |
| Candidate | Unpublished, version-bound discovery result after eligibility filtering/review, used to compute the publication diff. | L1-M03 |
| Manifest | Immutable, versioned, published technical selection of eligible/approved assets and evidence. | L1-M03 |
| Publication | Explicit audited transaction that validates gates, publishes a manifest, coordinates M01 state and creates a handoff/reference receipt. | L1-M03 orchestrates; M01 participates |
| Operational database | Internal PostgreSQL/Supabase storing platform state. It is infrastructure, not business input. | Foundation plus table-owning modules |
| External data source | Enterprise system configured from an executable connector. The external PostgreSQL card is not executable in this thesis baseline. | L1-M01 |

## 7. Module ownership

| Module | Owns | Must not own |
| --- | --- | --- |
| L1-M01 Source Registry | Source identity, config versions, lifecycle, environment, owner, credential reference, intended data kind, scope draft, publication participation | Connector catalog truth, provider I/O, run state, asset eligibility, manifest orchestration |
| L1-M02 Connector Catalog and Adapters | Exactly 15 ConnectorDefinition records, scope/status/capability, config schema, adapter descriptor/factory, conformance status, executable binding | Source lifecycle, validation/discovery run, candidate/manifest |
| L1-M03 Validation, Discovery and Publication | Durable runs, checkpoints, discovered assets, eligibility evidence/override, candidate, manifest, publication, reference and Layer 2 handoff | Source identity/config ownership, connector catalog ownership, business payload ingestion |
| L5-M01 Management Gateway | Browser-safe aggregation, auth/context, action guard, DTO mapping, pagination/error conventions and correlation propagation | Layer 1 domain decisions, ORM access, provider calls |
| L5-M02 Management Web Application | App shell, routes, view models, catalog/sources/assets/runs/approvals/audit/settings UX | Backend authority, secret storage, provider access, alternate approval state |
| Layer 2 | Consume published NOSQL/UNSTRUCTURED_FILE manifest/reference and run ingestion/extraction | Recreate source config, accept draft/out-of-scope assets, route by vendor |

Known ownership violations or risks:

- DemoManagementService orchestrates M01, M02 and M03 behind a demo-owned API.
- SynchronousPostgreSQLWorkflow is provider-specific orchestration inside M03 infrastructure.
- The static frontend directly consumes demo/M03 surfaces rather than L5-M01.
- M01 SourceType currently embeds connector identity and older product scope.
- Old architecture/process documents still treat PostgreSQL, REST and MCP as core Layer 1 types.

## 8. Connector matrix — exact catalog of 15

Runtime status below is the safe initial target state when the official catalog is introduced.
No connector is promoted to AVAILABLE merely because policy/reference code exists.

| Key / display | Provider | Native category | Native capabilities | Project scope | Accepted data kinds | Initial runtime status | Adapter available | Config schema | Allowed actions initially / when AVAILABLE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mongodb / MongoDB | MongoDB Inc. | NOSQL_DATABASE | database, collection, validator, index metadata | THESIS_CORE | NOSQL | NOT_IMPLEMENTED | false | future versioned schema | view; later create/validate/discover/publish |
| dynamodb / Amazon DynamoDB | AWS | NOSQL_DATABASE | table, key schema, indexes, capacity/stream metadata | THESIS_CORE | NOSQL | NOT_IMPLEMENTED | false | future versioned schema | view; later create/validate/discover/publish |
| cassandra / Apache Cassandra | Apache | NOSQL_DATABASE | cluster, keyspace, table, column/key/index metadata | THESIS_CORE | NOSQL | NOT_IMPLEMENTED | false | future versioned schema | view; later create/validate/discover/publish |
| s3-compatible / Amazon S3/S3-compatible | AWS / compatible vendor | OBJECT_STORAGE | bucket, prefix, object metadata, version/checksum | THESIS_CORE | UNSTRUCTURED_FILE | NOT_IMPLEMENTED | false | future versioned schema | view; later create/validate/discover/publish |
| google-drive / Google Drive | Google | COLLABORATIVE_FILE_STORAGE | drive, folder, file metadata, ownership/permission summary | THESIS_CORE | UNSTRUCTURED_FILE | NOT_IMPLEMENTED | false | future versioned schema | view; later create/validate/discover/publish |
| sharepoint / Microsoft SharePoint | Microsoft | ENTERPRISE_DOCUMENT_STORAGE | site, library, drive, folder and file metadata | THESIS_CORE | UNSTRUCTURED_FILE | NOT_IMPLEMENTED | false | future versioned schema | view; later create/validate/discover/publish |
| postgresql / PostgreSQL | PostgreSQL community | RELATIONAL_DATABASE | relational schema metadata, described only | CATALOG_ONLY | empty | NOT_IMPLEMENTED | false | null | view detail only; disabled reason required |
| mysql / MySQL | Oracle | RELATIONAL_DATABASE | relational schema metadata, described only | CATALOG_ONLY | empty | NOT_IMPLEMENTED | false | null | view detail only |
| snowflake / Snowflake | Snowflake | CLOUD_DATA_WAREHOUSE | warehouse/schema metadata, described only | CATALOG_ONLY | empty | NOT_IMPLEMENTED | false | null | view detail only |
| bigquery / Google BigQuery | Google | CLOUD_DATA_WAREHOUSE | project/dataset/table metadata, described only | CATALOG_ONLY | empty | NOT_IMPLEMENTED | false | null | view detail only |
| kafka / Apache Kafka | Apache | STREAMING_MESSAGING | topic/schema-registry capability, described only | CATALOG_ONLY | empty | NOT_IMPLEMENTED | false | null | view detail only |
| salesforce / Salesforce | Salesforce | SAAS_CRM | CRM object capability, described only | CATALOG_ONLY | empty | NOT_IMPLEMENTED | false | null | view detail only |
| rest-api / REST API | Protocol/generic | API | endpoint/payload capability, described only | CATALOG_ONLY | empty | NOT_IMPLEMENTED | false | null | view detail only |
| tableau / Tableau | Salesforce | BI_DASHBOARD | workbook/dashboard metadata, described only | CATALOG_ONLY | empty | NOT_IMPLEMENTED | false | null | view detail only |
| power-bi / Microsoft Power BI | Microsoft | BI_DASHBOARD | workspace/report/dataset metadata, described only | CATALOG_ONLY | empty | NOT_IMPLEMENTED | false | null | view detail only |

For every CATALOG_ONLY record, create_source, validate, discover and publish are false even if an
old adapter exists. disabled_reason is Chỉ giới thiệu – không hỗ trợ kết nối trong phiên bản khóa
luận. For a THESIS_CORE record, those actions remain false until runtime_status=AVAILABLE,
adapter_available=true, an exact executable binding exists and conformance evidence passes.

## 9. AS-IS to TO-BE gap matrix

| ID | Area and AS-IS evidence | Target | Owner / contract | Dependencies | Risk | Acceptance and evidence |
| --- | --- | --- | --- | --- | --- | --- |
| GAP-01 | Connector catalog: AdapterCatalog contains bound legacy descriptors, not 15 product definitions | One authoritative 15-record ConnectorDefinition projection with separate scope/status/readiness | M02 / ConnectorDefinition v1 | DEC-01, contract work | High | Counts 15/6/9; invariant tests; action guard tests |
| GAP-02 | Source registry: SourceType combines provider and source kind | Source v2 uses connector_key, intended_data_kinds and versioned config; no source for catalog-only | M01 / SourceRegistrationV2, SourceConfigVersionV2 | GAP-01 | High | v1 remains readable; creation denied for non-executable connector |
| GAP-03 | Validation: module-local/synchronous demo; no target connector gate | Explicit durable run for executable core source/config | M03 / Run contract | GAP-01,02, runtime wiring | High | restart-safe state, exact snapshot, idempotent command |
| GAP-04 | Discovery: demo may auto-validate and UI auto-runs discovery | Explicit command only; durable pages/checkpoints; refresh read-only | M03 + L5 | GAP-03 | Critical | network trace proves GET/mount/refresh create zero runs |
| GAP-05 | Eligibility: absent; change classification is not asset eligibility | Per-asset ELIGIBLE/NEEDS_REVIEW/OUT_OF_SCOPE with evidence and audited override | M03 / AssetDescriptor + eligibility contract | contract v2 | Critical | only eligible/approved assets enter candidate |
| GAP-06 | Asset browser: demo builds SQL schema/table/column tree only | Provider-specific NoSQL and file hierarchies, paged/filterable | M03 read model + L5 | GAP-05, gateway | High | MongoDB and file fixtures render without SQL terminology |
| GAP-07 | Run management: route shapes exist; main worker does not register tasks | Lists/details, QUEUED→terminal, cancel/retry/resume, sanitized durable progress | M03 / RunProjection | worker composition | High | worker-kill/restart and duplicate-delivery tests |
| GAP-08 | Approval: no eligibility review queue or candidate diff UX | Steward review of NEEDS_REVIEW and candidate-vs-published diff | M03 + L5 | GAP-05,06 | High | decision actor/reason/time and immutable receipt |
| GAP-09 | Publication: dirty demo publishes M03 manifest synchronously for PostgreSQL | Atomic target manifest containing only accepted data kinds/assets | M03 orchestrates, M01 participates | GAP-03–08 | Critical | fault injection, replay and no partial effects |
| GAP-10 | Layer 2 handoff: draft read-reference contracts; no target consumer | Versioned manifest/reference routed by data_kind | M03→L2 public contract | GAP-09 | High | one NOSQL and one file manifest consumed; draft rejected |
| GAP-11 | Audit: foundation/M01/M03 stores exist; no unified operator view | L5 audit projection by actor/action/entity/time/correlation | L5-M01/M02 | gateway and event mapping | Medium | browser filter and source event trace |
| GAP-12 | Dashboard: static PostgreSQL metrics share same control viewport | Aggregated health/source/asset/run/approval summary with drill-down only | L5-M01/M02 | catalog/source/run projections | Medium | no configuration/tree on dashboard; real counts |
| GAP-13 | Frontend: static HTML/CSS/JS, dead controls, no router/generated client | React+TS+Vite SPA with route, query/form state and design tokens | L5-M02 | Management OpenAPI | High | route/deep-link/state/component/browser tests |
| GAP-14 | Gateway: absent; browser calls demo and module routes | L5-M01 is sole browser API and maps downstream contracts | L5-M01 / Management OpenAPI | contract decisions | Critical | browser network allowlist; no provider/DB direct access |
| GAP-15 | Auth/action policy: demo hard-codes PLATFORM_ADMIN; frontend decides presentation locally | Backend returns and enforces allowed_actions/disabled_reason | L5-M01 + owning L1 module | connector/state contract | High | direct unauthorized API calls fail; UI mirrors result |
| GAP-16 | Credential handling: reference approach exists, production directory absent | Versioned credential-reference port and schema-driven auth methods | M01/M02; later hardening | connector schemas | Medium now | no raw secret in read contracts; functional local provider profile |
| GAP-17 | Observability: foundation correlation exists; demo/M03 consistency incomplete | Request/run correlation and business event trace | owning modules + L5 | durable runtime | Later | correlation preserved API→worker→publication |
| GAP-18 | Local runtime: foundation command and separate demo; Layer 1 migration not in main role | One documented non-destructive profile for API/worker/UI/owned migrations | Assembly | activation gates | Medium | clean start/restart without Docker requirement when managed services configured |
| GAP-19 | Test/evidence: strong deterministic suite but fake/mock gaps and format failure | Contract, architecture, DB/provider, browser and recovery evidence mapped to each AC | Each module/checkpoint | all above | High | no fake/manual-only completion claim; immutable evidence bundle |

## 10. Keep / Adapt / Deprecate / Remove matrix

| Component | Decision | Reason and conditions |
| --- | --- | --- |
| Foundation health/smoke/audit/redaction/DB/queue primitives | KEEP | Neutral, active baseline; preserve existing APIs and tests |
| Operational PostgreSQL/Supabase and existing owned data | KEEP | Platform state store, not external connector; never drop for scope change |
| M01 domain/application/persistence/API | ADAPT | Reuse lifecycle/version/idempotency/audit, introduce v2 connector/data-kind contract additively |
| Existing SourceType enums | DEPRECATE | Keep v1 readability; do not extend as target catalog truth |
| M02 selection/compatibility/error logic | ADAPT | Reuse exact pin and compatibility semantics; split product catalog from executable bindings |
| M02 provider policy code | ADAPT selectively | MongoDB/S3/Drive rules are references; PostgreSQL/REST/MCP cannot define target readiness |
| PostgreSQL demo/operational adapter | DEPRECATE | Reference, fixture and regression only; never bind external PostgreSQL catalog card |
| M03 domain/canonicalization/manifest/publication foundations | ADAPT | Preserve useful deterministic/versioning logic; add asset eligibility and target data-kind fields |
| M03 old stub implementations at HEAD | DO_NOT_USE | Current working routes supersede them locally; fake success must not return |
| SynchronousPostgreSQLWorkflow | DEPRECATE / TRANSITION_REFERENCE / DO_NOT_ACTIVATE | Preserve on `review/m03-sync-transition`; extract provider-neutral rules behind durable handlers; remove only after CP03-v2 parity |
| Layer 1 reserved composition and false flag | KEEP | Correct safety gate; replace only after explicit activation criteria |
| Existing migrations and history | KEEP | Additive-first; preserve IDs, versions and audit |
| Existing contract versions | KEEP + VERSION | Keep readable baselines; add reviewed versions where semantics break |
| Static management console | REMOVE_AFTER_PARITY | Freeze as legacy-demo; do not grow into product SPA |
| DemoManagementService and demo runtime | DEPRECATE | Retain for rollback and regression until target golden paths pass |
| app.js auto-discovery behavior | DO_NOT_USE | Business-rule violation; target refresh must be query-only |
| Existing tests/evidence | KEEP | Reclassify fake/mock versus external proof; do not treat historical green as target completion |
| MCP connector legacy code | DEPRECATE / hidden | Not one of the official 15; retain only if historical data needs readability |
| REST/OpenAPI legacy core code | DEPRECATE | Official REST card is CATALOG_ONLY; no runtime target in baseline |

## 11. Contract impact map

### 11.1 Keep readable

- Foundation health/smoke contracts and shared error/context primitives.
- SourceRegistrationV1 and SourceConfigVersionV1 for historical read/migration only.
- SourceLifecycleEventV1 and revoke v1 history.
- M01 lifecycle and concurrency semantics where they do not depend on legacy SourceType.
- Existing manifest/reference history and IDs.

### 11.2 Compatible extension candidates

- Problem details may add optional safe fields only if existing consumers remain valid.
- Existing audit/event envelopes may add optional target context only after compatibility tests.
- M02 exact adapter pin and normalized-error shapes may be reused by the new executable binding.

### 11.3 New or materially revised contracts

| Contract | Treatment | Required target semantics |
| --- | --- | --- |
| ConnectorDefinitionV1 | New, M02-owned | 15 records, project_scope, runtime_status, native capabilities, accepted kinds, adapter availability, actions and disabled reason |
| SourceRegistrationV2 | New major, M01-owned | connector_key and intended_data_kinds; legacy source_type no longer authoritative |
| SourceConfigVersionV2 | New major, M01-owned | connector schema version, endpoint/location, scope and credential reference; immutable |
| DiscoveredAssetDescriptorV1 | New, M03-owned | stable ID/path, asset kind, data format/kind, eligibility and evidence |
| Validation/Discovery Run projection | Review/version | durable state, progress/step, retryability, cancellation, correlation and safe error |
| Candidate/Manifest target contract | Revise DRAFT or introduce v2 after consumer review | only eligible/approved assets, data_kind, evidence/rule version, immutable receipt |
| Layer 2 handoff | New/reviewed version | data-kind routing, published version/reference only |
| L5-M01 Management OpenAPI | New | dashboard, catalog, sources, assets, runs, approvals, audit and server-computed actions |

Because most M03 contracts are DRAFT, they may be replaced before BASELINE, but the registry must
record the supersession explicitly. DRAFT does not permit silent schema drift.

### 11.4 Deprecate

- TechnicalDiscoveryV1 duplicate in favor of one M03-consumer-owned page contract.
- Provider-based SourceType as product-scope authority.
- Demo /demo/api routes after target parity.
- Direct browser consumption of M01/M03 module APIs.
- Legacy REST/MCP and external PostgreSQL execution paths in the thesis runtime.

### 11.5 L5-M01 route ownership

The browser-visible API must include dashboard summary, connector catalog/detail, source
list/detail/config versions, validation/discovery command and run queries, asset list/detail,
candidate/diff/approval/publication and audit queries. L5-M01 may aggregate/map these surfaces but
must not recreate their domain rules.

### 11.6 Canonical specification ownership

- `specs/001-l1-m01-source-registry`, `002-l1-m02-connector-adapters` and
  `003-l1-m03-validation-discovery` remain the only canonical Layer 1 specs. All Layer 1 contract,
  eligibility, publication and handoff changes update these specs instead of creating another one.
- `specs/004-l5-m01-management-gateway` is the sole canonical L5-M01 spec. It owns the browser-safe
  gateway, aggregation, authorization/context, action guard, DTO mapping and management OpenAPI.
- `specs/005-l5-m02-management-web-app` is the sole canonical L5-M02 spec. Dashboard, Connector
  Catalog, Sources, Assets, Runs and Approvals are requirements/tasks within it.
- A screen, provider, endpoint or checkpoint must never create an additional canonical spec.

## 12. Dependency-ordered task register

TRN-001 is complete as a decision-recording task in this plan. All other tasks remain NOT_STARTED.
Expected files are planning targets, not authorization to edit them.

| ID | Owner | Work / expected files | Depends on | Input → output contract | Acceptance / test | Rollback |
| --- | --- | --- | --- | --- | --- | --- |
| TRN-001 | Architecture | **COMPLETE in this plan:** record confirmed DEC-02/03/05/06/09 and checkpoint/spec ownership | none | owner decisions → locked planning baseline | decisions have date, scope and migration consequence | retain previous plan revision and current runtime |
| TRN-002 | Migration/review | Audit mixed commit 160b189 and preserve only the synchronous M03 workflow on `review/m03-sync-transition` using a reviewed exact-file/hunk allowlist | TRN-001 | a677245→160b189 diff + provenance + owner direction → isolated `TRANSITION_REFERENCE / DO_NOT_ACTIVATE` commit | no unrelated file/hunk; both SHAs and tests recorded; no production/browser activation; main remediation separately approved | stop without rewriting, reverting, deleting or recommitting unclear work |
| CON-001 | Cross-module | Lock glossary, connector keys, data kinds, eligibility and action vocabulary in canonical L1 specs `001`/`002`/`003` | TRN-001,TRN-002 | change doc → reviewed vocabulary | no provider/data-kind ambiguity; spec analysis clean | revert documentation commit only |
| CON-002 | M02 | Specify ConnectorDefinitionV1 and catalog/action invariants | CON-001 | glossary → schema/examples | exactly 15/6/9; invalid combinations rejected | keep legacy AdapterCatalog untouched |
| CON-003 | M01 | Specify SourceRegistrationV2/SourceConfigVersionV2 and v1 compatibility | CON-001,002 | connector definition → source v2 | legacy fixtures readable; catalog-only creation impossible | dual-read v1 remains |
| CON-004 | M03 | Specify AssetDescriptor, eligibility/evidence, candidate/manifest and override workflow | CON-001,003 | source v2 → M03 target contracts | unknown file structure defaults NEEDS_REVIEW; only evidence/authorized confirmation yields ELIGIBLE; OUT_OF_SCOPE has explicit evidence; every override has actor/reason/timestamp/audit evidence | keep current DRAFT contracts |
| CON-005 | M03/L2 | Specify published manifest/reference/handoff version | CON-004 | target manifest → L2 consumer | route by data_kind; draft rejected | old reference remains readable only |
| CON-006 | L5-M01 | Specify Management OpenAPI, paging/errors and allowed_actions | CON-002–005 | L1 public contracts → browser contract | no invented UI fields; generated client compiles | no browser cutover |
| SPC-004 | L5-M01 | Create only canonical spec `004-l5-m01-management-gateway` for gateway, aggregation, authorization and action guard | CON-006 | reviewed L1 contracts + management API → L5-M01 module spec | no screen/provider/endpoint/checkpoint spec; SpecKit analysis clean | revert spec-only change |
| SPC-005 | L5-M02 | Create only canonical spec `005-l5-m02-management-web-app`; capture Dashboard, Connector Catalog, Sources, Assets, Runs and Approvals as requirements/tasks | CON-006 | management API + locked frontend stack → L5-M02 module spec | no Next.js; no per-page spec; SpecKit analysis clean | revert spec-only change |
| CON-007 | Contract governance | Update contract registry, compatibility matrix, examples and consumer tests | CON-002–006,SPC-004,SPC-005 | reviewed schemas → maturity records | no unreviewed BASELINE; verifier green | restore registry/docs |
| CAT-001 | M02 | Implement authoritative 15-definition catalog and read projection | CON-007 | ConnectorDefinitionV1 → catalog query | deterministic 15/6/9 counts and keys | feature flag returns no target catalog |
| CAT-002 | M02/L5-M01 | Implement server-side allowed-action evaluator | CAT-001 | catalog + runtime binding → actions/reason | forged create/validate/discover/publish rejected | disable all mutations |
| SRC-001 | M01 | Add v2 domain mapping and additive persistence migration | CON-007,CAT-002 | source v2 → stored source/config v2 | IDs/history retained; fresh+upgrade tests | dual-read old schema; no destructive downgrade |
| SRC-002 | M01 | Implement source commands/queries using M02 action port | SRC-001,CAT-002 | allowed action → v2 lifecycle | core+available only; idempotency/ETag pass | route new commands off |
| ELG-001 | M03 | Implement asset/data-kind/eligibility domain and rule evidence | CON-007 | discovered metadata → classified asset | conservative NEEDS_REVIEW default; audit override | do not publish target candidates |
| RUN-001 | M03 | Refactor synchronous demo rules into provider-neutral durable run handlers | SRC-002,ELG-001 | config snapshot + connector port → durable runs | no provider-specific branch in application layer | keep demo path isolated |
| RUN-002 | M03/assembly | Register versioned queues/tasks, lease/retry/cancel and maintenance handlers | RUN-001 | run command → worker state transitions | kill/restart/redelivery tests, no duplicate effects | stop Layer 1 queues; leave foundation active |
| CMP-001 | Assembly | Add gated Layer 1 composition for M01/M02/M03 ports, routers, workers and migrations | CAT-002,SRC-002,RUN-002 | module factories → runtime container | still disabled by default; readiness truthful | LAYER1_IMPLEMENTED false; foundation-only |
| GW-001 | L5-M01 | Implement FastAPI gateway shell, aggregation, authorization/action guard, mapping, pagination, errors and correlation | SPC-004,CON-006,CMP-001 | L1 APIs → browser-safe Management OpenAPI | contract/integration tests, no ORM/provider imports; browser cannot invoke synchronous provider work | do not mount gateway |
| UI-001 | L5-M02 | Create React+TypeScript+Vite foundation with React Router, TanStack Query, React Hook Form, Zod, Ant Design custom tokens and OpenAPI-generated client | SPC-005,CON-006 | Management OpenAPI → compiled SPA | `/dashboard` shell at 1280/1440; mock contract tests; no Next.js dependency | legacy UI remains default |
| UI-002 | L5-M02/L5-M01 | Dashboard read model and page | GW-001,UI-001 | dashboard summary → drill-down UI | real counts; no config/model tree | hide route |
| UI-003 | L5-M02/M02 | Connector catalog/detail UI | CAT-002,GW-001,UI-001 | catalog projection → 15 cards/detail | filters work; disabled reasons/actions exact | hide target route |
| UI-004 | L5-M02/M01 | Source Registry list/detail shell | SRC-002,GW-001,UI-001 | source projections → list/detail | search/sort/page/filter deep-link | keep legacy registry |
| UI-005 | L5-M02 | Six-step schema-driven source wizard | UI-003,004 | core connector schema/actions → create command | opens only AVAILABLE core; field errors; no secret echo | disable create CTA |
| UI-006 | L5-M02/M03 | Source detail, validation and discovery run pages | RUN-002,GW-001,UI-004 | run projections → explicit commands/progress | reload creates no run; cancel/retry state-valid | disable commands |
| WAV-A01 | M02 | MongoDB executable adapter and conformance suite | RUN-001,CON-007 | connector operation → technical pages | metadata-only; exact pin; AVAILABLE only after pass | status DISABLED/NOT_IMPLEMENTED |
| WAV-A02 | M02 | S3-compatible executable adapter and conformance suite | RUN-001,CON-007 | connector operation → file metadata pages | no object body; pagination/checksum evidence | status DISABLED/NOT_IMPLEMENTED |
| WAV-A03 | M02 | Google Drive executable adapter and conformance suite | RUN-001,CON-007 | connector operation → file metadata pages | no download/export content; shared-drive paging | status DISABLED/NOT_IMPLEMENTED |
| AST-001 | M03/L5-M01 | Asset inventory/detail/filter/paging and classification-review APIs | ELG-001,RUN-002,WAV-A01–03 | discovered assets → browser-safe read models | NoSQL/file hierarchies and evidence exposed | hide assets route |
| UI-007 | L5-M02 | Assets/Data Model Explorer and review controls | AST-001,UI-001 | asset read/override commands → explorer | URL filters; NEEDS_REVIEW workflow; no content preview | read-only/hidden route |
| PUB-001 | M03/M01 | Candidate diff, approval and atomic target publication | AST-001,CON-005 | approved eligible assets → immutable manifest | fault/replay/concurrency tests; receipt and audit | block publish; preserve old current |
| UI-008 | L5-M02 | Approval/diff/publish and receipt UI | PUB-001,UI-007 | candidate/diff/actions → publication command | actor/warnings/diff/receipt shown; conflict handled | disable publish |
| L2H-001 | M03/L2 | Implement Layer 2 consumer/reference handoff for both data kinds | PUB-001 | published manifest/reference → consumer receipt | one NOSQL and one file path; draft/superseded rejected | stop consumer; manifest remains current |
| CPV2-001 | Quality/architecture | Execute and approve `L1-CP03-v2` using two independent full golden paths | L2H-001,UI-008,E2E-09 | NoSQL path + unstructured-file path → checkpoint evidence bundle | both traverse UI through recovery after restart; either missing/failing means NOT PASS | keep v2 not passed; retain v1 as historical only |
| WAV-B01 | M02 | DynamoDB adapter/conformance | WAV-A gates stable | connector operation → NoSQL pages | control API only; no item scan | status NOT_IMPLEMENTED |
| WAV-B02 | M02 | Cassandra adapter/conformance | WAV-A gates stable | connector operation → NoSQL pages | system metadata only; no business SELECT | status NOT_IMPLEMENTED |
| WAV-B03 | M02 | SharePoint adapter/conformance | WAV-A gates stable | connector operation → file pages | list/library distinction; no file body | status NOT_IMPLEMENTED |
| HARD-001 | L5/L1 | RBAC, credential-provider, redaction and security hardening | business CPs 1–8 | action/context contracts → enforced policy | negative direct-API and leak tests | disable mutation/provider profiles |
| HARD-002 | L5/L1 | Accessibility, responsive behavior, observability and performance budgets | business UI complete | pages/runs → release evidence | keyboard/WCAG, 1280/1440, correlation, budgets | keep legacy/default route |
| TST-001 | Quality | CI matrices, provider-credential lanes, recovery/fault/browser suites | all relevant tasks | AC traceability → immutable evidence | required gates mapped; no fake completion | fail release, not production data |
| CUT-001 | Migration lead | Dual-read rehearsal, UI canary, default-route switch and rollback drill | checkpoints 1–10 | old+new runtime → cutover decision | restart/state parity and signed rollback drill | route back to legacy; flags off |
| CLN-001 | Architecture | Remove demo/API/static legacy only after parity and importer proof | CUT-001 sign-off | removal inventory → deletion PR | zero runtime import/path; recovery tag known | revert deletion PR/tag |
| DOC-001 | All owners | Update canonical specs, runbooks, evidence and thesis traceability | each checkpoint | implementation evidence → reviewed docs | command/results/known limits recorded | documentation-only revert |

Critical path:

TRN-001 (complete) → TRN-002 → CON-001…006 → SPC-004/005 → CON-007 → CAT-001/002 →
SRC-001/002 + ELG-001 → RUN-001/002 → CMP-001 → GW-001 + UI foundation → Wave A + assets →
publication → Layer 2 handoff → CPV2-001 → cutover.

## 13. Decision log and confirmation status

| ID | Conflict / evidence | Locked decision | Compatibility and migration | Status |
| --- | --- | --- | --- | --- |
| DEC-01 | Older design/process defines six core SourceType values including PostgreSQL, REST and MCP; new change document defines six different core connectors | New change document wins; old types become legacy compatibility data, not official catalog | v2 source/config; legacy hidden/reference status; no destructive rewrite | RESOLVED by governing change document |
| DEC-02 | Old CP03 is a PostgreSQL full-Layer-1 checkpoint; external PostgreSQL is now CATALOG_ONLY | Preserve `L1-CP03-v1 — Legacy PostgreSQL` as `SUPERSEDED / HISTORICAL / NOT PASS FOR CURRENT SCOPE`; create `L1-CP03-v2 — Thesis-Core Operational E2E` as the current completion checkpoint | v2 requires independent NoSQL and unstructured-file UI-to-recovery paths; PostgreSQL remains reference/regression evidence only | CONFIRMED 2026-10-15 |
| DEC-03 | Current working tree adds synchronous real M03 demo behavior, while gap report says every M03 route is stub | Preserve on `review/m03-sync-transition` as `TRANSITION_REFERENCE / DO_NOT_ACTIVATE`; do not wire production composition or synchronous browser-to-provider calls | Exact-file/hunk allowlist and provenance review before commit; mixed or unclear changes cause an immediate stop/report; adapt rules only through durable parity | CONFIRMED 2026-10-15 |
| DEC-04 | M03 DRAFT manifest is structure/change-oriented and has no per-asset eligibility | Extend/revise DRAFT before BASELINE; add asset descriptor, eligibility and data kind | Existing IDs/history readable; candidate/manifest migration additive | Required contract review, not an open architecture choice |
| DEC-05 | Layer 1 cannot establish some file structures safely from metadata | Default uncertainty to NEEDS_REVIEW; ELIGIBLE requires sufficient evidence or authorized confirmation; NEEDS_REVIEW cannot publish; OUT_OF_SCOPE requires clear unsupported/non-thesis/unsafe-inspection evidence | Every HITL/override stores actor, reason, timestamp and audit evidence; never infer solely from extension | CONFIRMED 2026-10-15 |
| DEC-06 | Detailed architecture proposes React/Next.js; change tab chooses React+TS+Vite SPA | Use React + TypeScript + Vite, React Router, TanStack Query, React Hook Form, Zod, Ant Design custom tokens and an OpenAPI-generated client; no Next.js in thesis scope | FastAPI/L5-M01 remains the backend and sole browser-safe management API; legacy static console is frozen | CONFIRMED 2026-10-15 |
| DEC-07 | Main migration role omits Layer 1; dormant head reader uses public while Alembic uses layer1_integration | Keep isolated namespace; fix reader/runner before activation; make main profile explicitly run owned forward migrations | Additive rehearsal and rollback; no database reset | RESOLVED by architecture |
| DEC-08 | Current M02 AdapterCatalog name could be confused with the 15-item product catalog | Introduce explicit ConnectorDefinitionCatalog and keep executable AdapterBindingRegistry separate | Adapter selection callers migrate behind ports | RESOLVED by ownership model |
| DEC-09 | L5 appendix proposes spec IDs 004/005, while only three canonical L1 specs currently exist | Permit exactly `004-l5-m01-management-gateway` and `005-l5-m02-management-web-app`; screens/providers/endpoints/checkpoints remain requirements/tasks, never specs; L1 changes update `001`/`002`/`003` | L5-M01 owns gateway/aggregation/authorization/action guard; L5-M02 owns Dashboard/Catalog/Sources/Assets/Runs/Approvals | CONFIRMED 2026-10-15 |
| DEC-10 | Priority request defers security/performance/environment concerns | Schedule them after business checkpoints but keep them as non-waivable cutover gates | HARD-001/002 and checkpoint 10 remain mandatory | RESOLVED by scope priority |

## 14. Incremental E2E checkpoints

### 14.1 CP03 versioned definition

`L1-CP03-v1 — Legacy PostgreSQL` is retained without rewriting its historical definition. Its state
is permanently recorded for this transition as `SUPERSEDED / HISTORICAL / NOT PASS FOR CURRENT
SCOPE`. Its code, reports and tests may support regression analysis only; they cannot satisfy any
current Layer 1 completion or activation gate.

`L1-CP03-v2 — Thesis-Core Operational E2E` is the current Layer 1 completion checkpoint. It is PASS
only when two independent golden paths both pass:

1. One THESIS_CORE NoSQL source.
2. One THESIS_CORE unstructured-file source.

Each path must independently traverse the real UI → source creation → validation → discovery →
eligibility/review → manifest publication → Layer 2 handoff → persistence and recovery after
API/worker/UI restart. A shared browser shell or gateway is allowed, but one path's provider,
source/config, runs, assets, review decisions, manifest, handoff receipt and recovery evidence cannot
stand in for the other. If either path is absent, simulated, synchronous-only, unpublished, rejected
by Layer 2 or not recovered after restart, CP03-v2 is NOT PASS.

### 14.2 Incremental evidence gates

| CP | Preconditions | Action | Expected result | Required evidence | Stop condition |
| --- | --- | --- | --- | --- | --- |
| E2E-01 Catalog truth | CON-002 and CAT-001/002 | Query catalog and forge mutation calls | Exactly 15/6/9; all non-AVAILABLE/catalog-only mutations rejected by backend | contract report, API assertions, catalog snapshot | count/invariant/action mismatch |
| E2E-02 Real management reads | GW-001, UI-001–003 | Open dashboard/catalog through browser | UI reads L5-M01 real API; no hard-coded readiness | browser trace, screenshot, generated-client build | browser calls module/provider directly |
| E2E-03 Source creation | one Wave A connector AVAILABLE; SRC/UI wizard ready | Create source through six-step wizard and reload | Immutable source/config persists; duplicate command replays | DB assertions, API/browser trace | catalog-only or non-available source created |
| E2E-04 Durable validate/discover | RUN-002 | Start commands, refresh, restart worker/API, cancel/retry valid paths | Durable exact-snapshot runs; refresh creates none | run rows, task trace, restart video/log | sample UUID/fake success/duplicate run |
| E2E-05 NoSQL golden path | MongoDB preferred Wave A | UI→create→validate→discover→eligibility/review→publish→L2 handoff→restart recovery | independent NoSQL assets, decisions, manifest and receipt persist | provider audit, UI/API trace, manifest/receipt, before/after restart hashes | business document/sample read or any missing stage |
| E2E-06 File golden path | S3 or Google Drive Wave A | UI→create→validate→discover→eligibility/review→publish→L2 handoff→restart recovery | independent file hierarchy, decisions, manifest and receipt persist; uncertain structure is reviewed | provider audit, UI/API trace, eligibility/HITL audit, manifest/receipt, before/after restart hashes | file body downloaded at Layer 1, NEEDS_REVIEW published, or any missing stage |
| E2E-07 Approval/publication | E2E-05/06 candidates | Review, override if authorized, publish | only eligible/approved assets; immutable version/receipt | diff, audit, transaction/fault tests | partial effects or OUT_OF_SCOPE publish |
| E2E-08 Layer 2 handoff | published NoSQL and file manifests | Consumer receives event/resolves reference | routing by data_kind and exact version/scope | consumer contract test, receipt, dependency graph | draft/superseded accepted |
| E2E-09 Restart persistence | both E2E-05 and E2E-06 completed independently | restart API/worker/UI and refetch each path | both paths' sources, runs, decisions, manifests and receipts remain unchanged/recoverable | per-path before/after hashes, DB identity and recovery trace | either path has UI-only/transient state loss |
| E2E-10 Recovery/cutover | business paths green; HARD tasks complete | failure injection, rollback drill and route canary | recoverable target; legacy fallback works until sign-off | fault timeline, rollback record, approvals | any irreversible or unobserved failure |

## 15. Test and evidence matrix

| Layer | Required coverage | CI policy | Credential/environment lane | Evidence |
| --- | --- | --- | --- | --- |
| Unit | catalog invariants, mappings, eligibility rules, state machines, scope compiler, DTO mapping | Required every PR | No | report and requirement IDs |
| Contract | schemas/examples/OpenAPI, generated client compile, producer/consumer compatibility | Required every PR | No | contract diff and registry maturity |
| Architecture | dependency/import rules, module/table ownership, no frontend ORM/provider imports | Required every PR | No | zero-violation JSON |
| Integration | M01/M03 persistence, transactions, queue handlers, gateway aggregation | Required with local deterministic DB fixture | Managed DB lane for parity | DB identity and row/effect counts |
| Component/UI | routes, forms, tables, state components, filters, errors and permission states | Required every UI PR | Mock server generated from contract | component report and snapshots |
| Browser E2E | 10 checkpoints and negative paths | Required for release branches; focused smoke per PR | Wave provider lanes as needed | trace, screenshot/video, API log |
| Real provider | metadata-only conformance for each core connector | Required before that connector becomes AVAILABLE | Yes, isolated credential profile | provider audit, page/cursor facts |
| Local deterministic fixture | no-network catalog/source/run/publication behavior | Required every PR | No | reproducible command output |
| Recovery | worker death, duplicate delivery, lost response, restart, rollback | Required before cutover | DB/broker environment | fault timeline and invariant assertions |
| Security | action bypass, secret/business-payload scan, tenant/audience negative cases | Later hardening PRs and release gate | Selected provider lane | leak scan and negative API report |
| Accessibility | keyboard, focus, names/roles, contrast and error announcement | Required for UI release | Browser | automated + manual checklist |
| Performance budget | list paging, app-shell render, ordinary interactions, run/provider latency separately | Release gate after business completion | representative data/provider | budget report with dataset size |

Current evidence classification:

- 273 non-integration/non-E2E tests passed in this audit.
- 29 integration-marked tests passed, but many use fakes/mocks or static migration assertions.
- 2 E2E-marked tests passed; both are deterministic business-logic journeys, not target provider/browser E2E.
- 36 focused demo/M03/PostgreSQL adapter tests passed.
- No real provider/database command was run by this audit.
- Historical live Supabase evidence remains documentary evidence only and cannot pass target CP03.

## 16. Migration, cutover and rollback

### 16.1 Additive-first data migration

1. Record a database backup/restore point and current heads; never run destructive reset commands.
2. Add target catalog/read-model state without changing existing source/config rows.
3. Add connector_key, intended_data_kinds and migration-status fields or target tables in an
   owner-approved M01 revision. Do not overload old SourceType columns.
4. Backfill deterministic mappings:
   - MONGODB → mongodb / THESIS_CORE / NOSQL.
   - S3_COMPATIBLE → s3-compatible / THESIS_CORE / UNSTRUCTURED_FILE.
   - GOOGLE_DRIVE → google-drive / THESIS_CORE / UNSTRUCTURED_FILE.
   - POSTGRESQL → postgresql / CATALOG_ONLY / LEGACY_REFERENCE.
   - REST_OPENAPI → rest-api / CATALOG_ONLY / LEGACY_REFERENCE.
   - MCP_SERVER → hidden legacy OUT_OF_SCOPE, not connector 16.
5. A file asset whose structure cannot be established safely from metadata becomes NEEDS_REVIEW and
   cannot publish. It becomes ELIGIBLE only with sufficient evidence or an authorized human
   confirmation. OUT_OF_SCOPE requires clear evidence that it is outside the two thesis data kinds,
   unsupported, or unsafe to inspect. Every HITL/override records actor, reason, timestamp and audit
   evidence.
6. Preserve source/config IDs, row versions, audit, historical manifests and references.
7. Introduce asset eligibility state additively; do not reinterpret historical change_type.
8. Rehearse fresh install, upgrade from v1, dual-read, rollback and restore before deployment.
9. Destructive column/table removal is a separate post-parity project and is not implied here.

### 16.2 Contract v1/v2

- Keep v1 deserialization and historical query paths.
- All new writes use v2 after the compatibility gate.
- Gateway maps v1 historical records to an explicit legacy view; it does not invent executable
  actions.
- Publish under target rules requires v2 source/config and target asset/candidate contracts.
- Consumer migration completes before any v1 surface is deprecated.

### 16.3 Legacy demo retention

- Freeze screenshots, route inventory and deterministic regression tests.
- Serve only as an explicitly labeled legacy-demo profile during transition.
- Do not connect the official PostgreSQL card to it.
- Do not extend it with new catalog cards or target business rules.
- Remove only after target NoSQL and file golden paths, target publication, restart persistence,
  rollback drill and owner sign-off.

### 16.4 Connector promotion to AVAILABLE

All conditions are mandatory:

1. THESIS_CORE definition and versioned config schema reviewed.
2. Executable exact-pin adapter bound in the target registry.
3. At least one accepted data kind.
4. Metadata-only conformance and prohibited-operation tests pass.
5. Normalized errors, paging/cursor, cancellation and resource bounds pass.
6. Source→validate→discover→eligibility→candidate integration passes.
7. Provider evidence recorded; allowed_actions recomputed by backend.
8. Rollback can set DISABLED without data loss.

### 16.5 LAYER1_IMPLEMENTED = True

Do not change the flag until:

- M01/M02/M03 target contracts are reviewed at their required maturity;
- the main composition mounts reviewed Layer 1 public surfaces and registers queues/tasks;
- Layer 1 forward migrations and readiness checks are part of the supported runtime profile;
- one NoSQL and one unstructured-file connector pass target business checkpoints;
- target publication and Layer 2 handoff pass;
- restart/recovery and rollback pass;
- there are no fake/stub success paths; and
- the project owner explicitly approves activation.

### 16.6 CP03 recognition

The checkpoint history is versioned, not rewritten:

- `L1-CP03-v1 — Legacy PostgreSQL`: `SUPERSEDED / HISTORICAL / NOT PASS FOR CURRENT SCOPE`.
  PostgreSQL evidence remains useful for regression/reference only.
- `L1-CP03-v2 — Thesis-Core Operational E2E`: current checkpoint. PASS requires the two independent
  golden paths defined in section 14.1, including UI entry, publication, Layer 2 handoff and
  persistence/recovery after restart. Both paths must pass; one path cannot compensate for the other.

No historical v1 result, synchronous demo result, fake/provider mock, or partial E2E sequence may be
reported as CP03-v2 completion.

### 16.7 Frontend cutover and rollback

Cutover conditions:

- L5-M01 OpenAPI and generated client are pinned.
- Dashboard, catalog, sources, wizard, detail, assets, runs and approvals have real routes/states.
- E2E-01 through E2E-09 pass.
- No auto-run on mount/refresh.
- Target UI has loading, empty, partial, error, permission and conflict states.
- User-acceptance and rollback drill are signed.

Rollback sequence:

1. Stop target mutation entry points and Layer 1 worker queues.
2. Route users back to the frozen legacy demo only if its operational assumptions are still valid.
3. Keep additive schema and new immutable records; do not downgrade/delete data under incident pressure.
4. Set affected connector runtime_status to DISABLED.
5. Restore the prior application version and verify existing v1 reads.
6. Reconcile queued/leased runs and outbox events before retry.

## 17. Risks and controls

| Risk | Control |
| --- | --- |
| Fifteen cards imply fifteen working adapters | Separate project_scope/runtime_status/adapter_available/actions and enforce server-side |
| Existing PostgreSQL code accidentally enables external card | Explicit DO_NOT_USE binding rule and catalog action tests |
| Eligibility requires content knowledge that Layer 1 cannot obtain | Conservative NEEDS_REVIEW plus audited steward decision |
| Mixed transition commit 160b189 is treated as reviewed or remains unisolated on main | Stop; audit provenance/hunks; preserve an exact allowlist on the review branch; obtain separate approval for any main-branch remediation |
| Synchronous demo is mistaken for durable operations | Keep demo label; durable queue/restart evidence mandatory |
| Contract rewrite breaks historical data | v2 additive, dual-read, fixtures and upgrade rehearsal |
| UI hard-codes catalog or domain rules | generated client, backend allowed_actions, schema-driven forms |
| Big-bang frontend/backend rewrite | incremental checkpoints and legacy fallback |
| Old specs regenerate provider-specific work | update only three canonical L1 specs and one spec per L5 module |
| Fake/mock tests create false completion | evidence matrix distinguishes deterministic, DB, provider and browser proof |
| Business-first priority drops later release safety | HARD tasks are deferred in order, not waived from cutover |

## 18. Exit criteria for the planning request

- Repository HEAD, branch and dirty tree are recorded.
- Current main and demo runtime paths are distinguished.
- Every AS-IS claim names source files/symbols or a verified command.
- Connector catalog and executable adapters are separated.
- Operational PostgreSQL and external PostgreSQL are separated.
- The exact 15 connector matrix and two accepted data kinds are locked.
- Asset eligibility is distinct from manifest change classification; metadata uncertainty, HITL
  evidence and publication prohibition are explicit.
- Ownership for L1-M01/M02/M03 and L5-M01/M02 is explicit.
- DEC-02, DEC-03, DEC-05, DEC-06 and DEC-09 are confirmed and recorded without editing contracts.
- CP03-v1 history is preserved and CP03-v2 has two independent end-to-end paths and a strict PASS rule.
- The synchronous M03 review branch, classification inventory and stop-on-mixed-provenance rule are explicit.
- The frontend stack and exactly two Layer 5 canonical module specs are locked.
- Tasks have owners, dependencies, inputs, outputs, acceptance, tests and rollback.
- Ten incremental checkpoints are defined.
- Migration is additive-first and preserves legacy rollback.
- No production code, migration, runtime config or frontend was changed by this planning work.
- LAYER1_IMPLEMENTED remains false; CP03-v1 remains historical and CP03-v2 remains NOT PASS until its
  evidence criteria are met.

## 19. Handoff checklist for the next implementation cycle

- [x] Project owner confirmed DEC-02, DEC-03, DEC-05, DEC-06 and DEC-09; the remaining decision-log
  items are resolved by governing scope or require normal contract review.
- [ ] Mixed transition commit 160b189 is provenance-reviewed and the workflow is preserved through
  an exact allowlist on `review/m03-sync-transition`; no broad staging and no automatic hunk split.
- [ ] The operational gap report is refreshed against that exact commit.
- [ ] The three canonical L1 specs are updated with the locked vocabulary and ownership.
- [ ] Create exactly `004-l5-m01-management-gateway` and `005-l5-m02-management-web-app`; no
  page/provider/endpoint/checkpoint spec is created.
- [ ] ConnectorDefinitionV1, source v2, asset eligibility and handoff contracts are reviewed first.
- [ ] Contract registry and compatibility tests are updated before domain/runtime code.
- [ ] Initial official catalog seeds all connectors as non-executable until conformance.
- [ ] After TRN-002 preservation, the first contract batch is CON-001/CON-002; frontend scaffolding
  and provider adapters do not start first.
- [ ] Every later batch names allowed files, requirement IDs, tests, evidence and rollback.
- [ ] No command runs real provider/database mutation without explicit environment authorization.

## Appendix A. Material read set

Project governance and architecture:

- README.md
- .specify/memory/constitution.md
- specs/README.md
- docs/architecture/boundaries.md
- docs/adr/ADR-architecture-reset-module-first.md
- docs/migration/legacy-inventory.md
- docs/migration/salvage-candidates.md
- docs/migration/after-state.md
- docs/migration/before-after-metrics.md
- docs/runbooks/local-development.md
- docs/version-matrix.md
- integration/layer1/layer1-operational-gap-report.md
- integration/layer1/contract-registry.md
- integration/layer1/checkpoints.md
- integration/layer1/traceability.md

Canonical specs/contracts:

- specs/001-l1-m01-source-registry/{spec,plan,tasks,data-model,research,quickstart,traceability}.md
- specs/002-l1-m02-connector-adapters/{spec,plan,tasks,data-model,research,quickstart,traceability}.md
- specs/003-l1-m03-validation-discovery/{spec,plan,tasks,data-model,research,quickstart,traceability}.md
- M01/M02/M03 contract README, JSON Schema, examples and management OpenAPI files

Runtime and business logic:

- src/data_platform/bootstrap.py
- src/data_platform/foundation/api/app.py
- src/data_platform/foundation/infrastructure/{db,queue}/*
- src/data_platform/foundation/workers/*
- src/data_platform/layer1/composition.py
- src/data_platform/layer1/contracts/v1/*
- src/data_platform/layer1/source_registry/{domain,application,infrastructure,api,workers,composition.py}
- src/data_platform/layer1/connector_adapters/{domain,application,contracts,infrastructure,composition.py}
- src/data_platform/layer1/validation_discovery/{domain,application,contracts,infrastructure,api,workers,composition.py}
- src/data_platform/demo/{management_console.py,runtime.py,seed_data.py}
- frontend/management-console/{index.html,styles.css,app.js}
- migrations/env.py, migrations/versions/f000_0001_foundation.py
- migrations/layer1/env.py and both Layer 1 revisions
- scripts/{dev.py,dev_local.py,demo_smoke.py,verify_m03_workflow.py,check_architecture.py,verify_contracts.py}
- tests and integration evidence referenced by the inventory

Thesis document tabs inspected:

- General plan
- Milestone 1: Layer 1 study
- Tổng quan bài toán
- Kiến trúc hệ thống
- Thứ tự build các phần
- Luồng hoạt động mô tả bằng ví dụ
- 3 nguồn data mẫu
- Mô tả nguồn tài liệu file PDF
- Tổng quan doanh nghiệp giả lập Quang Huy
- Thiết kế chi tiết Layer 1
- Quy trình phát triển layer 1
- Thiết kế chi tiết Layer 2
- Quy trình phát triển layer 2
- Mô tả chi tiết sự thay đổi lại cho source code
- Bổ sung các thay đổi cho hệ thống và layer 1

## Appendix B. Verification commands and results

| Command | Result |
| --- | --- |
| git status --short --branch; git rev-parse HEAD; git branch --show-current | main/origin/main at 160b189c…; only this master plan modified during the decision update |
| git show --stat/name-status 160b189; branch lookup | mixed 30-file transition commit, 2618 insertions/253 deletions; `review/m03-sync-transition` absent locally/remotely |
| git diff --check -- master plan | no whitespace errors; Windows LF-to-CRLF warning only |
| python scripts/check_architecture.py --json | PASS, zero violations |
| python scripts/verify_contracts.py --json | PASS, 31 schemas, 11 executable registry entries, runtime paths limited to foundation |
| python scripts/dev.py migration-check | PASS, heads f000_0001 and l1m03_0001 |
| ruff check . | PASS |
| ruff format --check . | FAIL: three pre-existing files would be reformatted |
| mypy | PASS, 412 source files |
| pytest --no-cov -m "not integration and not e2e" | PASS, 273 passed / 31 deselected |
| pytest --no-cov -m "integration and not e2e" | PASS, 29 passed / 275 deselected |
| pytest --no-cov -m e2e | PASS, 2 passed / 302 deselected; deterministic fake/business-logic journeys |
| focused demo/M03/PostgreSQL-adapter tests | PASS, 36 passed |

Test warnings:

- Starlette TestClient/httpx deprecation warnings.
- Pytest could not write its configured cache path under .tmp; test execution itself passed.
- No real provider, network-backed conformance, destructive database or production migration command
  was executed during this assessment.
