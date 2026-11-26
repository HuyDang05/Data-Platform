# L4-M03 Structured Data Retriever

> **Current state (2026-11-26).** Composed for real use by `layer4/wiring/` when `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` is set
> (the module-local composition root still defaults to disabled). Reads the L3-M01 curated store.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

M03 owns stateless, bounded execution of one planned structured retrieval step and lossless mapping
to Layer 4 evidence hits. It does not own HTTP routes, workers, persistence, migrations, retries,
authorization policy, snapshot resolution, or answer generation.

The V1 contracts are **DRAFT**. Runtime capability is disabled by default. Composition requires
explicit acceptance of all three producer gates: M02 tagged directive/full projection binding, M08
lossless obligations, and L3-M01 pre-limit filtering plus binding echoes. A missing gate returns a
safe dependency-not-ready result with zero reads.

Execution is one call and one page, maximum 100 hits. Context and capability failures are zero-call;
the response envelope and every item are validated atomically. Cursor use is disabled. Required
steps return a typed error; optional steps return a warning. Operators roll back by disabling any
producer acceptance flag; there is no M03 data to migrate or recover.

Current blockers are recorded in
`specs/020-l4-m03-structured-data-retriever/contracts/producer-dependencies.md`.
