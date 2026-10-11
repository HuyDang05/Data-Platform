# Data Model — L1-M01 Source Registry

**Status**: Planning design; no migration has been created.  
**Physical schema**: `layer1_integration`  
**Ownership**: L1-M01 owns only the entities/tables in this document.

## Aggregate and value model

### LogicalSource aggregate

Fields: UUIDv7 `source_id`; `organization_id`; normalized `source_key`; Unicode `display_name`; `source_type`; derived `source_kind`; `technical_owner_id`; nullable `business_owner_id`; source lifecycle; nullable published-config pointer; monotonic `row_version`; created/updated/disabled/archived timestamps.

It owns identity, owner changes, source lifecycle, config-version numbering and the single-published pointer. It never owns health, validation/discovery runs, manifests or read references.

### SourceConfigVersion child entity

Fields: UUIDv7 ID; source/organization; sequential version number; config lifecycle; discriminated endpoint and scope; credential reference/type/revision snapshot; optional TLS profile ref; adapter pin; discovery-policy snapshot; canonical hash; change summary; creator and lifecycle timestamps; immutable M02/M03 fact identifiers used for publication.

Technical content is immutable on insert, including while DRAFT. Existing versions receive only legal lifecycle/timestamp transitions.

### Closed configuration value objects

- Endpoints: PostgreSQL, MongoDB (hosts XOR SRV), S3-compatible, Google Drive, REST/OpenAPI, MCP Server.
- Scopes: parallel six-type closed union; unknown/cross-type fields forbidden.
- Other values: SourceKey, DisplayName, OwnerRef, CredentialBindingSnapshot, TlsMode, PatternSet, ChangeSummary, DisableReason, ConfigVersionNumber, ETag, CanonicalRequestHash and ArchiveConfirmation.

Domain classes are framework-free. Pydantic DTOs map into them at the contract boundary; SQLAlchemy maps them at persistence.

## Owned tables

### `m01_sources`

| Field | Rule |
| --- | --- |
| `source_id` UUID PK | UUIDv7 |
| `organization_id` varchar(64) | mandatory partition key |
| `source_key` varchar(64) | normalized lowercase; permanent unique with organization |
| `display_name` varchar(120) | trimmed Unicode, 3–120 |
| `source_type` / `source_kind` | checked fixed mapping |
| owner IDs | technical required; business nullable until publish |
| `lifecycle` | DRAFT/ACTIVE/DISABLED/ARCHIVED |
| `published_config_version_id` | nullable self-owned config FK |
| `row_version` bigint | >0; increments once per aggregate mutation |
| timestamps | timezone-aware; archive never deletes |

Constraints/indexes: unique `(organization_id, source_key)`; cursor index `(organization_id, created_at, source_id)`; filter indexes for organization+type/lifecycle/owners; no uniqueness on endpoint.

### `m01_source_config_versions`

Stores organization/source IDs, version number, lifecycle, endpoint/scope JSONB objects, credential snapshot fields, optional TLS ref, adapter/discovery snapshots, canonical hash, change summary, creator and lifecycle timestamps/fact IDs.

Constraints: unique `(organization_id, source_id, version_no)`; partial unique one PUBLISHED per source; version ≥1; legal lifecycle enum; JSONB values are objects. No cross-module FK. Contract/domain validation owns detailed discriminated shape.

### `m01_command_receipts`

Stores organization, command kind, idempotency key, canonical request hash, sanitized response status/body or stable resource reference, result ETag, created/expiry timestamps. Unique `(organization_id, command_kind, idempotency_key)`. No raw request, authorization or secret. Minimum retention is 24 hours.

### `m01_source_audit_events`

Append-only fields: event ID, organization, nullable source for concealed denial, principal, action/result, before/after hashes, safe reason/error metadata, request/correlation IDs and occurred time. Snapshots are sanitized before hashing; repository exposes insert/query only.

### `m01_source_outbox_events`

Append-only event ID, organization/source/config refs, event type/version, sanitized payload, request/correlation/causation IDs, occurred time, delivery state, attempts, lease and next-attempt time. Business transaction inserts; dispatcher leases with `SKIP LOCKED`; consumers deduplicate by event ID.

### `m01_archive_confirmations`

Stores confirmation ID, organization/source, token digest only, expiry, issuer, consumed time/principal/receipt. Plaintext is returned once. Archive locks and consumes the row atomically; expired/used/mismatched confirmation cannot mutate source.

### `m01_source_health_projections`

Non-authoritative source/organization key, observed health, M03 projection revision, observed/received times. Updated only from a versioned M03 contract. It supports BR10 filtering but never changes source/config lifecycle or publish eligibility.

## Relationships

- LogicalSource 1 → many SourceConfigVersion; zero/one version is PUBLISHED.
- LogicalSource 1 → many audit/outbox/confirmation records.
- LogicalSource 0 → 1 health projection.
- CommandReceipt references a stable result but is not an aggregate child.
- External owner, credential, adapter, run, manifest and read-reference identifiers are opaque facts, never cross-module FKs.

## State transitions

### Source

`none → DRAFT`; `DRAFT → ACTIVE` first publish; `ACTIVE → ACTIVE` replacement publish; `ACTIVE → DISABLED`; `DISABLED → ACTIVE` after fresh gates; `DRAFT|DISABLED → ARCHIVED`; ARCHIVED terminal.

### Config

`none → DRAFT`; `DRAFT → VALIDATED` from exact-version M03 facts; `DRAFT|VALIDATED → REJECTED`; `VALIDATED → PUBLISHED`; existing `PUBLISHED → SUPERSEDED` only when replacement publishes. Terminal: REJECTED/SUPERSEDED. Content never transitions back or mutates.

## Transaction boundaries

### Register

External metadata facts are read before transaction. Transaction claims idempotency key, inserts source + v1 + audit + lifecycle event and stores replay result. Duplicate key or normalized source uniqueness is resolved by constraints; no partial commit.

### Create config / metadata-owner update

Lock source; compare ETag; recheck captured immutable facts; allocate next version or update logical metadata; increment `row_version`; insert audit/outbox/receipt together.

### Publish/reactivate

Lock source, target config and existing published config in deterministic order. Recheck authority, business owner, target lifecycle, exact M03 facts, enabled descriptor and candidate age ≤900s. Transition target/old/source pointer or reactivate current published config; append audit/outbox/receipt in one commit.

### Disable

Lock source; validate ACTIVE and reason; transition DISABLED; insert audit, receipt and revoke intent. Return 202/PENDING only after commit. No reference row is written.

### Archive

Lock source + confirmation; validate DRAFT/DISABLED, admin, source match, expiry and unused digest; consume token, transition ARCHIVED and append audit/outbox/receipt together.

## ETag and canonicalization

ETag is a strong quoted deterministic token of `(source_id,row_version)` and never contains sensitive values. `If-Match` is required for metadata/owner and config-base mutations; stale input returns current safe ETag without mutation. Canonical request hashing normalizes business fields, includes target/semantic precondition and excludes request/correlation IDs plus raw sensitive material.

## Migration plan

First explicit revision `l1m01_0001` creates M01 tables/constraints/indexes only under `layer1_integration`, with branch label `l1_m01`. Update Layer 1 metadata/runner and migration compatibility checks deliberately. Verify upgrade from empty and existing foundation baseline. Legacy pre-reset tables are not renamed/adopted. Production uses forward-compatible changes; downgrade is test-only and never destructive rollback guidance.
