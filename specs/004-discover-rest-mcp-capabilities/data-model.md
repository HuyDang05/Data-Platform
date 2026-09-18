# Data Model — F003 REST API and MCP Capability Discovery

**Owner**: `data_platform.layer1`

**Operational schema**: `layer1_catalog`

**Migration namespace**: `public.alembic_version_layer1`, new head
`f003_0003_rest_mcp_capabilities`, revises F002 head

**External sources**: OpenAPI documents are read as metadata; MCP servers are initialized and
listed only. No REST business operation, MCP resource read or MCP tool invocation is part of
the model.

## 1. Aggregate Overview

```text
RegisteredSource
├── SourceConfiguration
│   ├── PostgreSQL
│   ├── PDF collection
│   ├── OpenAPI
│   └── MCP remote | trusted stdio
├── DiscoveryScope
│   ├── relational
│   ├── file path
│   ├── API operation
│   └── MCP capability
├── OperationRequest ──> OperationRun ──> DiscoveryResult
└── DataAsset
    ├── MetadataVersion ──> MetadataChange[]
    └── AssetIssue
```

F003 does not add a source registry, protocol catalog, run table or metadata-version table.
Existing polymorphic Layer 1 rows remain the source of truth. The migration expands closed
discriminators/checks and adds generic fields required by all capability types.

## 2. RegisteredSource — Shared Extension

Existing identity, lifecycle, health, version pointers and tenant constraints remain unchanged.

| Field | F003 rule |
| --- | --- |
| `source_type` | Add `REST_API`, `MCP` to `POSTGRESQL`, `PDF_COLLECTION` |
| `logical_endpoint_fingerprint` | Hash of canonical non-secret document/server location |
| `current_configuration_version` | Immutable current configuration pointer |
| `current_scope_version` | Immutable current scope pointer |
| `latest_connection_run_id` | Last effective current-config metadata-access test |
| `latest_discovery_run_id` | Last complete published discovery only |

Logical uniqueness remains `(tenant_id, source_type, logical_endpoint_fingerprint)`. REST and
MCP sources with the same hostname are not duplicates because source type and canonical
location/profile input differ.

## 3. SourceConfiguration — New Closed Branches

Common fields remain:

| Field | Type | Rule |
| --- | --- | --- |
| `id` | UUID | Immutable configuration row |
| `tenant_id`, `source_id` | scoped references | Same RegisteredSource |
| `version_number` | positive integer | Sequential, immutable |
| `configuration_kind` | enum | Existing values plus F003 branches |
| `credential_ref` | string/null | Opaque reference; null means anonymous |
| `endpoint_fingerprint` | SHA-256 | Canonical non-secret location |
| `configuration_payload` | closed JSON | Branch-specific values |
| `created_by`, `created_at` | actor/time | Provenance |

### 3.1 OpenAPIConfiguration

```text
configuration_kind = OPENAPI
profile = "3.1.1"
document_reference:
  reference_kind = MANAGED_OBJECT | HTTPS
  reference = opaque managed reference or approved HTTPS URI
service_base_url_override? = approved non-secret URL
credential_ref? = opaque SecretProvider reference
external_reference_policy:
  allowed_origins[]
  allow_relative = true
budgets:
  max_document_bytes = 5 MiB default
  max_total_bytes = 25 MiB default
  max_documents = 20 default
  max_reference_depth = 32 default
```

Validation:

- `HTTPS` reference uses HTTPS and contains no user-info or fragment.
- Managed reference is an opaque identifier, not raw document bytes or filesystem command.
- Allowed origins are canonical origins; no credential/query is persisted in identity.
- Profile is exactly `3.1.1` for F003.
- Budget values are positive and have project-defined upper bounds.

Endpoint fingerprint canonical input:

```text
["REST_API", "OPENAPI", profile, canonical_document_reference,
 optional_canonical_base_override]
```

Credential rotation creates a new configuration version even though the logical endpoint
fingerprint may remain stable.

### 3.2 McpConfiguration

```text
configuration_kind = MCP_STREAMABLE_HTTP | MCP_TRUSTED_STDIO
protocol_profile = "2025-11-25"
transport:
  STREAMABLE_HTTP:
    endpoint = approved HTTPS URI
    credential_ref? = opaque SecretProvider reference
  TRUSTED_STDIO:
    server_definition_ref = opaque allowlisted platform reference
capability_limits:
  max_pages = 100 default
  max_items = 10000 default
  max_response_bytes = 5 MiB default
policy_version = non-empty version identifier
```

