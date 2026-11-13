# Architecture boundaries

## Current transition state

The runtime is a modular monolith with three owners:

- `shared`: stable value types, contracts and observability utilities;
- `foundation`: executable configuration, health, migration, audit and smoke diagnostics;
- `layer1`: implemented module slices with capability-gated production composition; provider
  execution remains unavailable and CP03-v2 is NOT PASS;
- `layer5`: browser-safe management gateway plus React/Vite development application; no production
  frontend cutover has been approved.

Layer 2 now has an importable foundation skeleton, eight module ownership boundaries, versioned
technical contracts, an independent migration namespace and deterministic fixtures. It has no
business consumer, worker, API, persistence model or M01–M08 algorithm in the active runtime.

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
13. `foundation` and `shared` remain independent of Layer 2. Global bootstrap must not mount a
    Layer 2 consumer/worker before its integration gate is approved.

## Layer 2 ownership and order

The eight owners and dependency order are documented in
[`integration/layer2/dependency-graph.md`](../../integration/layer2/dependency-graph.md):
M01 → M02/M03 → M04 → M05/M06/M07 → M08. The shared Layer 2 contracts contain only technical
context, error and immutable reference conventions; business contracts remain module-owned.

`Layer3ArtifactPortV1` is the outbound development boundary for immutable artifacts. The local
filesystem adapter is checkpoint-only, replaceable and forbidden in the production profile. It
does not claim Layer 3 ownership or establish long-term catalog/search/vector schemas.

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
in-memory M05 indexes and test consumers. M01-M05 cannot cross the M08 final-publication gate;
handoffs remain `BLOCKED_INCOMPLETE_LAYER2` while the implemented M06-M08 runtime bindings and
final-publication evidence are not configured and verified.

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
