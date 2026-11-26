# L4-M01 Unified Access

> **Current state (2026-11-26).** The runtime is wired and served at `/api/knowledge/v1` (and bridged by the Layer 5 gateway) when
> `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` is set; the wired composition reports its capabilities as
> available (checkpoint ref `CP03-LOCAL-REAL-LANE-2026-11-23`), so the "remain unavailable" paragraph below
> describes the unwired CP01 composition only.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

M01 owns the versioned knowledge-query ingress, governed orchestration lifecycle, public response,
safe error, audit metadata, cursor binding, and truthful capability projection.

It consumes identity, M08 policy, M04 snapshot authority, M02 planning, M03-M06 retrieval, M07
composition, audit, and quota only through public contracts or M01-owned ports. It owns no business
storage, migration, policy catalog, retrieval/ranking algorithm, evidence composition algorithm, or
cache.

The mandatory allowed-response order is identity → quota → PRE → heads → plan → retrieval → compose
→ POST → policy/head revalidation → audit acknowledgement → release. Denials perform no head or
retrieval call. REST is the only implemented transport; internal/MCP stay unavailable.

Runtime query ingress is disabled by default. Enabling it without explicit dependency wiring fails
startup. Capability availability additionally requires an accepted contract and checkpoint; code
presence alone never produces `AVAILABLE`.

## Evidence-backed readiness (2026-11-23)

CP00 contracts are `ACCEPTED_LOCAL`, and CP01 is a local fake-boundary candidate with 66 focused
tests passing. This permits local development only. `CURATED`, `VECTOR`, `GRAPH`, `LINEAGE`, and
`POLICY` remain unavailable because CP02 real producer/consumer evidence and CP06 operational and
performance evidence do not exist. Internal and MCP transports are not implemented.

The repository-wide release gate remains open: coverage is 80.48% against the configured 85%, and
global format/type checks contain failures outside M01. These facts do not invalidate the focused
M01 result, but they prevent a release-ready or complete claim.

Rollback keeps `enable_layer4_unified_access_runtime=false` and restarts the API composition. M01
owns no database, migration, retrieval index, business data, or cache, so rollback performs no data
mutation. Re-enable only after explicit dependency wiring and policy/head readiness revalidation.

Remaining owners are identity/security, L4-M08 policy, L4-M02 through M07 public producers,
L3-M01/L3-M04 real targets, audit/quota operations, and the CP06 workload approver.
