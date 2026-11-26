# L3-M03 — Knowledge Graph Store

> **Current state (2026-11-26).** Composed by `layer3/runtime.py` when enabled (Neo4j AuraDB); materializes ENTITY_RESOLUTION groups and serves
> Layer 4 graph questions in real development runs.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

L3-M03 owns the Neo4j graph projection, graph migration ledger, immutable page receipts,
manifest memberships and current-scope projection. It consumes exact routes and visibility
commands from L3-M04 and reads L2-M05/L2-M06 only through their versioned public readers.

The capability is disabled by default. Enabled without M04 reports `WAITING_FOR_L3_M04`;
missing connectivity reports `GRAPH_UNAVAILABLE`. Credentials are file-backed. One shared
driver is used per process and every operation owns a session. A bounded page and its receipt
commit atomically; M04 acknowledgment happens only after receipt/root readback.

Supported entities are Customer, Order, TicketComplaint and DocumentMention. Supported directed
relations are PLACED, RAISED_BY, CONCERNS_ORDER, MENTIONS, COREFERS_WITH and MENTIONS_POLICY.
Raw attributes, protected payload, PII and Neo4j internal IDs are never public graph content.

Reads expose only fixed parameterized NEIGHBORS and PATH families, with depth 1–3, limit 1–100,
tenant and snapshot predicates, deterministic ordering, signed cursors at the boundary and exact
CURRENT or PINNED visibility. M08 remains independent of graph availability.

Migrations live under `migrations/layer3/graph/`, are forward-only and idempotent, and never drop
real Aura data. CP05 remains BLOCKED until CP00–CP03 and real-target integration, security,
recovery and performance evidence pass on one immutable commit/environment.
