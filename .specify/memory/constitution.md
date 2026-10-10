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

## Architecture Reset baseline

The executable baseline is foundation plus shared. Layer 1 is NOT_IMPLEMENTED and its proposed
contracts are DRAFT. Layer 2 is absent. New Layer 1 work MUST start from one of the reserved
module specs and may enter the composition root only after its checkpoint is approved.

## Governance

This constitution overrides generic SpecKit defaults. Exceptions require an ADR, named owner,
risk analysis, expiry/removal plan and explicit approval. Architecture and contract gates are
blocking.

**Version**: 2.0.0 | **Ratified**: 2026-10-10 | **Last Amended**: 2026-10-10
