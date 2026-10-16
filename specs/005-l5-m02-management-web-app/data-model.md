# Browser Data Model: L5-M02

L5-M02 owns presentation state only. It persists no business entity.

## DashboardSummary

- `connector_count`, `available_connector_count`: non-negative integers from L5-M01.
- `source_summary`, `run_summary`, `asset_summary`, `approval_summary`: a summary object or an
  explicit `UNAVAILABLE` state; absence never means zero.
- `platform_health`: healthy/degraded/unavailable plus checks when supplied.
- `recent_activity`: ordered sanitized activity entries when supplied.
- Freshness is query metadata (`fresh`, `refreshing/stale`, `error-with-retained-data`).

## ConnectorDefinition

- Identity: `key`, English/Vietnamese name and provider.
- Classification: project scope, native category and runtime status.
- Capability: native capabilities, accepted data kinds and adapter availability.
- Policy: server-provided allowed actions and disabled reason.
- Help: configuration schema version, safe icon reference and documentation summary.

Invariants: keys are unique; catalog has exactly 15 entries; catalog-only entries never expose a
mutating action; create is enabled only when `CREATE_SOURCE` appears in `allowed_actions`.

## CatalogFilter

Optional arrays for category, scope, accepted kind, status and provider. An empty filter matches all.
Filtering never changes or reclassifies connector data.

## ManagementProblem

`title`, `detail`, `status`, `code`, optional `correlation_id`. Unknown network/parse failures map to
a generic Vietnamese explanation; raw response bodies are not rendered.

## NavigationDestination

`label`, optional route, icon identifier, enabled flag and disabled explanation. Only destinations
with implemented content have a route/action.

## Operational projections (2026-10-16)

`Asset` contains identity, source/config/run references, hierarchy, technical metadata, eligibility,
fact origin, provenance, last-observed time, evidence, warnings and change status. `Candidate` owns
an asset snapshot, diff, expected manifest version and publication gate. `PublicationReceipt`
references the immutable manifest and browser-safe `Handoff`; it contains no credential. `AuditEvent`
contains only actor, action, resource, timestamp, correlation, outcome and safe reason.
