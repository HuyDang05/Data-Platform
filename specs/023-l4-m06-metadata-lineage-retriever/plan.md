# Implementation Plan: L4-M06 - Metadata & Lineage Retriever

**Branch**: `023-l4-m06-metadata-lineage-retriever` | **Date**: 2026-11-22 | **Spec**: [spec.md](./spec.md)

**Acceptance checkpoints**: L4-CP00, L4-CP02, L4-CP05, L4-CP06. This plan defines the target and does not change their status.

## Summary

Build one stateless, framework-free `metadata_lineage_retriever` package that owns snapshot authority, authorized catalog retrieval, typed lineage retrieval, claim-specific completeness and response-time revalidation. M01 calls the authority boundary before planning and before release; M02 calls the execution boundary only for explicit planned steps; M07 consumes normalized evidence instructions. Four strict V1 schemas separate these call positions and prevent an M02 execution DTO from becoming authority.

Every operation validates the complete organization/principal/purpose/policy/filter context, exact manifest/receipt binding, typed reference identity and producer capability before reading. Producer gaps D-01..D-10 keep affected paths disabled: M06 returns closed NOT_READY/UNSUPPORTED/filter statuses and never substitutes internal SQL, an unversioned DTO, a broad read or guessed evidence.

## Constitution check

- [x] One owning module and no feature-first package: `layer4.metadata_lineage_retriever` owns the behavior; the existing thin `layer4.metadata_lineage` remains a temporary compatibility shim only.
- [x] Versioned contract precedes implementation: four Draft 2020-12 V1 schemas and validating examples are design inputs.
- [x] Domain remains framework-free: domain values and completeness rules import no database, transport or orchestration framework.
- [x] Cross-module access uses public contracts only: all M01/M02/M07/M08/L3-M04 interaction passes declared ports and versioned DTOs.
- [x] Data/migration ownership is explicit: M06 owns no persistence, table, schema or migration and cannot query producer storage directly.
- [x] Secrets, tenant scope, retries and audit are designed: full authorization and snapshot context is request-local; logs/metrics use safe codes; retries are bounded inside the inherited deadline.
- [x] Verification and evidence gates are defined: contract, security, architecture, integration, race and real-store gates map to CP00/CP02/CP05/CP06.

**Post-design re-check**: PASS. No constitution exception is requested. Runtime capability remains disabled until producer dependencies and real evidence pass.

## Technical context

**Runtime/dependencies**: Python 3.12.11; Pydantic 2.13.5; jsonschema 4.25.1; pytest 9.1.1; Ruff 0.16.6; mypy 2.3.1. No new runtime dependency is planned.

**Storage/migration namespace**: None. M06 is stateless and request-local; it owns neither cache nor migration. Producer stores remain owned by L3 modules.

**External systems**: M01 snapshot/policy binding, M02 planned step execution, M07 assertion support, M08 authorization/revalidation and L3-M04 public head/catalog/lineage/reference contracts. Adapters translate only public, versioned producer DTOs.

**Performance budgets**: one page per initial call; page/lineage limit <=100; depth and `max_edges` <=12; port timeout <=5000 ms; 1-3 total attempts (0-2 retries) and <=3 port calls inside the inherited deadline. Measure warm structured/lineage p50 and p95 against the proposed <=1 s p95; no claim until real CP06 evidence exists.

**Compatibility strategy**: V1 rejects unknown fields, enum values and major versions. Semantic changes require V2; optional additive diagnostics require old/new consumer tests. Continuation and cache reuse start disabled. The old thin module may delegate to M06 only after parity tests and is removed after all callers migrate.

## Architecture and responsibilities

The application layer exposes five use cases:

1. `ResolveCurrentSnapshot` obtains an exact serving-eligible CURRENT binding.
2. `VerifyPinnedSnapshot` verifies the exact historical manifest and checksum without CURRENT fallback.
3. `ReadAuthorizedCatalog` applies all policy filters before store read, count, limit or cursor creation.
4. `TraceTypedLineage` resolves exact typed references and normalizes verified nodes, edges, locators and gaps.
5. `RevalidateSnapshot` checks head, receipt, revocation and policy at response time and instructs the caller to release, deny or retry the whole request.

Ports are `CurrentHeadAuthorityPort`, `PinnedSnapshotAuthorityPort`, `ReceiptEligibilityPort`, `CatalogReadPort`, `LineageReadPort`, `TypedReferenceResolverPort` and `SnapshotRevalidationPort`. Their adapters may map producer statuses but may not broaden reads, infer omitted data, turn missing links into complete evidence or expose producer exception text.

The deterministic state machine is `RECEIVED -> VALIDATING_CONTEXT -> CHECKING_CAPABILITY -> MAPPING -> READING -> VALIDATING_PRODUCER -> CLASSIFYING/PROJECTING -> TERMINAL`. Any failed transition reaches one terminal result; no partial producer payload survives a denied or mismatched result.

## Concrete structure

