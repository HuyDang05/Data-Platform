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

## MongoDBCredentialInput and receipt (2026-10-20)

The wizard owns username/password only while the form is open and never writes them to browser
storage. `POST /api/management/v1/sources` carries the one-time input over the same-origin gateway.
Before source registration, the gateway exchanges it for a UUID `credential_ref_id` in the
server-managed encrypted vault. Source projections may expose only the opaque/masked reference.
If registration fails, the newly created credential is revoked. Vault records are organization
scoped, encrypted at rest and remain resolvable after server restart.

## Connector-aware Asset projection (2026-10-23)

`Asset` exposes stable identity, parent identity, connector/node kind, display metadata, technical
metadata, eligibility and reason, review state, fact origin, provenance, policy version, candidate
checksum/change type and timestamps. Drive assets form drive/root/folder/file trees; MongoDB assets
form database/collection/index trees. The browser never derives eligibility or allowed actions and
the projection has no provider content, document sample or credential field.