Validation:

- Streamable HTTP endpoint contains no user-info or fragment.
- Trusted stdio accepts no executable path, shell command or arbitrary argv from the API.
- `server_definition_ref` resolves through platform-owned configuration at execution time.
- Protocol profile is exactly `2025-11-25` for F003.
- Limits are finite positive values.

Endpoint fingerprint canonical input:

```text
remote: ["MCP", "STREAMABLE_HTTP", canonical_endpoint, protocol_profile]
local:  ["MCP", "TRUSTED_STDIO", server_definition_ref, protocol_profile]
```

## 4. DiscoveryScope — New Closed Branches

Existing version, fingerprint, provenance and source ownership rules remain.

### 4.1 ApiOperationScope

```text
scope_kind = API_OPERATION
rules[]:
  effect = ALLOW | DENY
  path_pattern? = bounded glob
  methods[]? = unique uppercase HTTP methods
  tags[]? = unique exact tags
```

At least one ALLOW rule is required. A rule must populate at least one selector. Every
populated selector must match an operation for the rule to match. Any matching DENY wins.
Scope evaluation happens before canonical asset creation; excluded operations are counted but
not called or activated.

Fingerprint input is canonical sorted rules with normalized methods and deterministic arrays.

### 4.2 McpCapabilityScope

```text
scope_kind = MCP_CAPABILITY
rules[]:
  effect = ALLOW | DENY
  capability_kinds[] = RESOURCE | RESOURCE_TEMPLATE | TOOL
  identity_pattern? = bounded exact/glob pattern
```

At least one ALLOW rule is required. Deny wins. Tool allowlisting for catalog scope is distinct
from execution policy eligibility: being in discovery scope never permits invocation.

## 5. OperationRun — Shared State Extension

Existing tenant/source/config/scope/idempotency/deadline/attempt/correlation fields remain.
State enum expands to:

```text
QUEUED
STARTING
RUNNING
SUCCEEDED
PARTIAL_SUCCESS
FAILED
CANCEL_REQUESTED
CANCELLED
TIMED_OUT
```

Valid transition graph:

```text
QUEUED → STARTING → RUNNING → SUCCEEDED
   │         │          ├──→ PARTIAL_SUCCESS
   │         │          ├──→ FAILED
   │         │          ├──→ TIMED_OUT
   │         │          └──→ CANCEL_REQUESTED → CANCELLED
   │         └──────────────→ FAILED | TIMED_OUT | CANCEL_REQUESTED
   └────────────────────────→ CANCEL_REQUESTED
```

All terminal states are immutable. A callback after cancel/timeout fails compare-and-set and
cannot publish. Existing F001/F002 execution may continue using direct `QUEUED → RUNNING` as a
backward-compatible transition alias.

### 5.1 Discovery Result Envelope

Common result fields:

| Field | Meaning |
| --- | --- |
| `result_type` | `REST_DISCOVERY` or `MCP_DISCOVERY` |
| `complete` | Whether effective scope was fully/integrally observed |
| `examined_count` | Unique operations/capabilities examined |
| `included_count`, `excluded_count` | Scope outcomes |
| `added_count`, `unchanged_count`, `changed_count` | Version outcomes |
| `reactivated_count`, `missing_count`, `deprecated_count` | Lifecycle outcomes |
| `warning_count`, `invalid_count` | Issue overlays |
| `profile` | Effective OpenAPI/MCP profile |
| `raw_snapshot_ref` | Safe evidence reference |

REST extension:

- document checksum/reference;
- service title/version;
- operation count;
- duplicate-operationId/reference issue counts.

MCP extension:

- server identity/info and advertised capability summary;
- resource/template/tool counts;
- pages processed by capability kind;
- tool risk/policy counts.

`SUCCEEDED` requires `complete=true` and successful atomic publication.
`PARTIAL_SUCCESS` requires `complete=false`; its counts/issues are observable, but it has no
current-snapshot promotion.

## 6. Adapter Observation Values

Observations are provider/protocol DTOs, not public catalog entities and need not be retained
after publication.

### 6.1 ApiServiceObservation

Fields:

- profile, title, description and API version;
- server declarations, tags and security scheme declarations without secret values;
- document reference/checksum, observed time and adapter profile/version;
- operation observations and reference-resolution issues;
- explicit completeness.

### 6.2 ApiOperationObservation

Fields:

