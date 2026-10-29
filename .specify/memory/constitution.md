<!--
Sync Impact Report
- Version change: 2.0.0 -> 2.1.0
- Modified principles: none; Principles I-VI retain their existing meaning and requirements.
- Added sections:
  - Architecture baseline and Layer 2 preparation
  - Layer 2 module map and specification unit
  - Layer 1 to Layer 2 contract boundary
  - Business-logic-first delivery profile
  - Integration checkpoints
- Removed sections: Architecture Reset baseline (superseded by the verified post-Layer 1 baseline).
- Follow-up TODOs: none in this Constitution. Contract shapes, maturity, fixtures, and runtime
  wiring remain work for the Layer 1 to Layer 2 contract-bridge workflow.
-->

# Data Platform Constitution

## I. Module-first modular monolith

Every change MUST have one owning module and preserve a single deployable modular monolith.
A module owns its domain, application ports/use cases, adapters, public surfaces, tests and
evidence. Historical feature-number slices MUST NOT become architecture boundaries.

## II. Contract-first delivery

A public API, event or inter-module handoff MUST begin as a versioned, machine-verifiable
contract. DRAFT means non-executable and non-published. Breaking changes require a new version,
compatibility decision and migration plan.

## III. Dependency direction

Dependencies flow from API/workers to application to domain. Infrastructure implements ports.
Domain MUST remain framework-free. Modules may consume another module only through a versioned
public contract; ORM models, repositories and internal entities MUST NOT cross boundaries.

## IV. Data and migration ownership

Each module owns its state, schema and migration namespace. Only the owning module may write its
tables. A shared database instance does not permit cross-module joins or writes. Migration
changes MUST be forward, repeatable and explicitly verified on a fresh database.

## V. Secure and recoverable operation

Secrets are file/reference based and MUST NOT enter source, environment examples, logs, messages
or responses. Long-running work uses bounded retries, deadlines, idempotency and durable state.
Destructive environment or volume operations require explicit owner approval.

## VI. Evidence before claims

A checkpoint is complete only when contract, unit, architecture, security and relevant
integration gates pass and evidence is recorded. Skips, xfails, compatibility shims and
placeholder implementations MUST NOT be used to claim completion.

## Required module sequence

Implementation tasks MUST use this dependency order:

1. Contract and compatibility decision
2. Domain model and invariants
3. Application use cases and ports
4. Infrastructure and external adapters
5. API and/or worker surface
6. Unit, contract, integration, security and performance tests as applicable
7. Checkpoint evidence and traceability

## Architecture baseline and Layer 2 preparation

The executable baseline is foundation, shared, a capability-gated Layer 1 release candidate and
the Layer 5 management surfaces currently composed around it. Layer 1 provides source lifecycle,
MongoDB and Google Drive technical-metadata discovery, candidate/review/publication state and
Layer 2 handoff projections. MongoDB and Google Drive are the first two data paths for Layer 2.

Layer 1 live acceptance is not complete. Provider-controlled journeys, recovery evidence and
release approval MUST be reported with their actual checkpoint status. Local, deterministic or
synthetic evidence MUST NOT be represented as production acceptance, and this Constitution MUST
NOT be used to mark any checkpoint PASS.

Layer 2 has not been implemented in the active runtime. It MUST be created from the current
module-first design and public contracts; legacy Layer 2 source, bytecode or feature-number slices
MUST NOT be restored as implementation.

## Layer 2 module map and specification unit

Layer 2 contains exactly these eight owning modules:

1. L2-M01 - Processing Workflow Orchestrator
2. L2-M02 - Database, API & MCP Ingestion
3. L2-M03 - Document Content Extraction
4. L2-M04 - Data Cleaning & Normalization
5. L2-M05 - Entity Resolution & Record Linkage
6. L2-M06 - Semantic Enrichment & Relation Extraction
7. L2-M07 - Chunking & Embedding
8. L2-M08 - Quality Validation & Review Workflow

One `/speckit.specify` invocation MUST create or update the canonical specification for exactly
one owning module. A connector, provider, management screen, endpoint, worker, checkpoint or
deployment unit MUST NOT receive a separate feature specification. Such concerns belong in the
owning module's contracts, plan, tasks, adapters, tests or evidence.

## Layer 1 to Layer 2 contract boundary

Layer 2 MUST consume Layer 1 only through versioned public contracts and ports. Layer 2 MUST NOT
import Layer 1 domain objects, application internals, repositories, ORM models, infrastructure or
management runtime implementations. Layer 2 MUST NOT query or join Layer 1 tables directly.

When Layer 2 lacks required data or behavior, the owning Layer 1 contract MUST be amended or
versioned with producer/consumer compatibility evidence. A direct SQL join, duplicate private DTO,
unversioned projection or internal-import shortcut MUST NOT be used to bypass a contract gap.

## Business-logic-first delivery profile

The initial Layer 2 delivery profile MUST prioritize versioned contracts and examples, domain
states and invariants, application logic and ports, the minimum persistence required for durable
resume/review, and reproducible local end-to-end paths for MongoDB and Google Drive.

New Docker/Compose topology, deployment packaging, load/stress/chaos testing, full security
hardening and full observability/SLO work MAY be deferred to an explicitly owned hardening backlog.
Deferred work MUST retain an owner, acceptance gate and removal or completion condition, and MUST
NOT be used to claim production readiness.

Organization isolation, secret safety, fail-closed validation of reference/manifest/asset bindings
and idempotent replay MUST NOT be deferred. These invariants block implementation and checkpoint
completion whenever they are absent or unverified.

## Integration checkpoints

A checkpoint is an integration gate that verifies contracts, dependencies and an observable path
across module boundaries. It is not a module, feature, specification unit or ownership boundary.
Checkpoint evidence MUST identify the exact commit, environment, fixtures, commands, results and
remaining external acceptance. A checkpoint name MUST NOT be used to create a parallel feature
specification or to move responsibility out of the owning modules.

## Governance

This Constitution overrides generic SpecKit defaults. Exceptions require an ADR, named owner,
risk analysis, expiry/removal plan and explicit approval. Architecture and contract gates are
blocking.

Amendments MUST preserve ratification history, include a Sync Impact Report, update the amendment
date and increment the version using semantic versioning:

- MAJOR for backward-incompatible governance changes, principle removals or principle redefinition.
- MINOR for a new principle/section or materially expanded mandatory guidance.
- PATCH for non-semantic clarification, wording or typo correction.

Plans, specifications, tasks and implementation reviews MUST verify compliance with this
Constitution. An amendment changes governance only; it does not implement a module, promote a
contract, supply missing evidence or change checkpoint status by itself.

**Version**: 2.1.0 | **Ratified**: 2026-10-10 | **Last Amended**: 2026-10-25
