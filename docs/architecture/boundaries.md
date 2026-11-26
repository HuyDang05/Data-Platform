# Architecture boundaries

## Current state (2026-11-26)

The runtime is a modular monolith with these owners (see
[system-overview.md](system-overview.md) for the end-to-end flow):

- `shared`: stable value types, contracts and observability utilities;
- `foundation`: executable configuration, health, migration, audit and smoke diagnostics;
- `layer1`: implemented module slices with capability-gated composition; MongoDB Atlas and Google
  Drive (development/test, or explicit activation) are executable; CP03-v2 live acceptance is NOT PASS;
- `layer2`: eight business owners M01-M08 plus the shared `publication` package (object store,
  encryption, V3 publication port). Each owner has public contracts, domain, application,
  persistence, migrations and workers; `bootstrap.py` composes all of them in the development
  runtime, and `layer2/runtime_executors.py` adapts M01 step commands to each owner;
- `layer3`: four owners (curated store, vector index, knowledge graph, metadata/lineage catalog),
  each with its own schema or graph and public contracts; they pull published M08 manifests through
  Layer 2 public readers and are composed by `layer3/runtime.py`;
- `layer4`: eight governed-retrieval modules plus `layer4/wiring`, which composes them over Layer 3
  public read ports; business ingress is opt-in;
- `layer5`: browser-safe management gateway plus React/Vite application; no production frontend
  cutover has been approved. Frontend modules under `src/modules/<area>` must not import each other
  (ESLint `no-restricted-imports`); shared code lives in `src/shared`.

## Dependency rules

1. `shared` and `foundation` must not import any layer.
2. Layer domain packages must be framework-free.
3. API/workers call application use cases; infrastructure implements application ports.
4. Cross-layer communication may use only a versioned public contract.
5. Contracts must not import ORM/database implementations.
6. `bootstrap.py` may compose guarded Layer 1 read/run plumbing, but provider execution and frontend
   cutover remain fail-closed until approved Layer 1 checkpoints.
7. New code follows module slices, not historical feature-number slices.
8. A DRAFT contract is not executable, published or backward-compatibility baseline.
9. Layer 2 may import only `data_platform.layer1.contracts.*`; Layer 1 domain, application,
   repository, ORM, infrastructure and management-runtime imports are forbidden.
10. Layer 2 must not query Layer 1 tables or UI projections. Missing data is fixed and versioned at
    the Layer 1 owner; a cross-owner SQL join is not a compatibility adapter.
11. Layer 2 domain code must not depend on FastAPI, SQLAlchemy, Celery or provider SDKs.
12. A Layer 2 module may consume another Layer 2 module only through that module's `public`
    surface. Domain/ports/application must not reverse-depend on infrastructure, API, workers or
    composition.
13. `foundation` and `shared` remain independent of Layer 2. `bootstrap.py` mounts a Layer 2
    owner only through its capability gate and module composition.
14. Composition-level readers that span several owners (for example `layer2/quality_inputs.py`,
    the M08 input reader) live outside every module and use only the owners' public readers.

## Layer 2 ownership and order

The eight owners and dependency order are documented in
[`docs/integration/layer2/dependency-graph.md`](../integration/layer2/dependency-graph.md):
M01 → M02/M03 → M04 → M05 → M06 → M07 (documents) → M08. The shared Layer 2 contracts contain
only technical context, error and immutable reference conventions; business contracts remain
module-owned.

Outbound towards Layer 3 there are two boundaries: the M08 publication manifest (exact owner
references, which Layer 3 pulls) and the older shared V3 publication port
(`layer2/publication/ports/layer3_publication_v3.py`, `w4_*` catalog), which neither the thesis
workflow nor Layer 3 uses. Layer 3 owns its own catalog, search and vector schemas. Local filesystem
storage is development/checkpoint-only and rejected by the production profile.

## Layer 1 build order

For each approved module the order is:

```text
Contract → Domain → Application/Ports → Infrastructure/Adapters
         → API/Worker → Tests → Checkpoint evidence
```

The canonical modules are source registry, connector adapters, validation/discovery, management
gateway and management web application. Their generated artifacts and status are indexed by
[specs/README.md](../../specs/README.md).

Architecture rules are executable in `scripts/check_architecture.py` and
`tests/architecture/test_boundaries.py`.

## Wave 4 durability seam

`layer2/publication` is shared Layer 2 application/infrastructure, not a ninth business owner.
Business modules depend on injected ports/composition and do not call PostgreSQL or S3 directly.
V2 artifact contracts extend V1 additively. PostgreSQL owns safe catalog/outbox metadata; encrypted
content lives in an injected object store. Production-like composition rejects local storage,
in-memory M05 indexes and test consumers. Nothing reaches Layer 3 without the M08 gate: the M08
manifest is the only published view and Layer 3 consumes it by pulling. The production-like profile
for M06-M08 remains unverified.

## Layer 1 management release boundary

The browser talks only to the L5 management gateway. L5 owns browser-safe composition and
redaction; it does not call provider SDKs or persist Layer 1 state. Layer 1 owns connector runtime
selection, metadata discovery, durable runs/candidates/reviews/manifests/references and their
organization scope. Layer 2 receives `EventEnvelopeV1` containing `SourceManifestV1`,
`ConnectorReadReferenceV1` and reviewed `PublishedAssetV1` entries after explicit publication.
MongoDB documents and Google Drive bytes are read only through asset-read v1. Credentials resolve
inside provider infrastructure; raw records and bytes never enter the event or outbox.

The L5 handoff remains an optimized management projection. It is not an inter-layer contract and a
Layer 2 consumer must not deserialize it.
