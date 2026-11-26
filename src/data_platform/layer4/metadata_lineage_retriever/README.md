# L4-M06 Metadata & Lineage Retriever

> **Current state (2026-11-26).** Composed for real use by `layer4/wiring/` when `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` is set
> (the module-local composition root still defaults to disabled). Provides the snapshot authority and lineage over the L3-M04 catalog.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

Stateless, framework-free read boundary for exact snapshot authority, producer-filtered catalog metadata, typed lineage, claim-specific completeness, and response-time revalidation.

The module owns no database, migration, cache, API, worker, manifest, receipt, catalog, lineage, or policy truth. It consumes only versioned public contracts through ports. It never falls back to producer tables, repositories, raw sources, names, URLs, text, topology, or implicit latest values.

The initial composition is disabled. CURRENT requires completed-receipt attestation; PINNED requires historical authority; CATALOG requires filter pushdown; TRACE requires selector, typed-node/edge and locator proof; response release requires revalidation. Cursor and cache profiles remain disabled.

Diagnostics are limited to safe correlation, operation, allowed scope/reference, outcome, bounded counts, and duration. Content, queries, excerpts, tokens, secrets, PII, SQL, DSNs, and protected cross-tenant identifiers are forbidden.

## Rollout and rollback

`build_metadata_lineage_retriever()` disables authority, catalog, lineage, and revalidation independently. Enable a path only after its producer version passes the applicable D-01..D-10 unlock tests and real checkpoint evidence. Rollback disables that flag and preserves safe NOT_READY/FILTER_UNSUPPORTED behavior; no data migration rollback exists.

`data_platform.layer4.metadata_lineage` is a deprecated compatibility shim for old DRAFT L3 DTO callers. Remove it only after a caller inventory is empty and golden parity tests pass.
