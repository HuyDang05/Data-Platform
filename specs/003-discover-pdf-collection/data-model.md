# Data Model — F002 PDF/File Collection Discovery

**Owner**: `data_platform.layer1`

**Operational schema**: `layer1_catalog`

**Migration namespace**: `public.alembic_version_layer1`, new head
`f002_0002_pdf_collection`, revises `f001_0001`

**External source**: S3-compatible collection chỉ được list/head/get; platform không tạo,
sửa, move hay xóa source object.

## 1. Aggregate overview

```text
RegisteredSource
├── SourceConfiguration (immutable PostgreSQL | PDF collection versions)
├── DiscoveryScope (immutable relational | file-path versions)
├── OperationRequest ──> OperationRun (SUCCEEDED discovery = logical snapshot)
└── DataAsset (TABLE | VIEW | PDF_DOCUMENT)
    ├── MetadataVersion (relational | file canonical document)
    └── AssetIssue (per run/path, optional asset/version link)
```

F002 không thêm registry, run, snapshot hoặc PDF-version table riêng. Bảy F001 tables tiếp tục
là common catalog; migration mở rộng chúng và thêm đúng một `asset_issues` table. Mọi row giữ
`tenant_id`; lookup/FK/mutation quan trọng giữ tenant trong boundary.

## 2. RegisteredSource — mở rộng

Các field F001 giữ nguyên. Thay đổi duy nhất ở enum/check:

| Field | F002 rule |
| --- | --- |
| `source_type` | `POSTGRESQL` hoặc `PDF_COLLECTION` |
| `logical_endpoint_fingerprint` | SHA-256 của logical PostgreSQL endpoint hoặc canonical object collection location |

PDF location fingerprint hash deterministic JSON:

```text
["PDF_COLLECTION", "S3_COMPATIBLE", endpoint_origin, bucket, root_prefix]
```

Endpoint origin lowercase scheme/host và normalize default port; cấm user-info, query,
fragment. Bucket giữ canonical provider spelling. Root canonical theo mục 4.

Unique `(tenant_id, normalized_name)` và
`(tenant_id, source_type, logical_endpoint_fingerprint)` giữ nguyên. Registration vẫn tạo
source + configuration v1 + scope v1 atomically và bắt đầu `DRAFT/UNKNOWN`.

## 3. SourceConfiguration — polymorphic common row

Common fields/FK/version behavior của F001 giữ nguyên:

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `id` | UUID | Version row identity |
| `tenant_id`, `source_id` | scoped reference | Thuộc RegisteredSource |
| `version_number` | positive int | Immutable, tăng tuần tự |
| `configuration_kind` | enum | `POSTGRESQL` hoặc `S3_COMPATIBLE_PDF` |
| `credential_ref` | string 1–256 | Opaque reference, không phải secret |
| `endpoint_fingerprint` | SHA-256 | Logical location của version |
| `configuration_payload` | closed JSON/null | Chỉ dùng cho file configuration |
| legacy PostgreSQL fields | typed columns/null | Giữ cho `POSTGRESQL`; null với file row |
| `created_by`, `created_at` | actor, UTC datetime | Provenance |

`S3_COMPATIBLE_PDF` payload đóng:

| Property | Validation / meaning |
| --- | --- |
| `endpoint_origin` | HTTP(S) origin; no credentials/query/fragment |
| `bucket` | Non-empty provider bucket name |
| `root_prefix` | Canonical root, empty or exactly one trailing `/` |
| `region` | Optional non-secret string |
| `addressing_style` | Closed enum; F002 representative value `path` |

Conditional row invariant:

- `POSTGRESQL`: legacy host/port/database/ssl populated, payload null.
- `S3_COMPATIBLE_PDF`: legacy PostgreSQL columns null, closed payload populated.
- `credential_ref`/fingerprint/version/provenance luôn common và non-null.

Existing rows backfill `configuration_kind=POSTGRESQL`; không rewrite fingerprint hay ID.
Đổi endpoint/bucket/root/credential/options tạo next version và reset source `DRAFT/UNKNOWN`.

## 4. DiscoveryScope — source-specific rules trên common version

Thêm `scope_kind: RELATIONAL|FILE_PATH`; giữ `rules JSONB`, fingerprint, creator/time và
unique `(tenant_id, source_id, version_number)`.

File rule document:

| Property | Type / rule |
| --- | --- |
| `effect` | `ALLOW` hoặc `DENY` |
| `path_pattern` | non-empty relative glob, tối đa 1,024 UTF-8 bytes |
| `candidate_type` | F002 chỉ `PDF` |

Root không lặp trong scope; nó đến từ pinned configuration. Rule không được absolute, chứa NUL,
standalone `.`/`..` segment hoặc escape ra root. Matching dùng exact path, case-sensitive;
deny thắng allow; tối thiểu một ALLOW.

Scope fingerprint hash canonical sorted rules + scope kind. F001 relational fingerprint
algorithm giữ nguyên byte-for-byte; không thêm discriminator vào legacy input.

## 5. OperationRequest và OperationRun

