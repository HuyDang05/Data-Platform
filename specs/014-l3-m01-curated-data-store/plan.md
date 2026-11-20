# Implementation Plan: L3-M01 — Curated Data Store

**Branch**: `014-l3-m01-curated-data-store` | **Date**: 2026-11-20 | **Spec**: [spec.md](spec.md)

## Summary

Implement one Layer 3 owning module, `curated_store`, that materializes only exact M04/M05/M06
outputs selected by an M08 published manifest and routed by L3-M04. The module uses immutable artifact
versions, stable business identities, manifest membership and an M04-authorized local current-head
projection. It exposes versioned Python ports for bounded idempotent writes and read-only Layer 4
queries; it does not expose a business HTTP API, own manifest receipts/current-head decisions, or
reuse the removed Raw Data & Object Store contracts.

The delivery is contract-first. Required additive Layer 2 consumer deltas and the L3-M04 visibility
handoff are locked before domain or persistence work. L3-M01 owns schema `layer3_curated`, its role and
its independent migration chain. Layer 4 reads safe views/ports; direct cross-schema reads and writes
are forbidden.

## Constitution check

### Pre-design gate

- [x] **One owning module and no feature-first package**: `data_platform.layer3.curated_store` owns
  the capability; L3-M04 remains owner of registry/receipt/current head.
- [x] **Versioned contract precedes implementation**: DRAFT V1 write/read/visibility schemas are in
  `contracts/`; M04/M05/M06/M08 deltas require producer-consumer compatibility tests before use.
- [x] **Domain remains framework-free**: identity, state, checksum and membership rules live in domain;
  database/validation/worker libraries stay in public/infrastructure/composition layers.
- [x] **Cross-module access uses public contracts only**: Layer 2 is read only through `*.public.*`;
  M01↔M04 and M01→L4 use public V1 ports. No ORM, repository or private DTO crosses boundaries.
- [x] **Data/migration ownership is explicit**: M01 alone writes `layer3_curated`; its migration version
  table and role are separate from Layer 2 and L3-M04 catalog migrations.
- [x] **Secrets, tenant scope, retries and audit are designed**: secret references only, organization on
  every key/request, bounded retry, deterministic idempotency, safe errors and correlation audit.
- [x] **Verification and evidence gates are defined**: contract/domain/architecture/security/integration,
  crash/replay, query-plan and CP03 evidence are mapped in [traceability.md](traceability.md).

**Gate result**: PASS. No constitutional exception or ADR override is required.

### Post-design gate

- [x] Data model separates stable identity, immutable version, membership and local current projection.
- [x] Contracts prevent M01 from selecting a head or accepting non-`COMPLETED` visibility activation.
- [x] Source-reference catalog ownership stays with L3-M04; M01 stores verified immutable pointers only.
- [x] Security design fails closed when classification/evidence/source binding is absent or mismatched.
- [x] Rollback is forward-corrective and never deletes published history or weakens contract validation.

**Post-design result**: PASS. Implementation may proceed only after CP00–CP02 prerequisites and the
contract checkpoint are evidenced; this plan does not claim L3-CP03 PASS.

## Technical context

**Runtime/dependencies**: Python 3.12.11; Pydantic 2.13.5 public contracts; SQLAlchemy 2.0.52 and
psycopg 3.3.5 adapters; Alembic 1.19.2 migrations; Celery 5.6.3/Redis composition supplied by the
Layer 3 runtime. No new library is required for M01 itself. External PostgreSQL server/version is
capability-probed at CP00 rather than assumed.

**Storage/migration namespace**: PostgreSQL schema `layer3_curated`; module-owned writer/migration and
read-only Layer 4 roles; independent `migrations/layer3/curated` lineage and version table
`layer3_curated.alembic_version_l3_m01`. M01 never writes `layer3_catalog`, Layer 2 schemas or another
Layer 3 store.

**External systems**: L2-M08 manifest is consumed indirectly through L3-M04 routing; exact M04 V2,
M05 V2 and M06 V1 public readers supply content. L3-M04 supplies verified reference bindings and
monotonic visibility commands. Layer 4 consumes `CuratedReadPortV1`. No source provider, object store,
graph or vector service is called by M01.

**Performance budgets**: page size 100–500; bounded memory; no per-item N+1; zero duplicate logical
effects on replay; 100% checksum/provenance coverage. CP03 records M01 contribution to the Layer 3 PoC
budgets of 21,170 Mongo references in 15 minutes and 1,390 file references in 10 minutes after readers
are ready. Metrics are measured, not pre-claimed.

**Compatibility strategy**: additive consumer IDs/fields within compatible owner contracts; breaking
shape or checksum semantics require a new contract major. Curated ports start as DRAFT V1 and promote
only after producer/consumer tests. Legacy `Layer3ArtifactPortV1/V2` and `Layer3PublicationV3` remain
untouched for compatibility but are forbidden from the new M01 composition.

**Resolved design decisions**: see [research.md](research.md). No planning unknown remains.

## Concrete structure