- source document location;
- uppercase method and normalized path;
- optional `operationId`, summary, description, tags and deprecated flag;
- parameter, request, response, security and callback/webhook metadata;
- resolved schema/reference graph nodes;
- operation-specific issues.

### 6.3 McpServerObservation

Fields:

- negotiated profile and transport;
- server identity/info and advertised capabilities;
- observed time and adapter profile/version;
- paged resource/template/tool observations;
- processed cursors/counts and explicit completeness.

### 6.4 McpCapabilityObservation

Closed variants:

- resource: URI, name/title, description, MIME, annotations;
- resource template: URI template plus same applicable metadata;
- tool: canonical name, title/description, input/output schema, annotations, risk/policy result.

Description, schema, annotations and server instructions remain untrusted data. No observation
contains resource content or invocation output.

## 7. External Identity and Stable Asset ID

Existing relational/file identities remain byte-for-byte.

### 7.1 ApiOperationIdentity

```text
identity_kind = API_OPERATION
method = uppercase normalized HTTP method
path = normalized OpenAPI path template
```

Stable UUID input:

```text
[tenant_id, source_id, "API_OPERATION", method, path]
```

Path keeps case, percent encoding, repeated/trailing slashes and template variable names.
A separate collision key replaces each template variable with `{}`; two path definitions with
the same collision key, such as `/users/{id}` and `/users/{name}`, make the document
non-promotable. `operationId`, server URL, summary and description are not identity fields.

### 7.2 McpResourceIdentity

```text
identity_kind = MCP_RESOURCE
resource_kind = RESOURCE | TEMPLATE
uri = exact canonical resource URI or URI template
```

Stable UUID input:

```text
[tenant_id, source_id, "MCP_RESOURCE", resource_kind, uri]
```

### 7.3 McpToolIdentity

```text
identity_kind = MCP_TOOL
canonical_name = trimmed protocol tool name
```

Stable UUID input:

```text
[tenant_id, source_id, "MCP_TOOL", canonical_name]
```

Duplicate identity in one observation set is an integrity issue and cannot silently overwrite.

## 8. DataAsset — Shared Current Projection

Existing fields/FKs remain. Extensions:

| Field | Type | Rule |
| --- | --- | --- |
| `asset_type` | enum | Add `API_OPERATION`, `MCP_RESOURCE`, `MCP_TOOL` |
| `external_identity` | closed JSON union | Add identities from section 7 |
| `observation_status` | enum | Existing `ACTIVE`, `NOT_OBSERVED`; add `DEPRECATED` |
| `consecutive_missing_count` | non-negative integer | Increment only on complete snapshots |
| `current_tool_risk` | enum/null | Populated only for MCP tool |
| `current_execution_policy` | enum/null | Populated only for MCP tool |
| `current_metadata_version_id` | scoped UUID | Existing current immutable version |
| `last_observed_*` | run/time | Only complete observation updates |
| `observation_status_*` | run/time | Last lifecycle transition |

Public v3 maps internal `NOT_OBSERVED` to business lifecycle `MISSING`. v1/v2 projections retain
their original vocabulary.

Conditional invariants:

- only `MCP_TOOL` may have tool risk/policy;
- `MCP_TOOL` must have both current fields;
- active observation resets missing count to zero;
- incomplete run never changes asset current fields.

## 9. Canonical Metadata Documents

All documents include:

- `metadata_kind`, closed identity and display/native name;
- source-specific metadata version;
- `observed_profile`;
- `raw_metadata_ref`, document/server snapshot reference and mapping provenance;
- adapter name/version;
- no run timestamp in fingerprint core.

### 9.1 CanonicalApiOperationMetadata

```text
metadata_kind = API_OPERATION
identity
operation_id?
summary?
description?
tags[]
deprecated
parameters[]:
  name, location, required, schema, style?, explode?, description?
request_bodies[]:
  required, content_type, schema
responses[]:
  status, description?, content[] {content_type, schema}
security_requirements[]:
  scheme_name, scopes[]
callbacks[]
webhooks[]
service:
  title, api_version, selected_server?, declared_servers[]
specification:
  profile, checksum, raw_reference
provenance:
  document_uri, json_pointer, resolved_reference_nodes[]
```

No example/default is persisted when it may contain business/sensitive values. Security scheme
names/types may be retained; credential values never are.

### 9.2 CanonicalMcpResourceMetadata