Schema/state/FK hiện có giữ nguyên. `operation_request_fingerprint` tiếp tục hash operation +
configuration version + scope version; source ID đã nằm trong idempotency boundary nên không
thêm source type và không phá replay F001.

PDF successful discovery `result_summary` v2 là closed document:

| Counter/property | Meaning |
| --- | --- |
| `examined_count` | Unique listed keys dưới root trước scope filtering |
| `in_scope_count` | Unique non-marker keys match allow/deny result |
| `candidate_count` | PDF candidates có conclusive canonical outcome |
| `added_count` | New assets |
| `unchanged_count` | Existing assets với conclusive same fingerprint |
| `changed_count` | Existing active assets có new fingerprint/version |
| `reactivated_count` | Prior missing assets observed lại; có/không version mới |
| `inconclusive_count` | Existing active candidates hiện diện nhưng thiếu evidence để gọi unchanged/changed |
| `missing_count` | Prior active assets chuyển `NOT_OBSERVED` |
| `skipped_non_pdf_count` | In-scope non-PDF objects |
| `warning_count`, `invalid_count`, `failed_item_count` | Quality overlays |
| `configuration_version`, `scope_version` | Pinned inputs |

Invariant: `candidate_count = added + unchanged + changed + reactivated + inconclusive`.
Quality counters là overlay và không cộng vào identity-transition equation. Mỗi exact path chỉ
tính một lần trong mỗi counter. F001 v1 result projection vẫn giữ
`asset_count/changed/unchanged/not_observed`.

## 6. CompleteDiscoverySnapshot application value

Không persist như table. Chỉ application tạo value này từ connector result có completeness:

| Field | Meaning |
| --- | --- |
| `source_type`, `configuration_version`, `scope_version` | Must match claimed run |
| `candidates` | Deduped canonical PDF candidates; mỗi item nêu version evidence conclusive/inconclusive |
| `issues` | Deduped safe item issues |
| `present_identity_fingerprints` | Mọi in-scope path đã list, gồm conclusive/inconclusive |
| `inconclusive_identity_fingerprints` | Paths không đủ evidence để version classify |
| `scan_counters` | Examined/in-scope/skipped/item-quality observations |
| `completed_at` | End of full listing/collection phase |

Constructor không chấp nhận `INCOMPLETE`. Repository publication nhận value này thay vì bare
candidate sequence. Candidate identity mới đủ list/HEAD metadata có thể tạo v1 dù checksum
unavailable; existing candidate inconclusive không advance version. Collection limit,
pagination token anomaly hoặc listing failure không thể tạo value và phải fail run.

## 7. FileExternalIdentity và stable asset ID

Closed identity document:

```text
identity_kind = "FILE"
relative_path = exact decoded object-key suffix dưới configured root
```

Path không empty/absolute, không NUL/traversal/directory marker, tối đa 1,024 UTF-8 bytes. Nó
giữ exact case/Unicode; không normalize như filesystem. Stable UUIDv5 branch hash:

```text
[tenant_id, source_id, "FILE", relative_path]
```

PostgreSQL branch giữ exact current `[tenant, source, database, schema, object]` algorithm.
Filename, extension, checksum, ETag, version ID và asset type không thuộc identity.

## 8. DataAsset — mở rộng current projection

Existing fields/FKs giữ nguyên; thay đổi:

| Field | Type | F002 rule |
| --- | --- | --- |
| `asset_type` | enum | thêm `PDF_DOCUMENT` |
| `external_identity` | closed JSON union | relational hoặc FileExternalIdentity |
| `current_validation_status` | enum/null | Null cho table/view; current PDF status cho filter |
| `observation_status_run_id` | UUID | Run gần nhất làm status đổi/khởi tạo |
| `observation_status_changed_at` | UTC datetime | Thời điểm transition status |

`last_observed_*` chỉ đổi khi object được quan sát đủ; missing transition không giả cập nhật
last-observed. Missing update `observation_status_*`; reactivation update cả observation/status.
Migration backfill existing active rows từ `last_observed_run_id/last_observed_at`.

Unique external identity và current metadata FK giữ nguyên. Index current query gồm tenant,
source, asset type, observation status và validation status.

## 9. CanonicalFileMetadata document

`MetadataVersion.canonical_metadata` là closed union theo metadata kind. File shape:

```text
metadata_kind = "PDF_DOCUMENT"
identity:
  identity_kind = "FILE"
  relative_path
display_name
extension?
size_bytes
declared_media_type?
detected_media_type?
checksum:
  status = AVAILABLE | UNAVAILABLE
  algorithm = SHA-256 | null
  value = lowercase-64-hex | null
validation_status = VALID | ENCRYPTED | INVALID | CORRUPTED | UNREADABLE
pdf:
  format_version?
  page_count?
  encrypted
  corrupted
  title?
  author?
source_properties:
  last_modified?
  etag?
  storage_version_id?
```

`source_properties` không chứa endpoint/signed URL/credential. Title/author là optional
technical document metadata, không phải extracted content.

### Fingerprint core