```text
src/data_platform/layer4/
|-- metadata_lineage.py                    # temporary compatibility shim
`-- metadata_lineage_retriever/
    |-- __init__.py
    |-- README.md
    |-- composition.py                     # capability-disabled by default
    |-- domain/
    |   |-- errors.py
    |   |-- values.py
    |   |-- bindings.py
    |   |-- capabilities.py
    |   |-- references.py
    |   |-- catalog.py
    |   |-- lineage.py
    |   |-- completeness.py
    |   `-- execution.py
    |-- application/
    |   |-- ports.py
    |   |-- resolve_snapshot.py
    |   |-- read_catalog.py
    |   |-- trace_lineage.py
    |   `-- revalidate_snapshot.py
    |-- public/v1/
    |   |-- common.py
    |   |-- authority.py
    |   |-- execution.py
    |   |-- result.py
    |   `-- __init__.py
    `-- adapters/
        |-- m01_binding.py
        |-- m02_step.py
        |-- m08_context.py
        |-- l3_head.py
        |-- l3_catalog.py
        `-- l3_lineage.py

tests/layer4/
|-- unit/metadata_lineage_retriever/
|-- contract/metadata_lineage_retriever/
|-- security/metadata_lineage_retriever/
|-- architecture/metadata_lineage_retriever/
|-- integration/metadata_lineage_retriever/
`-- performance/metadata_lineage_retriever/

specs/023-l4-m06-metadata-lineage-retriever/
|-- spec.md
|-- plan.md
|-- research.md
|-- data-model.md
|-- contracts/
|-- quickstart.md
`-- traceability.md

integration/layer4/evidence/
|-- CP00/
|-- CP02/
|-- CP05/
`-- CP06/
```

## Key design decisions

- One owner serves two call positions with distinct authority and execution contracts.
- A verified binding includes tenant, scope, selector, manifest/checksum, COMPLETED receipt/checksum, eligibility, head token, projection versions and attestation reference.
- Producer capability and filter support are server-derived proofs; caller claims cannot enable a path.
- References are typed and versioned. Resolution never falls back to name matching or latest/current.
- Completeness is evaluated by claim profile. Verified nodes without required verified edges remain PARTIAL or MISSING.
- Locator fields carry `PRESENT`, `NOT_PROVIDED` or `NOT_APPLICABLE`; absence is never filled by inference.
- Catalog reads are metadata-only and fail before the read when any required filter lacks producer support.
- Cursor and cache reuse are disabled initially. Any future cursor must bind the full authorization, snapshot, selector and filter context.
- Safe terminal statuses normalize dependency behavior; logs and metrics identify operation, owner category and safe code without content.

## Design artifacts

- `research.md`: twelve decisions, rejected alternatives, baseline findings and resolved unknowns.
- `data-model.md`: request-local entities, invariants, completeness model and execution state machine.
- `contracts/`: four strict schemas, examples and the D-01..D-10 producer dependency ledger.
- `quickstart.md`: reproducible design validation and future focused test surface.
- `traceability.md`: requirement group -> design owner -> contract -> test -> checkpoint.

## Delivery sequence

1. Freeze and register the four V1 contracts; validate schemas, examples and compatibility behavior.
2. Implement immutable framework-free domain values, exact binding rules, typed references and claim completeness profiles.
3. Implement the five use cases and seven ports with deadline, call and retry budgets.
4. Add adapters only for public versioned producer contracts; keep unavailable capabilities disabled.
5. Wire a capability-disabled composition root and temporary shim with parity tests.
6. Add unit, contract, security, architecture and fake-adapter integration tests for all 19 acceptance scenarios.
7. Run real L3-M04/Postgres and cross-module CP02/CP05/CP06 tests, capture immutable evidence and only then enable each capability/version.

This order is Contract -> Domain -> Application/Ports -> Adapters -> Disabled composition -> Tests -> Real evidence. M06 has no API, worker or persistence layer of its own.

## Verification and evidence gates

- **CP00**: contract operation matrix, maturity, field/error/policy/capability ownership and unlock tests are reviewed; schema and compatibility suites pass.
- **CP02**: real M03 -> M06 -> M07 flow through M08 PRE/POST proves current/pinned, receipt, checksum, selector, omission, revoke and store behavior.
- **CP05**: structured/vector/graph compound evidence proves node and edge support independently and prevents unsupported assertions.
- **CP06**: real stores cover v1->v2, denied-first-page, catalog-only, gaps, dependency unavailable, mid-flight revoke/policy drift and measured p50/p95.

Evidence records include immutable commit SHA, environment/service versions, dataset identity, exact command, result, timestamp and checkpoint owner. Schema validation and fake adapters are useful pre-gates but never real checkpoint evidence.

## Risks and rollback

| Risk | Mitigation and test |
|---|---|
| Incomplete producer contracts create false authority. | Capability-disabled default; D-01..D-10 unlock ledger; fail before read. |
| Broad catalog read leaks metadata, counts or cursors. | Require pre-read filter proofs; denied-first-page and catalog-only security tests. |
| Producer ignores selector or traversal bounds. | Validate response against exact binding and local budgets; cross-version and cycle tests. |
| Missing edges are promoted to complete evidence. | Claim-specific required-link profiles; M07 instruction stays `DO_NOT_SUPPORT_ASSERTION` when required evidence is absent. |
| Policy or head changes mid-flight. | Mandatory response revalidation; required results are discarded and the whole request retries or denies. |
| Cursor replay crosses authorization context. | Initial cursor profile is DISABLED; future signed-context replay matrix is mandatory. |
| Dependency timeout amplifies retries. | Remaining-deadline propagation, <=5000 ms port timeout, <=3 attempts/calls and one page. |
| Compatibility shim drifts. | Golden parity tests, caller inventory and a dated removal gate after migration. |

Rollback is configuration-only: disable the affected producer capability/version and return closed NOT_READY/UNSUPPORTED results. Preserve evidence and public contracts for diagnosis. There is no database or migration rollback because M06 owns no persisted state.
