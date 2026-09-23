# Data Model — F007 Publish Metadata Catalog & Handoff

**Owner**: `data_platform.layer1` (module L1-M09)

**Operational schema**: `layer1_catalog`

**Migration namespace**: `public.alembic_version_layer1`, new head
`f007_0007_catalog_publication`, revises `f006_0006_hitl_review`

**External systems**: F006 verified annotations + publish_eligibility **read-only**;
canonical DataAsset/MetadataVersion read-only; ExternalCatalog adapter (fake P1);
Layer 2 consumes contracts only. F007 không ghi proposal/review decision, không invoke
MCP/REST nguồn, không thực thi ProcessingPlan.

## 1. Aggregate Overview

```text
Existing (consume, no rewrite):
  DataAsset + MetadataVersion
  VerifiedAnnotation + PublishEligibility + ReviewDecision
  Glossary/domain/sensitivity refs
  EvidenceReference (summary ids/versions only)
  Quality/profile summary when present
  Layer1Audit

M09 (own):
  PublicationPolicy (file snapshot)
  CatalogMappingPolicy (file snapshot)
  PublisherDirectory (file snapshot)
  Publication ── PublicationAttempt[]
             ── DesiredCatalogProjection (immutable per desired_catalog_version)
             ── CatalogReference? (after SUCCEEDED)
  ProcessingPlan (versioned; one READY per publication version)
  PublicationOutboxEvent
  ReconciliationReport (P1: ETag conflict only; engine P2)
```

## 2. PublicationPolicy

Versioned immutable JSON `publication-policy-f007-v1`.

```text
policy_version
allow_verified = true
allow_provisional = false          # P3
allow_stale_as_verified = false
require_approved_glossary = true
recheck_eligibility_before_write = true
max_attempts = platform default (reuse worker attempt counter; no new matrix)
etag_conflict_overwrite = false
bidirectional_fields = []          # empty P1
missing_runs_before_deprecate = 3  # P2 lifecycle
```

## 3. CatalogMappingPolicy

Versioned JSON `catalog-mapping-f007-v1`.

| Asset type | P1 supported | Catalog kind | Processor recommendation |
| --- | --- | --- | --- |
| TABLE / VIEW | yes | TABLE | STRUCTURED_EXTRACTION |
| DOCUMENT / PDF / FILE | no | — | DOCUMENT_EXTRACTION (P3) |
| REST_OPERATION | no | — | API_EXTRACTION (P3) |
| MCP_TOOL / MCP_RESOURCE | no | — | MCP_RETRIEVAL; no auto-invoke (P3) |

Unsupported → `CATALOG_MAPPING_UNSUPPORTED`.

Stable identity (not display name):

```text
catalog_fqn = tenant_id + "." + source_id + "." + schema_name + "." + object_name
```

Fingerprint algorithm id: `sha256-jcs-f007-v1` (SHA-256 of RFC 8785 canonical
projection JSON). Credential/sample fields MUST be excluded from projection before hash.

## 4. Publication

Một publication logic: `(tenant_id, asset_id, asset_version, desired_catalog_version,
idempotency_key)`.

| Field | Rule |
| --- | --- |
| `id` | UUID |
| `tenant_id` | Must match principal |
| `asset_id`, `asset_version` | Required; never latest |
| `desired_catalog_version` | Integer ≥ 1; bump when projection fingerprint changes |
| `mapping_version` | Pinned policy version |
| `projection_fingerprint` | sha256-jcs-f007-v1 |
| `status` | PENDING / PUBLISHING / SUCCEEDED / RETRYING / FAILED / CONFLICT / RECONCILIATION_REQUIRED |
| `attempt_count` | ≥ 0; never reset on retry |
| `catalog_ref`, `external_id`, `external_version`, `etag` | Null until SUCCEEDED |
| `processing_plan_id`, `processing_plan_version` | Set when plan READY |
| `error_code` | Redacted domain code |
| `correlation_id`, `idempotency_key` | Required |
| `expected_asset_version` | Optional optimistic guard |
| `actor_id` | Publisher |
| `created_at`, `updated_at` | UTC |

Replay cùng idempotency key → cùng `id`, không row logic mới.

**Transitions**

