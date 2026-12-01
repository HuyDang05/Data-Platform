# ADR: Reset to a module-first, contract-first baseline

- Status: Accepted
- Date: 2026-10-10
- Decision scope: repository baseline before L1-M01, L1-M02 and L1-M03 specification waves

## Context

The feature-first F001-F009 sequence accumulated multiple ownership domains inside Layer 1,
then coupled Layer 2 to `ProcessingPlan` and internal feature contracts. Composition,
persistence, migrations, scripts and tests grew around that graph. The revised architecture
defines five logical layers, exactly three Layer 1 modules and exactly eight later Layer 2
modules, with all cross-layer communication through versioned public contracts.

## Decision

We keep only neutral foundation/shared capabilities, rebuild the composition and developer
tooling around them, remove old Layer 1/2 runtime from the active tree, and preserve history
through an annotated safety tag. Layer 1 is represented only by ownership/readme/package
markers and an empty versioned public-contract location. Its future contracts are DRAFT in
the integration registry and are not implemented, published or treated as a baseline.

The future specification unit is a module, not a vertical feature or provider. Work order is
L1-M01 Source Registry & Connection Configuration, L1-M02 Connector & Protocol Adapters,
then L1-M03 Connection Validation & Source Discovery, with explicitly reviewed contracts and
checkpoints between them.

## Consequences

- No old Layer 1 or Layer 2 API, worker, model, migration or contract remains executable.
- Existing databases are not automatically migrated or destroyed; old schemas require an
  explicit preservation decision outside this reset.
- Historical code must be consulted through the tag and salvage index, preventing accidental
  imports from a `legacy` package.
- The baseline can prove operational foundation behavior, but cannot claim any Layer 1
  business capability until that module has its own contract, implementation and tests.

