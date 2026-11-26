# L4-M02 Retrieval Planner & Router

> **Current state (2026-11-26).** Composed for real use by `layer4/wiring/` when `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` is set
> (the module-local composition root still defaults to disabled). Fed by the deterministic question reader in `wiring/understanding.py`.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

L4-M02 owns deterministic planning only. Its public entry point is
`data_platform.layer4.build_retrieval_planner()` and its reviewed DTOs are under
`data_platform.layer4.retrieval_planner.public.v1`.

The module validates server-owned authorization and snapshot context, intersects client filters,
checks published capability/profile metadata, and returns either a finite retrieval DAG or a typed
non-plan. It never executes retrieval, opens a store, owns persistence, exposes HTTP, or starts a
worker.

Contracts and capabilities remain DRAFT. Text planning requires exact analyzer/model profile roots.
CURRENT graph planning is disabled unless composition explicitly confirms compatible M04-to-M03
token mapping. Missing producer capabilities yield typed decisions; they are never silently replaced
with weaker modes. PINNED bindings never fall back to CURRENT.
