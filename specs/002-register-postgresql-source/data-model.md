# Data Model — F001 PostgreSQL Source Discovery

**Owner**: `data_platform.layer1`

**Operational schema**: `layer1_catalog`

**Migration namespace**: `public.alembic_version_layer1`, head `f001_0001`

**Source database**: PostgreSQL CRM chỉ được đọc catalog metadata; không có platform table
hoặc migration nào được tạo trong source.

## 1. Aggregate overview

```text
RegisteredSource
├── SourceConfiguration (immutable versions)
├── DiscoveryScope (immutable versions)
├── OperationRequest ──> OperationRun (successful discovery = logical snapshot)
└── DataAsset ──> MetadataVersion (immutable canonical document)
```

F001 dùng bảy table. `SchemaField`, primary/foreign keys, relationships và diff là value
objects trong canonical `MetadataVersion`, không là table riêng. Lựa chọn này giữ vertical
slice nhỏ trong khi stable identity, version history và contract vẫn kiểm thử được.

Mọi row mang `tenant_id`. Lookup/mutation luôn dùng tenant cùng resource ID; FK quan trọng
giữ tenant trong key để không tạo quan hệ chéo tenant.

## 2. RegisteredSource

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `id` | UUID | Stable internal identity |
| `tenant_id` | string 3–64 | Owner boundary |
| `source_type` | enum | F001 chỉ `POSTGRESQL` |
| `display_name` | string 1–128 | Giá trị hiển thị đã trim |
| `normalized_name` | string 1–128 | Case-folded key để kiểm trùng tên |
| `description` | string/null | Không tạo config version khi sửa |
| `logical_endpoint_fingerprint` | SHA-256 | Canonical host/port/database của current config |
| `lifecycle` | enum | `DRAFT`, `ACTIVE` |
| `health` | enum | `UNKNOWN`, `HEALTHY`, `UNHEALTHY` |
| `current_configuration_version` | positive int | Bắt đầu 1 |
| `current_scope_version` | positive int | Bắt đầu 1 |
| `latest_connection_run_id` | UUID/null | Cùng tenant/source |
| `latest_discovery_run_id` | UUID/null | Cùng tenant/source |
| `first_created_at`, `updated_at` | UTC datetime | Clock platform |
| `row_version` | positive int | Optimistic update / state CAS |

**Constraints**:

- Unique `(tenant_id, normalized_name)`.
- Unique `(tenant_id, source_type, logical_endpoint_fingerprint)`.
- Unique `(tenant_id, id)` cho composite references.
- Registration tạo source + config v1 + scope v1 trong một transaction.
- Sửa name/description không đổi connection eligibility; đổi host/port/database/credential
  reference/ssl mode tạo SourceConfiguration mới và đưa source về `DRAFT/UNKNOWN`.

## 3. SourceConfiguration

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `id` | UUID | Version row identity |
| `tenant_id`, `source_id` | scoped reference | Thuộc RegisteredSource |
| `version_number` | positive int | Immutable, tăng tuần tự |
| `host` | string 1–253 | Trim/lowercase/trailing-dot removed; IP accepted as canonical text |
| `port` | 1–65535 | Explicit; default request value 5432 |
| `database_name` | string 1–63 | Giữ exact PostgreSQL identifier |
| `credential_ref` | string 1–256 | Opaque reference, không phải secret value |
| `ssl_mode` | enum | `disable`, `prefer`, `require`; F001 option duy nhất |
| `endpoint_fingerprint` | SHA-256 | Host/port/exact database |
| `created_by`, `created_at` | actor/string, UTC datetime | Provenance |

Unique `(tenant_id, source_id, version_number)`; row không update/delete qua application.
Không có username/password/token/DSN field.

## 4. DiscoveryScope

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `id` | UUID | Version row identity |
| `tenant_id`, `source_id` | scoped reference | Thuộc source |
| `version_number` | positive int | Immutable, tăng tuần tự |
| `rules` | ordered JSON array | Closed `ScopeRule` documents |
| `scope_fingerprint` | SHA-256 | Hash canonical rules |
| `created_by`, `created_at` | actor/string, UTC datetime | Provenance |

`ScopeRule` có `effect: ALLOW|DENY`, `schema_pattern`, `object_pattern` và
`object_types: TABLE|VIEW[]`. Pattern dùng exact/glob case-sensitive; deny thắng allow.
Tối thiểu một ALLOW. Unique `(tenant_id, source_id, version_number)`.

## 5. OperationRequest

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `tenant_id`, `source_id` | scoped reference | Idempotency boundary |
| `operation_type` | enum | `CONNECTION_TEST`, `DISCOVERY` |
| `idempotency_key` | string 8–128 | `[A-Za-z0-9._:-]+` |
| `request_fingerprint` | SHA-256 | Operation + pinned input versions |
| `run_id` | UUID | Run gốc hoặc active run được alias |
| `created_at` | UTC datetime | Audit |

Unique `(tenant_id, source_id, operation_type, idempotency_key)`. Same key + different
fingerprint là conflict; mapping không được retarget sau khi tạo.

