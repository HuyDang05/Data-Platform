# L4-M04 Semantic / Vector Retriever

> **Current state (2026-11-26).** Composed for real use by `layer4/wiring/` when `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` is set
> (the module-local composition root still defaults to disabled). Active when the L3-M02 vector store and L2-M07 query preparation are available.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

L4-M04 is a stateless, DRAFT, capability-gated Layer 4 module. It executes an already planned and
authorized lexical, dense, or hybrid semantic retrieval. It does not plan queries, decide policy,
own a database, hydrate chunk text, or compose final assertions.

The public V1 request/result contracts are strict and pointer-only. Query preparation and vector
search are injected ports. M04 validates exact organization, policy, snapshot, projection, profile,
filter, rank, artifact, and evidence identity before returning a candidate. Hybrid retrieval calls
the independent lexical and dense paths, then applies candidate-level RRF once with `k=60`; M07 must
not fuse the lists again.

Runtime capability is disabled by default. It may be enabled only after all required public producer
contracts are accepted: M02 semantic aggregation, M08 PRE_RANK obligations, lexical and dense query
preparation, L3-M02 search, and L3-M04 CURRENT projection binding. Missing capability returns a safe
`NOT_READY` result and performs no preparation or search.

V1 never emits chunk text, snippets, page/line/span offsets, eligible counts, vectors, term weights,
or answer confidence. Errors and telemetry contain safe codes, modes, counts, checksums, and bounded
latency only. Explicit modes never silently degrade. Retries are finite, transient-only, and remain
inside the original deadline.

Rollback is disabling the M04 capability in composition. No migration, cache, durable state, worker,
or HTTP endpoint exists. Local fake-port evidence is a local candidate only; real L4-CP03 remains
BLOCKED until real query preparation, PostgreSQL/pgvector/HNSW, locked-corpus, policy, and snapshot
gates pass on one immutable commit.
