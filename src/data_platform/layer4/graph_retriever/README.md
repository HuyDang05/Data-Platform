# L4-M05 Knowledge Graph Retriever

> **Current state (2026-11-26).** Composed for real use by `layer4/wiring/` when `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` is set
> (the module-local composition root still defaults to disabled). Active when the L3-M03 graph store is available.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

M05 validates and executes exactly one bounded, already-authorized graph step. It owns request
coherence, pre-traversal capability gates, public L3-M03 request translation, atomic topology
admission, stored-edge direction preservation and graph evidence candidate mapping. It does not
plan queries, authorize principals, resolve names, query Neo4j directly, hydrate evidence or compose
final assertions.

The V1 DTOs are DRAFT. `build_graph_retriever()` is disabled by default and returns `NOT_READY`
without calling the graph port. Runtime availability requires explicit acceptance flags for the M02
tagged directive, M08 pre-traversal filter mapping and L3-M03 request-scoped graph contract, plus an
injected public graph port. Missing obligations, binding proof or cursor proof fail closed with zero
graph calls.

CURRENT requests require exact head/receipt/projection attestation. PINNED requests require an exact
manifest, explicit historical reason and permission and never fall forward. Stored source/target are
never rewritten: traversal orientation is a separate `FORWARD`/`REVERSE` value. Missing public edge
evidence remains `EDGE_POINTER_MISSING`; M05 never invents citations or relation confidence.

M05 is request-scoped and has no database, migration, HTTP route, worker, cache or background job.
Rollback consists of leaving the capability flags false. Local fake-port evidence is not real
Neo4j/L3-CP05 evidence and cannot advance CP04/CP05/CP06 by itself.