```text
(request valid) → PENDING
PENDING → PUBLISHING                 # worker claim
PUBLISHING → SUCCEEDED               # catalog confirmed + plan valid
PUBLISHING → RETRYING                # transient, budget remaining
PUBLISHING → FAILED                  # permanent or budget exhausted
PUBLISHING → CONFLICT                # ETag mismatch
PUBLISHING → RECONCILIATION_REQUIRED # ambiguous / mismatch
RETRYING → PUBLISHING
FAILED → PUBLISHING                  # manual retry if still eligible
SUCCEEDED ↛ PUBLISHING
```

Mọi transition audit. SUCCEEDED stores CatalogReference. Retry appends PublicationAttempt.

## 5. PublicationAttempt

Mỗi lần worker gọi catalog: attempt number, started_at, finished_at, result
(SUCCEEDED/RETRYING/FAILED/CONFLICT/AMBIGUOUS), adapter error_code, retryable bool.
Không xóa attempt cũ.

## 6. DesiredCatalogProjection

Immutable JSON document keyed by `(publication_id, desired_catalog_version)`.

Must include: tenant, asset_id/version, catalog_fqn, asset_type, technical schema/columns
when SQL, semantic (domain, glossary refs, description, confidence, method, trust_state),
governance (owner, steward, sensitivity, PII, lifecycle), quality summary if present,
evidence **references** (id+version), mapping_version, fingerprint.

MUST NOT include: passwords, tokens, keys, secret_ref usable as credential, record
samples, full PDF/evidence bodies.

## 7. CatalogReference

After SUCCEEDED: `external_id`, `catalog_kind` (TABLE), `catalog_fqn`, `external_version`,
`etag`, `published_at`. Unique `(tenant_id, catalog_fqn)` for logical entity. New asset
version updates same FQN when natural identity unchanged.

## 8. ProcessingPlan

Immutable per `(processing_plan_id, processing_plan_version)`.

| Field | Rule |
| --- | --- |
| `schema_version` | `1.0` |
| `tenant_id`, `asset_id`, `asset_version`, `asset_type` | Required |
| `trust_state` | VERIFIED on P1 happy path |
| `catalog_ref` | Required when READY |
| `source_id`, `source_type`, `raw_reference` | No credentials |
| `sensitivity`, `pii_summary`, `quality_gates` | From governed metadata |
| `recommended_processors` | Tuple of logical types |
| `evidence_refs` | id+version |
| `mapping_version`, `policy_version` | Pinned |
| `plan_fingerprint` | Hash of declarative body |
| `status` | DRAFT until catalog success; then READY |
| `correlation_id`, `created_at` | UTC |

Một READY plan hiện hành cho `(tenant_id, asset_id, asset_version, desired_catalog_version)`.
Plan invalid sau catalog success → publication không phát `layer1.asset.published`; status
cần xử lý (`PROCESSING_PLAN_INVALID`); catalog không recreate.

STALE/SUPERSEDED: P2 khi trust đổi; P1 model fields tồn tại.

## 9. PublicationOutboxEvent

| Field | Rule |
| --- | --- |
| `event_id` | UUID; dedupe key |
| `schema_version` | `7.0` for catalog events; published event also carries inner `schema_version` `1.0` |
| `event_type` | catalog.publication_succeeded / catalog.publication_failed / layer1.asset.published |
| `state` | PENDING / CLAIMED / SENT / FAILED / DEAD_LETTER |
| `payload` | Reference-only; see contracts |
| `publication_id`, `tenant_id`, `correlation_id` | Required |

`layer1.asset.published` chỉ insert khi publication SUCCEEDED và plan READY hợp lệ.

## 10. ReconciliationReport (P1 subset)

Created on CONFLICT: internal desired version, external version, etag_seen, etag_stored,
field_diff names, result `ETAG_CONFLICT`, timestamp, actor/system. No secret values.
Full drift engine P2.

## 11. PublisherDirectory

JSON `publishers-f007-v1`: actor_id, tenant, `scopes` includes `catalog:publish`,
active flag. Platform admin may retry FAILED.

## 12. Invariants

- Internal Layer 1 rows (asset, verified annotation) MUST remain if catalog fails.
- Duplicate worker delivery: same publication id / same catalog FQN / same READY plan /
  same effective published event_id.
- Two tenants with same object display name → different `catalog_fqn`.
- Domain MUST NOT import FastAPI, SQLAlchemy, HTTPX, Celery.
- Fake catalog and REST adapter implement the same port.
