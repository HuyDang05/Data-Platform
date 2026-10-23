# Implementation Plan: L1-M01 — Source Registry & Connection Configuration

**Branch**: `001-l1-m01-source-registry` | **Date**: 2026-10-11 | **Spec**: [spec.md](spec.md)

## Summary

Implement an explicit `source_registry` module inside the modular monolith. It owns framework-free source/config lifecycle rules, synchronous application use cases/ports, PostgreSQL persistence in the reserved Layer 1 chain, a FastAPI management adapter, immutable public contracts, append-only M01 audit, command receipts and transactional outbox. Provider I/O, secret resolution, validation/discovery execution and read-reference storage remain outside M01.

Implementation cannot start until Wave S2 reviews the DRAFT contract candidates in `contracts/`. This plan resolves internal choices but does not promote contracts to BASELINE.

## Constitution check

- [x] One owning `source_registry` module; no source-type feature packages
- [x] DRAFT OpenAPI/JSON Schemas and CP00 precede implementation
- [x] Domain imports standard library/shared kernel only
- [x] M02/M03 and directories are consumed only through public contracts/ports
- [x] M01 tables and module-prefixed Layer 1 revisions have explicit ownership
- [x] Organization/role mapping, credential references, idempotency and M01 audit/outbox are designed
- [x] Unit, contract, architecture, migration, integration and CP00/CP01 evidence gates are defined

Post-design check remains conformant. Contract convergence and CP01 composition gates are blocking, not waived. Broad environment/performance/security hardening remains deferred per the business-logic scope and receives no completion claim.

## Technical context

**Runtime/dependencies**: Python 3.12.11; FastAPI 0.141.1; Pydantic 2.13.5; SQLAlchemy 2.0.52; Alembic 1.19.2; psycopg 3.3.5; PostgreSQL 17.11; pytest 9.1.1; jsonschema 4.25.1. Add pinned `uuid6==2025.0.1` behind an injectable UUIDv7 generator. No M01 business worker is required.  
**Storage/migration namespace**: PostgreSQL schema `layer1_integration`; `alembic-layer1.ini`; M01 revision prefix/branch `l1m01_####` / `l1_m01`; proposed first head `l1m01_0001`.  
**External systems**: no CRUD provider I/O. Versioned ports read owner, credential, adapter and M03 publish facts. Revoke leaves by outbox; observed health enters a non-authoritative projection.  
**Performance budgets**: no new performance NFR in this scoped plan. Preserve page 50/default, 200/max and indexable cursor/filter paths; benchmark gate remains deferred.  
**Compatibility strategy**: `/api/v1` plus exact payload `schema_version: 1.0`; strict unknown fields; breaking payload/semantic changes require new version and explicit coexistence/migration.

## Resolved design decisions

1. Config content is immutable from creation; technical edits always create a new DRAFT.
2. Disable commits DISABLED + audit + receipt + revoke intent and returns `202`/`PENDING`; downstream REVOKED is a correlated M03 outcome.
3. DISABLED may reactivate with the current PUBLISHED config after fresh gates.
4. M01 owns archive-confirmation digest issuance/one-time consumption.
5. Observed-health filtering uses a non-authoritative event-fed projection.
6. Multiple DRAFT/VALIDATED candidates are allowed; source locking and a unique index preserve one PUBLISHED.
7. Strong ETag derives from source ID + `row_version`; every aggregate mutation increments once.
8. API ingress maps shared tenant/actor vocabulary to canonical M01 organization/principal + immutable roles.
9. M01 owns its audit ledger; foundation audit is not a BR12 substitute.

## Concrete structure

```text
src/data_platform/layer1/
├── source_registry/
│   ├── domain/
│   ├── application/{commands,queries,ports}/
│   ├── infrastructure/{db,outbox}/
│   └── api/
├── contracts/v1/
└── composition.py
migrations/layer1/versions/l1m01_0001_source_registry.py
tests/layer1/{unit,contract,integration,security,architecture,e2e}/
specs/001-l1-m01-source-registry/
integration/layer1/
```

Architecture checks must recognize nested module domains, forbid cross-module internals and replace the temporary empty-Layer-1 assertion only at the approved gate.

## Design artifacts

- [research.md](research.md): decisions and rejected alternatives
- [data-model.md](data-model.md): owned state, constraints and transactions
- [contracts/README.md](contracts/README.md): DRAFT contract index/ownership
- [contracts/openapi-management-v1.yaml](contracts/openapi-management-v1.yaml): management candidate
- JSON Schemas under `contracts/`: L1-C01/C02, lifecycle event, revoke intent/outcome and Problem Details
- [quickstart.md](quickstart.md): reproducible validation guide
- [traceability.md](traceability.md): requirement → design → test → evidence

## Delivery sequence

1. Wave S2 contract convergence and CP00.
2. Module/architecture/migration foundation.
3. Framework-free domain and six discriminated configs.
4. Application commands/queries/ports, idempotency and ETag.
5. SQL repositories/UoW, audit/outbox, health projection and archive confirmation.
6. Management API and strict contract mapping.
7. Tests and CP01 evidence.
8. Composition only after CP01 approval.

## Transaction and concurrency plan

- Register validates immutable external facts, then one transaction inserts receipt claim, source, config v1, audit, outbox and replay result.
- Existing-source mutations use organization-scoped lookup then `SELECT FOR UPDATE` on source; related rows lock in deterministic order; ETag/fact revisions are rechecked.
- Publish locks source, target and existing published config, re-evaluates all gates, then transitions target/old/source pointer with audit/outbox/receipt.
- Outbox dispatcher leases with `FOR UPDATE SKIP LOCKED`, publishes outside the business transaction and relies on `event_id` deduplication.
- No external call is made while a transaction/row lock is held.

## Verification strategy

- Unit/parameterized tests cover normalization, mapping, transitions, immutable config and six endpoint/scope unions.
- Contract tests validate schemas/OpenAPI examples, unknown field/version rejection and consumer fixtures.
- Architecture tests enforce nested-domain purity, ORM-free contracts and no M02/M03 internals.
- Fresh migration/integration tests cover constraints, idempotency, ETag, publish concurrency and audit/outbox atomicity.
- Security-focused tests cover organization isolation, roles, secret-in-config and sanitized outputs without claiming the deferred broad NFR pass.
- CP01 uses deterministic directory/descriptor/fact/token/revoke fakes with fixed clock/UUIDv7.

## Risks and rollback

- Contract ownership drift blocks implementation until registry and candidates agree.
- M01 revision prefix/table ownership prevents later modules changing M01 state in the shared physical schema.
- Disable returns 202/PENDING; failed audit/outbox rolls back instead of claiming success.
- Strict response consumers mean new fields require explicit schema version review, not assumed additive compatibility.
- Migrations are forward/repeatable and verified from empty; production rollback is application-compatible, never destructive downgrade.
- No performance/security completion claim is made until deferred NFR clarification.
- Layer 1 stays disconnected from bootstrap if CP01 fails; data remains for diagnosis.

## 2026-10-22 multi-connector delta

M01 continues to own source configuration and opaque credential references only. Google Drive uses
`shared_drive_id` plus bounded discovery scope and a `SERVICE_ACCOUNT` reference; credential JSON
is encrypted by the vault and excluded from endpoint/scope/projections. The change is additive in
versioned JSON storage, so no relational migration is introduced. Runtime availability remains an
M02/composition decision and must not be inferred from successful registration.