```text
metadata_kind = MCP_RESOURCE
identity
resource_kind = RESOURCE | TEMPLATE
name?
title?
description?
mime_type?
annotations?
server:
  identity/info, transport, protocol_profile
provenance:
  raw_snapshot_ref, list_method, page/item position
```

No resource content or expanded template URI is present.

### 9.3 CanonicalMcpToolMetadata

```text
metadata_kind = MCP_TOOL
identity
title?
description?
input_schema
output_schema?
annotations?
risk_classification
execution_policy
policy_version
policy_reasons[]
server:
  identity/info, transport, protocol_profile
provenance:
  raw_snapshot_ref, list_method, page/item position
```

No invocation arguments/result or approval decision is present.

## 10. Tool Risk and Policy Values

```text
ToolRiskClassification =
  READ_ONLY_CANDIDATE | SIDE_EFFECTING | UNKNOWN

ToolExecutionPolicy =
  DENY_AUTO_INVOKE | READ_ONLY_ALLOWED | HUMAN_APPROVAL_REQUIRED
```

Policy decision input:

- validated `readOnlyHint` and `destructiveHint` when provided;
- annotation/schema consistency status;
- source tool allowlist result;
- versioned internal policy result.

Required outcomes:

| Input evidence | Risk | Policy |
| --- | --- | --- |
| destructive or explicitly non-read-only | `SIDE_EFFECTING` | `HUMAN_APPROVAL_REQUIRED` or stronger deny |
| missing, malformed or conflicting safety evidence | `UNKNOWN` | `DENY_AUTO_INVOKE` |
| read-only + non-destructive + schema valid + internal allow | `READ_ONLY_CANDIDATE` | `READ_ONLY_ALLOWED` |

Name and description are never policy evidence.

## 11. Fingerprint Cores

F003 canonical JSON uses UTF-8 RFC 8785/JCS serialization through the pinned implementation.
Unordered semantic sets are sorted/deduplicated before JCS; ordered schema arrays remain
ordered. The fingerprint algorithm identifier is `sha256-jcs-f003-v1`. Existing F001/F002
serialization and fingerprints are not migrated or recomputed.

### REST fingerprint includes

- method/path-associated contract metadata;
- operation alias, deprecated state, tags;
- parameter/request/response schemas;
- security requirements;
- inert callback/webhook declarations.

It excludes service observation time, run ID, raw document URI and adapter retrieval timings.

### MCP resource fingerprint includes

- resource kind, title/name/description, MIME and annotations;
- profile-relevant source metadata.

It excludes page cursor, item ordinal, run/time and raw snapshot reference.

### MCP tool fingerprint includes

- title/description, input/output schemas and annotations;
- risk classification, execution policy and policy version.

It excludes list position, cursor, run/time and raw snapshot reference.

## 12. MetadataVersion and Structured Change

Existing immutable version row and predecessor link remain.

F003 versions record `fingerprint_algorithm=sha256-jcs-f003-v1`; legacy versions retain their
existing implicit algorithm through the original contract projection.

Top-level categories:

```text
ADDED
REMOVED
TYPE_CHANGED
SCHEMA_CHANGED
SECURITY_CHANGED
POLICY_CHANGED
METADATA_CHANGED
```

Each item has `category`, `subject`, `before`, `after`. Examples:

- `parameter:customer_id/schema` → `SCHEMA_CHANGED`;
- `responses:200/application-json` → `SCHEMA_CHANGED`;
- `security_requirements` → `SECURITY_CHANGED`;
- `deprecated` → `METADATA_CHANGED`;
- `tool.input_schema` → `SCHEMA_CHANGED`;
- `tool.execution_policy` → `POLICY_CHANGED`;
- `resource.mime_type` → `METADATA_CHANGED`.

Initial version may carry an `ADDED` summary. Missing lifecycle transition is recorded as
`REMOVED` change evidence but does not fabricate a new metadata version unless the current
shared publication contract requires a lifecycle event record.

## 13. AssetIssue — Generic Extension

Existing table remains. Add/generalize:

| Field | Rule |
| --- | --- |
| `subject_kind` | `DOCUMENT`, `API_OPERATION`, `MCP_RESOURCE`, `MCP_TEMPLATE`, `MCP_TOOL`, `RUN` |
| `subject_reference` | Safe bounded identity/location, no credential/query secret |
| `subject_fingerprint` | SHA-256 for dedupe/index |
| `document_location` | Optional JSON Pointer/URI fragment safe location |
| `code`, `severity`, `safe_message`, `retryable` | Existing issue behavior |
| `run_id`, optional `asset_id/version_id` | Existing scoped provenance |