```text
src/data_platform/layer3/
├── __init__.py
├── curated_store/
│   ├── domain/
│   │   ├── artifacts.py
│   │   ├── fields.py
│   │   ├── identities.py
│   │   ├── membership.py
│   │   ├── integrity.py
│   │   └── errors.py
│   ├── application/
│   │   ├── commands/
│   │   │   ├── write_page.py
│   │   │   └── apply_visibility.py
│   │   ├── queries/
│   │   │   ├── read_entities.py
│   │   │   ├── read_records.py
│   │   │   ├── read_facts.py
│   │   │   └── read_documents.py
│   │   └── authorization.py
│   ├── ports/
│   │   ├── repositories.py
│   │   ├── reference_validation.py
│   │   └── audit.py
│   ├── infrastructure/
│   │   └── db/
│   │       ├── models.py
│   │       ├── repositories.py
│   │       └── projections.py
│   ├── public/
│   │   └── v1/
│   │       ├── write.py
│   │       ├── read.py
│   │       └── visibility.py
│   └── composition.py
├── materialization.py
└── composition.py

migrations/layer3/curated/
├── env.py
└── versions/
    ├── l3m01_0001_curated_core.py
    └── future forward-corrective revisions

tests/layer3/
├── unit/curated_store/
├── contract/curated_store/
├── integration/curated_store/
├── security/curated_store/
├── architecture/
├── performance/curated_store/
└── e2e/checkpoints/test_cp03_curated_store.py

integration/layer3/
├── contract-registry.md
├── checkpoints.md
└── evidence/CP03/

specs/014-l3-m01-curated-data-store/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── contracts/
├── quickstart.md
└── traceability.md
```

`layer3/materialization.py` and the top-level Layer 3 composition coordinate modules but own no
business state. L3-M01 code may import Layer 2 only from public packages and L3-M04 only from its
public package.

## Design artifacts

- [research.md](research.md): resolved decisions, evidence and rejected alternatives.
- [data-model.md](data-model.md): owned state, constraints, indexes and transitions.
- [contracts/README.md](contracts/README.md): maturity, ownership and compatibility rules.
- [curated-write-v1.schema.json](contracts/curated-write-v1.schema.json): bounded idempotent write.
- [curated-read-v1.schema.json](contracts/curated-read-v1.schema.json): authorized current/historical read.
- [curated-visibility-v1.schema.json](contracts/curated-visibility-v1.schema.json): M04-authorized local head projection.
- [quickstart.md](quickstart.md): reproducible CP03 validation flow.
- [traceability.md](traceability.md): requirement → source → test → evidence mapping.

## Delivery sequence

### 1. Contract and compatibility decision

1. Register DRAFT M01 V1 contracts and strict examples.
2. Complete producer/consumer tests for M08 manifest routing and exact M04/M05/M06 readers.
3. Add only the required Layer 3 consumer identities and classification/source-reference binding;
   keep prior consumers and checksum semantics unchanged.
4. Lock the L3-M04 visibility command and reference-validation receipt. CP01/CP02 must pass before M01
   is integrated with live composition.

### 2. Domain model and invariants

Implement framework-free values and policies for artifact identity, seven field states, stable entity
identity, immutable versions, membership, page roots, current visibility, error classification and
authorization decisions. Unit-test all forbidden transitions and canonicalization.

### 3. Application use cases and ports

Implement `WriteCuratedPage`, `ApplyCuratedVisibility`, `GetEntity`, `ListRecords`, `ListFacts`,
`ListDocumentElements`, `ListMembers` and `ListRelations`. Ports cover owned repositories, reference
validation, trusted authorization and audit. Application code accepts public DTOs and never imports
infrastructure.

### 4. Infrastructure and adapters

Create the independent curated migration chain, owned roles/grants, data models, bulk upsert/insert-only
repositories, safe views and cursor queries. Page write and local idempotency receipt commit in one M01
transaction. There is no cross-schema transaction or join.

### 5. Composition surface

Wire M01 into Layer 3 materialization after CP02. Composition reads exact owner pages, transforms only
shape (not content), resolves reference/classification bindings through public ports, writes M01 pages,
and returns counts/roots to L3-M04. Visibility activation occurs only after M04 has a `COMPLETED` receipt
and monotonic head. No M01 HTTP business route is added.

### 6. Tests and verification

Run unit, producer/consumer contract, architecture, migration, integration, security, crash/replay,
performance and E2E CP03 suites. Use deterministic Quang Huy fixtures first; capability-gated real
PostgreSQL evidence is recorded separately and never replaced by a fake claim.

### 7. Evidence and handoff

Record exact commit, environment versions, manifest IDs/checksums, commands, counts/roots, query plans,
latency/resource metrics, negative permissions and remaining external blockers under CP03. Update the
contract registry and as-built documentation only after tests pass.

## Risks and rollback

| Risk | Prevention/detection | Rollback/recovery |
| --- | --- | --- |
| Owner reader lacks L3 consumer or exact binding | Contract gate and producer/consumer fixtures block composition | Disable L3 capability; leave L2 publication independent; complete additive contract delta then resync |
| Classification missing for PII-bearing value | Required classification binding and negative tests | Reject page as integrity/policy failure; never default to public or silently redact value |
| Same identity/version has different checksum | Immutable unique key plus stored checksum comparison | Preserve original; mark non-retryable conflict; require corrected upstream version |
| Crash after page commit/before M04 checkpoint | Local page receipt and deterministic page root | M04 retries same page; M01 returns prior logical result; no delete/reset |
| M04 head changes during materialization | Monotonic visibility command with expected prior head/receipt | Older command is rejected/no-op; new head is replayed; reads fail closed on projection mismatch |
| Cross-module schema coupling | Architecture rule and grants deny direct access | Remove offending adapter before merge; no compatibility waiver |
| Migration/index harms existing state | Additive first migration, fresh-DB/rehearsal tests, bounded index creation | Forward corrective migration; never downgrade by deleting curated history |
| Query/throughput budget missed | Explain/measurement, bulk access and no-N+1 tests | Keep correctness gates, report quantitative blocker, tune index/page size in corrective revision |
| Legacy raw-store port accidentally reused | Forbidden-import architecture test and registry status | Remove composition binding; legacy port remains isolated until its owning deprecation plan |

Rollback disables M01 capability/composition and preserves all committed immutable rows for repair or
forward migration. Destructive schema/data reset is limited to explicitly guarded disposable test
environments and is not part of normal rollback.