Bao gồm identity-neutral technical semantics: checksum status/algorithm/value, size, declared
và detected media type, validation status, PDF format/page/encrypted/corrupted/title/author.
Không gồm relative path (identity đã riêng), source properties, run/observation timestamps.

Existing asset + unavailable checksum mà không có semantic change khác là inconclusive: không
advance version/fingerprint và không tăng unchanged. New identity có thể có v1 checksum-null nếu
list/HEAD metadata đủ; status/issue phải nói rõ evidence thiếu.

## 10. MetadataVersion và structured diff

Table/FKs/version sequence hiện có được reuse. Relational diff kinds giữ nguyên. File diff kinds:

- `CONTENT_CHECKSUM_CHANGED`
- `CHECKSUM_STATUS_CHANGED`
- `SIZE_CHANGED`
- `MEDIA_TYPE_CHANGED`
- `VALIDATION_STATUS_CHANGED`
- `PDF_VERSION_CHANGED`
- `PAGE_COUNT_CHANGED`
- `ENCRYPTION_STATUS_CHANGED`
- `DOCUMENT_METADATA_CHANGED`

Mỗi item có subject, before, after. Initial version diff empty; A→B→A tạo version 3. ETag,
last-modified hoặc storage version-only change tạo 0 MetadataVersion.

## 11. AssetIssue — table mới

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `id` | UUID | Immutable issue identity |
| `tenant_id`, `source_id` | scoped FK | Source owner |
| `run_id` | scoped FK | Run quan sát issue |
| `asset_id` | UUID/null | Có khi stable asset tồn tại/được tạo |
| `metadata_version_id` | UUID/null | Có khi issue gắn new/current version cụ thể |
| `canonical_path` | string | Safe relative path, không endpoint/query |
| `path_fingerprint` | SHA-256 | Dedupe/index without truncating identity |
| `code` | enum | Stable issue code |
| `severity` | enum | `WARNING` hoặc `ERROR` |
| `safe_message` | string <=256 | Không raw provider/parser error |
| `retryable` | bool/null | Chỉ khi có nghĩa ở item level |
| `occurred_at` | UTC datetime | Provenance |

Issue code tối thiểu: `UNSUPPORTED_FILE_TYPE`, `MIME_MISMATCH`, `INVALID_PDF`,
`ENCRYPTED_PDF`, `CORRUPTED_PDF`, `FILE_TOO_LARGE`, `CHECKSUM_UNAVAILABLE`,
`FILE_READ_ERROR`, `FILE_DISAPPEARED_DURING_SCAN`, `OBJECT_CHANGED_DURING_SCAN`.

Unique `(tenant_id, run_id, path_fingerprint, code)` chống duplicate page/delivery. Nếu
`metadata_version_id` có thì asset_id bắt buộc và mọi reference cùng tenant/source.

## 12. State transitions

### Source/run

```text
Register PDF source     → DRAFT / UNKNOWN
Successful config test  → ACTIVE / HEALTHY
Failed current test     → lifecycle giữ nguyên / UNHEALTHY
Config/root change      → DRAFT / UNKNOWN; next config version
Scope rule change       → lifecycle/health giữ nguyên; next scope version

QUEUED → RUNNING → SUCCEEDED
                 └→ FAILED
```

### Asset

```text
New conclusive observation               → ACTIVE + version 1
Observed same conclusive fingerprint     → ACTIVE; no version
Observed different fingerprint           → ACTIVE + next version
Present but inconclusive                 → preserve current version/status; add issue
Absent from complete same-scope scan     → NOT_OBSERVED; preserve last-observed/version
Observed again at same exact path         → ACTIVE; version only if fingerprint differs
Failed/incomplete/scope-excluded          → no missing/status change
```

## 13. Atomic publication invariant

Trong một transaction:

1. Lock source/run; verify tenant, source type, execution token, state và pinned versions.
2. Validate snapshot complete; dedupe candidates/issues/identity sets.
3. Upsert stable assets; insert version chỉ cho new/conclusive changed candidates.
4. Persist issues; update current validation/last observation/reactivation.
5. Mark `NOT_OBSERVED` chỉ cho prior active PDF asset match exact pinned root/scope nhưng vắng
   cả conclusive candidate lẫn present/inconclusive identities.
6. Update source latest-discovery pointer và run `SUCCEEDED` cùng rich summary.
7. Commit một lần.

Exception rollback toàn bộ. Transaction nhỏ sau rollback chỉ mark run `FAILED`; current
snapshot và histories trước đó giữ nguyên. Duplicate delivery sau commit no-op.

## 14. Migration compatibility rules

- Existing F001 rows, UUIDs, fingerprints, v1 response shapes và FKs phải giữ nguyên.
- Expand checks/columns first, backfill discriminator/status provenance, then set required
  constraints. Không drop/rename legacy columns trong F002.
- Migration upgrade từ database có F001 source/run/assets phải được integration-test; chạy lại
  upgrade phải idempotent theo Alembic head behavior.
- Downgrade chỉ remove F002 rows/table/columns sau explicit guard; không âm thầm coerce PDF row
  thành PostgreSQL. Normal rollback path trong development là reset isolated fixture database.