## 6. OperationRun

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `id` | UUID | Logical/transport task identity |
| `tenant_id`, `source_id` | scoped reference | Source owner |
| `operation_type` | enum | `CONNECTION_TEST`, `DISCOVERY` |
| `state` | enum | `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED` |
| `dispatch_state` | enum | `PENDING`, `PUBLISHED`, `UNCONFIRMED` |
| `configuration_version` | positive int | Pin bắt buộc |
| `scope_version` | positive int/null | Bắt buộc chỉ với discovery |
| `request_fingerprint` | SHA-256 | Khớp OperationRequest/message checksum |
| `correlation_id` | UUID | Xuyên API/worker/log |
| `execution_token` | UUID/null | Claim/CAS duplicate delivery |
| `dispatch_attempt_count`, `execution_attempt_count` | non-negative int | Bounded counters |
| `deadline_at` | UTC datetime | 30s test / 120s discovery default |
| `result_summary` | closed JSON/null | Chỉ `SUCCEEDED`; discovery summary là logical snapshot |
| `error_code`, `error_message`, `retryable` | safe values/null | Chỉ `FAILED` |
| `created_at`, `started_at`, `completed_at`, `updated_at` | UTC datetime/null | State timing |
| `row_version` | positive int | CAS |

**Constraints**:

- Partial unique active key `(tenant_id, source_id, operation_type)` khi state là
  `QUEUED|RUNNING`.
- Discovery có scope version; connection test không có.
- Active run không có result/error/completed time; success có result; failure có safe error.
- `QUEUED → RUNNING → SUCCEEDED|FAILED`; terminal immutable.
- Latest completed current-config connection test phải `SUCCEEDED` và health `HEALTHY` để
  discovery đủ điều kiện. Failed retest giữ lifecycle `ACTIVE` nhưng health `UNHEALTHY` và
  chặn discovery.
- Completion của stale configuration vẫn ghi history nhưng không được cập nhật source health.

## 7. DataAsset

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `id` | UUIDv5 | Namespace + canonical tenant/source/database/schema/object; không chứa type |
| `tenant_id`, `source_id` | scoped reference | Owner/source |
| `external_identity` | structured JSON | Exact `[database, schema, object]` |
| `external_identity_fingerprint` | SHA-256 | Unique lookup key |
| `display_name` | string | Exact source object name |
| `asset_type` | enum | `TABLE`, `VIEW`; type change là drift, không asset mới |
| `observation_status` | enum | `ACTIVE`, `NOT_OBSERVED` |
| `current_metadata_version_id` | UUID | Cùng asset/tenant |
| `current_version_number` | positive int | Denormalized read pointer |
| `current_fingerprint` | SHA-256 | Current core schema |
| `first_seen_at`, `last_observed_at` | UTC datetime | Observation window |
| `last_observed_run_id` | UUID | Latest provenance |
| `row_version` | positive int | Concurrent publish guard |

Unique `(tenant_id, source_id, external_identity_fingerprint)`. Object type không nằm trong
identity để table↔view là version change.

## 8. MetadataVersion

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `id` | UUID | Immutable version identity |
| `tenant_id`, `source_id`, `asset_id` | scoped references | Ownership |
| `version_number` | positive int | Asset-local sequence |
| `fingerprint` | SHA-256 | Canonical core schema |
| `predecessor_version_id` | UUID/null | Version n-1 |
| `creating_run_id` | UUID | Provenance/Evidence |
| `canonical_metadata` | closed JSON object | Object identity/type, fields, PK và FK relationships |
| `structured_diff` | closed JSON array | Empty v1; typed changes sau đó |
| `observed_at`, `created_at` | UTC datetime | Provenance |

Unique `(tenant_id, asset_id, version_number)`. Không unique toàn lịch sử theo fingerprint để
A→B→A giữ đúng version 3. Row immutable.

### Canonical metadata document

```text
asset_type, database_name, schema_name, object_name, object_comment?
fields[]:
  name, ordinal_position, source_datatype, declared_type_identity,
  canonical_datatype, nullable, safe_default_expression?, comment?, primary_key_ordinal?
relationships[]:
  relationship_type=FOREIGN_KEY, source_columns[], target_external_identity,
  target_columns[], resolution_status=RESOLVED|EXTERNAL, target_asset_id?
```

Fields sort theo ordinal. PK columns giữ ordinal. Relationships sort theo semantic key nhưng
source/target column arrays giữ pairwise order. `target_asset_id` chỉ có khi target nằm trong
scope và asset tồn tại trong cùng tenant/source.

### Structured diff item

`change_type` thuộc `FIELD_ADDED`, `FIELD_REMOVED`, `FIELD_TYPE_CHANGED`,
`FIELD_NULLABILITY_CHANGED`, `PRIMARY_KEY_CHANGED`, `FOREIGN_KEY_CHANGED`; item có
field/relationship identity và `before`/`after` tối thiểu cần thiết. Rename không chắc chắn là
remove + add.

## 9. Atomic publication invariant

Trong một operational transaction duy nhất:

1. Lock source/run; xác minh tenant, execution token, `RUNNING`, pinned versions.
2. Upsert stable DataAsset; so candidate fingerprint với current fingerprint.
3. Insert MetadataVersion chỉ cho asset mới/đổi; unchanged chỉ cập nhật last observation.
4. Mark observed asset `ACTIVE`; chỉ mark `NOT_OBSERVED` cho prior active identity vẫn match
   pinned scope nhưng vắng trong complete result.
5. Update source latest discovery pointer và mark run `SUCCEEDED` với counts/version IDs.
6. Commit một lần.

Exception rollback tất cả. Transaction nhỏ sau rollback chỉ mark run `FAILED`; source current
result và asset status giữ nguyên. Redelivery sau commit thấy terminal run và no-op.