Legacy `canonical_path` remains for v2 PDF projection and is backfilled/projected from generic
subject fields where applicable.

New issue codes include:

- `DUPLICATE_OPERATION_ID`, `DUPLICATE_CAPABILITY_IDENTITY`;
- `OPENAPI_REFERENCE_UNRESOLVED`, `OPENAPI_REFERENCE_BLOCKED`,
  `OPENAPI_REFERENCE_CIRCULAR`, `OPENAPI_REFERENCE_BUDGET_EXCEEDED`;
- `MCP_CAPABILITY_INVALID`, `MCP_LIST_INCOMPLETE`;
- `TOOL_SAFETY_UNKNOWN`, `TOOL_SAFETY_CONFLICT`.

Unique identity becomes `(tenant_id, run_id, subject_fingerprint, code, document_location)`.

## 14. CompleteDiscoverySnapshot — Generic Application Value

```text
source_type
configuration_version
scope_version
profile
candidates[]
issues[]
present_identity_fingerprints
inconclusive_identity_fingerprints
counters
raw_snapshot_ref
completed_at
```

Constructor invariants:

- source/config/scope/profile match the claimed run;
- candidate IDs/identities are unique;
- issues are unique;
- every candidate belongs to run tenant/source;
- incomplete adapter scan cannot construct this value;
- every present identity omitted from candidates is explicitly inconclusive.
- a relevant MCP `list_changed` notification observed while enumerating makes the scan
  incomplete.

REST and MCP adapters emit protocol scans; application normalizers alone construct canonical
candidates and complete snapshots.

## 15. Atomic Publication

One transaction:

1. Lock source/run and verify tenant, source type, execution token, state and pinned versions.
2. Validate complete snapshot and dedupe identities/issues.
3. Upsert DataAsset identity; insert MetadataVersion only for new/changed fingerprint.
4. Persist issues and update current tool-policy filters.
5. Reactivate observed assets and reset missing count.
6. For prior active same-source assets in effective scope absent from all present identities,
   set `NOT_OBSERVED`, increment missing count; set `DEPRECATED` at policy threshold.
7. Update source latest-discovery pointer and run `SUCCEEDED` with result.
8. Commit once.

Any exception rolls back. A small follow-up transaction may terminally fail/partial the run but
cannot alter the previous catalog. Duplicate delivery after commit is a no-op.

## 16. Incomplete and Failed Results

- Invalid root OpenAPI or incompatible MCP profile: `FAILED`; no snapshot.
- Local malformed item/reference that prevents integrity: `PARTIAL_SUCCESS` with safe
  summary/issues; no snapshot publication.
- Pagination limit/disconnect/duplicate cursor: `PARTIAL_SUCCESS` or `FAILED` according to
  whether useful summary exists; no publication.
- Cancellation/timeout: terminal corresponding state; no publication.
- Config or credential rotation during run: pinned version remains authoritative; new version
  applies only to later runs.

No staging asset table is added. Valid items from incomplete runs may be represented in run
counts/issues but are not current canonical assets.

## 17. Query Projection

Shared `/api/v3` exposes:

- sources filtered by all source types;
- runs with complete state/result/error vocabulary;
- assets filtered by source, type, lifecycle, tool risk and execution policy;
- asset detail/current version/history;
- comparison between two versions;
- generic issues and provenance.

v1/v2 projections:

- never expose REST/MCP rows;
- preserve existing source/asset/status/result enums;
- preserve existing PostgreSQL/PDF identities and metadata shapes;
- map only rows representable by their contract.

Cross-tenant lookup remains indistinguishable from not-found.

## 18. Migration and Compatibility Rules

- Expand enum/check constraints before inserting F003 rows.
- Backfill `consecutive_missing_count=0` and generic issue fields from existing PDF issue data.
- Do not rewrite source IDs, asset IDs, external-identity fingerprints, metadata fingerprints
  or version numbers.
- Do not drop/rename PostgreSQL/PDF configuration columns or v2 issue path.
- Add indexes for `(tenant_id, source_id, asset_type, observation_status)` and
  `(tenant_id, current_tool_risk, current_execution_policy)` where applicable.
- Upgrade from populated F002 database and mixed-source publication must be integration-tested.
- Downgrade refuses if F003 sources/assets exist; explicit fixture cleanup precedes downgrade.
- Queue task schema remains version `1.0`; no migration is required for broker payload.
