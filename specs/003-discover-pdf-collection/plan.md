# Implementation Plan: F002 — Discover PDF/File Collection Source

**Branch**: `main` (Spec Kit context: `003-discover-pdf-collection`) | **Date**: 2026-09-15 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/003-discover-pdf-collection/spec.md`

## Summary

F002 mở rộng vertical slice Layer 1 hiện có để đăng ký một PDF collection, test quyền đọc,
discovery bất đồng bộ trên S3-compatible object storage, chuẩn hóa file thành canonical
DataAsset/MetadataVersion, cô lập per-file issue và phát hiện added/unchanged/changed/missing.

Giải pháp giữ nguyên toàn bộ F001 PostgreSQL behavior và contract v1.0. Domain thêm sibling
types cho PDF collection thay vì ép file vào database/schema/table vocabulary. Một connector
registry chọn direct PostgreSQL hoặc S3-compatible adapter theo source type; queue message
reference-only v1.0 không đổi. S3 adapter stream mỗi candidate một lần vào seekable spool,
đồng thời tính SHA-256 và dùng pypdf chỉ để đọc structural PDF properties. Publication tiếp
tục atomic trên catalog hiện có nhưng nhận `CompleteDiscoverySnapshot` gồm candidates, issues,
present-but-inconclusive identities và rich summary để không tạo false missing.

## Technical Context

**Language/Version**: CPython `3.12.11`.

**Primary Dependencies**: Giữ FastAPI `0.141.1`, Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
psycopg `[binary]` `3.3.5`, Alembic `1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`;
thêm `boto3==1.43.93` cho S3-compatible adapter và `pypdf==6.18.1` base package cho technical
PDF inspection. Không thêm crypto, OCR, MIME/native PDF hoặc cloud abstraction framework.

**Storage**: Operational PostgreSQL tiếp tục giữ Layer 1 state trong `layer1_catalog`; Redis
chỉ làm broker. Một MinIO `RELEASE.2025-09-07T16-13-09Z` bucket versioned nhỏ là
representative external read-only source;
domain/public canonical model không chứa SDK object hay signed URL.

**Testing**: pytest `9.1.1`, pytest-cov `7.1.0`, HTTPX `0.28.1`, jsonschema `4.25.1`, Ruff
`0.16.6`, mypy `2.3.1`, detect-secrets `1.5.0`; fake connector cho domain/race/pagination,
contract v1 regression + v2, migration upgrade, repository integration và một gold PDF E2E.

**Target Platform**: Linux container; local Linux hoặc Windows qua WSL2 + Docker Desktop; một
API process và một Celery worker của cùng modular monolith.

**Project Type**: Python web service với background worker, operational catalog và external
metadata sources PostgreSQL/S3-compatible object collection.

**Performance Goals**: Không đặt production throughput SLO. API submit vẫn chỉ tạo durable
run rồi trả. Gold collection 8–12 objects hoàn tất trong walkthrough dưới 10 phút; listing
phải xử lý đúng nhiều page 1,000 keys. Adapter xử lý file tuần tự trong F002 để giảm complexity.

**Constraints**: Read-only; full-object SHA-256; exact path identity; complete listing trước
missing; atomic publication; một active run/source/operation; credential chỉ resolve trong
worker; không content extraction/OCR/LLM. Giữ deadline/attempt budget F001, thêm PoC guard
10,000 listed objects và 100 MiB mỗi candidate; vượt collection cap làm run incomplete/failed,
vượt file cap tạo `FILE_TOO_LARGE` issue và present-but-inconclusive identity.

**Scale/Scope**: Một `PDF_COLLECTION` source type và một S3-compatible adapter; một gold bucket,
8–12 fixture objects, một tenant demo nhưng persistent invariants hỗ trợ nhiều tenant. Không
HA, scheduler, parallel multipart download, resumability, production IAM/TLS/monitoring.

## Constitution Check

*GATE: đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Principle | Gate F002 | Result |
| --- | --- | --- |
| I. Modular Monolith | Thêm adapter/module trong repo/image hiện có; không tạo service | PASS |
| II. Boundary | `api/workers/infrastructure → application → domain`; SDK chỉ ở infrastructure, wiring ở bootstrap | PASS |
| III. Cross-layer imports | F002 ở Layer 1 và chỉ dùng shared public primitives; không import internals layer khác | PASS |
| IV. Data ownership | Layer 1 tiếp tục sở hữu `layer1_catalog`; source object store chỉ read | PASS |
| V. Contract first | `/api/v2` shared contract được thiết kế trước code; queue v1 được review/reuse | PASS |
| VI. Handoff | Layer 1 công bố DataAsset/MetadataVersion/Evidence; F004 consumer chưa được kích hoạt và không có file payload/ProcessingPlan | PASS |
| VII. Provenance/version | Path identity, SHA-256, fingerprint, immutable version, issue và source/run provenance | PASS |
| VIII–IX. AI/agent | Không có LLM/agent; background task không được mô tả như agent | PASS (không áp dụng AI) |
| X. Security/isolation | Credential reference-only, S3 calls read-only, tenant-scoped state; hardening ngoài scope | PASS |
| XI. Recoverability | Existing state machine/idempotency/CAS/deadline; complete snapshot và atomic publish | PASS |
| XII. Testable | Gold fixture + unit/contract/migration/integration/E2E tập trung AC/FR | PASS |
| XIII. Observable | Reuse correlation/safe error/redaction; item issues và run summary, không thêm telemetry backend | PASS |
| XIV. Spec-first/vertical | Specify → plan → tasks; demo register-to-missing/reactivation | PASS |
| XV. Smallest slice | Hai dependency trực tiếp, một storage adapter, một issue table; không storage framework/OCR | PASS |

Không có Constitution violation hoặc ADR bắt buộc trước implementation.

### Kiểm tra lại sau thiết kế Phase 1

| Evidence | Result |
| --- | --- |
| [research.md](./research.md) giải quyết storage, PDF, path, checksum, compatibility và publication; không còn unknown | PASS |
| [data-model.md](./data-model.md) giữ common catalog, migration expand/backfill, issue/status provenance và typed canonical metadata | PASS |
| [OpenAPI v2](./contracts/openapi.yaml) là shared multi-source contract; [queue schema v1](./contracts/operation-task.schema.json) không đổi wire shape | PASS |
| [quickstart.md](./quickstart.md) chứng minh register → access → discover → unchanged → change → missing → restore | PASS |
| F001 `/api/v1`, PostgreSQL UUID/fingerprint, operation request fingerprint và queue v1 được khóa bằng regression tests | PASS |
| ProcessingPlan/file payload/Layer 2–5 không được tạo; operational extras được defer rõ | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/003-discover-pdf-collection/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml
│   └── operation-task.schema.json
├── checklists/requirements.md
└── tasks.md                       # do $speckit-tasks tạo, không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── infra/
│   ├── compose.yml                        # representative MinIO + fixture setup
│   └── fixtures/pdf/
│       ├── v1/                            # 8–12 synthetic/gold objects
│       ├── v2/                            # changed/removed/restored transition inputs
│       └── gold-metadata-v1.json
├── migrations/layer1/versions/
│   └── f002_0002_pdf_collection.py
├── scripts/
│   ├── dev.py                             # pdf-fixture/pdf-demo/verify scenario
│   └── verify_contracts.py                # v1 regression + v2/message schema
├── src/data_platform/
│   ├── bootstrap.py                       # connector registry wiring only here
│   └── layer1/
│       ├── domain/
│       │   ├── source.py                  # source/config sibling types
│       │   ├── scope.py                   # relational + file scope siblings
│       │   ├── operation.py               # existing run behavior unchanged
│       │   └── metadata.py                # file identity/metadata/diff/issues
│       ├── application/
│       │   ├── ports/
│       │   │   ├── catalog.py
│       │   │   ├── connector.py           # registry + complete scan envelope
│       │   │   └── credentials.py         # typed ephemeral credential union
│       │   └── use_cases/
│       │       ├── register_source.py
│       │       ├── update_source.py
│       │       ├── execute_operation.py
│       │       └── queries.py
│       ├── contracts/
│       │   ├── sources.py                 # preserve v1; add shared v2 unions
│       │   ├── operations.py
│       │   └── assets.py
│       ├── infrastructure/
│       │   ├── db/{models.py,repository.py}
│       │   ├── postgres/                  # existing adapter unchanged behind registry
│       │   └── object_store/
│       │       ├── connector.py           # boto3 S3-compatible adapter
│       │       ├── credentials.py
│       │       └── pdf.py                 # pypdf technical inspector
│       ├── api/router.py                   # keep v1 + mount shared v2
│       └── workers/operation_task.py       # dispatch by source type
└── tests/
    ├── contract/                          # v1 exact regression, v2, task v1
    ├── integration/layer1/                # migration/catalog/MinIO/E2E
    ├── security/                          # only secret/tenant/read-only invariants
    └── unit/layer1/                       # path/scope/PDF/checksum/version/issues
```

**Structure Decision**: Không tạo layer/package/service mới. Domain F001 giữ nguyên public
names và algorithms; file behavior là sibling types trong cùng Layer 1 owner. Application chỉ
thấy connector registry và provider-neutral complete-scan DTO. boto3/pypdf, S3 credential và
provider exception chỉ xuất hiện trong `infrastructure/object_store`. Database schema và queue
vẫn là shared operational mechanisms; bootstrap là nơi duy nhất lắp adapters.

## Complexity Tracking

Không có Constitution violation. `/api/v2` không phải endpoint family riêng cho PDF mà là
phiên bản shared registry/run/asset contract cần thiết vì v1 dùng closed models với enum/shape
chỉ cho PostgreSQL. Một `asset_issues` table mới là mức nhỏ nhất để lưu issue không có asset,
issue của unchanged run và provenance run/path; nhúng issue chỉ trong MetadataVersion không
đáp ứng các case đó.

## Design Decisions

### Giữ F001 ổn định, thêm polymorphism có type

`SourceType` thêm `PDF_COLLECTION`; `RegisteredSource.register` nhận source type với default
`POSTGRESQL`. Các type PostgreSQL hiện tại và thuật toán UUID/fingerprint giữ byte-for-byte.
Thêm sibling `FileCollectionConfiguration`, `FileDiscoveryScope`, `FileExternalIdentity`,
`FileTechnicalObservation`, `CanonicalFileMetadata`; union/protocol chỉ nằm ở boundary cần
chung. Không thay relational fields bằng arbitrary dictionary trong domain.

### Configuration, root và access gate

File configuration gồm canonical endpoint origin, bucket, root prefix, region/addressing option
đóng và credential reference. Root là configuration field vì access gate hiện pin configuration
chứ không pin scope; đổi root tạo config version và cần test lại. File scope chỉ chứa relative
include/exclude rules cùng PDF-only policy; scope-only update không đổi root hoặc access gate.

Logical location fingerprint dùng source/config kind + canonical endpoint origin + bucket +
root. Endpoint cấm user-info/query/fragment. Access test chỉ `HEAD bucket`, list tối đa một
object dưới root và `HEAD object` nếu có; empty root có thể success với
`read_verification=UNVERIFIED_EMPTY`, không dùng write probe.

### Canonical path và scope

S3 root được canonicalize một lần thành rỗng hoặc prefix không có leading slash và có đúng một
trailing slash. Reject NUL, absolute/traversal/dot-only segment và empty segment do `//`.
Relative asset path là exact decoded key suffix: giữ case, Unicode code points, spaces và dấu
hợp lệ; không filesystem-resolve, Unicode-normalize hay case-fold. Deny thắng allow. Directory
marker/empty suffix bị skip. Stable file ID hash `[tenant, source, "FILE", exact-relative-path]`;
legacy PostgreSQL hash không thêm discriminator.

### Listing completeness, candidate và race

Adapter lặp `ListObjectsV2` theo continuation token, page size 1,000, phát hiện missing/repeated
token và dedupe exact decoded key. Root/scope được áp trước HEAD/GET. Hơn 10,000 listed objects
làm collection scan incomplete thay vì publish partial result. Final observations sort theo path.

PDF candidate nếu extension/declared type là PDF hoặc 5-byte probe thấy `%PDF-`. Candidate được
HEAD rồi conditional full GET theo immutable VersionId nếu có, nếu không theo ETag/If-Match.
List/HEAD/GET disagreement, 404/412 hoặc byte-count mismatch tạo item issue; path vẫn nằm trong
present/inconclusive set nên không bị đánh missing hay tạo uncertain version.

### Streaming checksum và PDF inspection

Mỗi candidate tối đa 100 MiB. Full bytes được stream tuần tự qua `hashlib.sha256` vào
`SpooledTemporaryFile` (RAM threshold nhỏ, sau đó spill disk), không tạo một giant bytes object.
SHA-256 lowercase là canonical checksum; ETag/version/provider checksum chỉ là provenance/race
token. File quá giới hạn có initial asset/version với technical status tối thiểu nếu là identity
mới và list/HEAD metadata đủ; với existing active asset, nó được tính `inconclusive`, giữ current
version. Cả hai trường hợp có issue `FILE_TOO_LARGE`, checksum null và không được gọi unchanged.

`PdfReader(strict=False)` nhận seekable stream. Inspector chỉ đọc header/version,
`is_encrypted`, root/page count và optional regular title/author. Không decrypt, extract text,
XMP, page content, image hoặc writer. `VALID`, `ENCRYPTED`, `INVALID`, `CORRUPTED`, `UNREADABLE`
được map từ structural evidence; raw parser/provider error không đi qua public boundary.

### Fingerprint, inconclusive và diff

File fingerprint gồm checksum/algorithm/status, size, declared/detected type, validation và PDF
properties áp dụng. Nó loại run/observation timestamps, last-modified, ETag, VersionId và mọi
source property. Existing asset có checksum unavailable và không có semantic evidence khác
không được gọi unchanged/changed: ghi issue/presence, giữ current version. Initial candidate đủ
identity có thể tạo v1 với checksum null. File diff kinds thêm checksum, size, media type,
validation, PDF version, page count và encryption changes; relational diff kinds không đổi.

### Persistence expand/backfill và issue provenance

Migration `f002_0002_pdf_collection` mở rộng checks, không drop F001 data/columns. Common
`source_configurations` giữ operation FK: thêm discriminator/payload; PostgreSQL rows tiếp tục
dùng legacy typed columns, file rows dùng closed JSON payload và các cột PostgreSQL nullable.
`discovery_scopes` thêm discriminator nhưng giữ common version/FK/rules JSON.

`data_assets` mở rộng `PDF_DOCUMENT`, thêm current validation filter và
`observation_status_run_id/changed_at`; legacy rows được backfill từ last-observed. Thêm
`asset_issues` với tenant/source/run/path và optional asset/version references. MetadataVersion
table/canonical JSONB được dùng chung; không có PDF version/snapshot table riêng.

### Complete snapshot và atomic publication

Connector trả `DiscoveryScan` có observations, issues, counters, present-but-inconclusive
identities và explicit completeness. Application chỉ tạo `CompleteDiscoverySnapshot` khi
listing hoàn chỉnh. Repository publication lock source/run, validate pinned inputs, dedupe,
upsert assets, insert versions/issues, reactivate/mark missing, update source pointer và mark
run success trong một transaction. Missing chỉ áp cho prior `ACTIVE` PDF identity vẫn thuộc
exact pinned scope và vắng cả candidate lẫn present/inconclusive set. Rollback giữ snapshot cũ.

Summary v2 phân biệt examined, in-scope, candidates, added, unchanged, changed, reactivated,
inconclusive, missing, skipped, warning/invalid và failed-item. `candidate_count = added +
unchanged + changed + reactivated + inconclusive`; quality counts là overlay. PostgreSQL v1
four-field projection không đổi.

### Connector/credential dispatch và queue

Application port có connector registry theo source type; credential resolver nhận source type +
reference và trả ephemeral typed credential. Worker load source/config/scope bằng tenant rồi
chọn connector/normalizer. PostgreSQL adapter cũ được đặt sau registry, không rewrite.

Queue `Layer1OperationTaskV1` giữ exact v1.0 vì payload đã provider-neutral và reference-only;
không thêm source type, endpoint, bucket, root, credential, metadata hoặc issue. Operation
request fingerprint không thêm source type vì source ID đã là idempotency boundary.

### Public contract compatibility

Toàn bộ `/api/v1` và payload `schema_version=1.0` giữ PostgreSQL-only byte-for-byte; old list
consumer không bao giờ thấy PDF row. `/api/v2` là shared source/run/asset surface có closed
discriminated unions cho `POSTGRESQL|PDF_COLLECTION` và `TABLE|VIEW|PDF_DOCUMENT`. Đây không
phải PDF-only API. Cả hai version gọi cùng use cases/repository. Cross-tenant lookup vẫn 404.

### Fixture và verification tối thiểu

Representative MinIO service chỉ dùng cho local/test acceptance. Gold bucket có valid,
multi-page, scanned, metadata, encrypted, corrupted, fake/extensionless/uppercase PDF, Unicode,
excluded/non-PDF, duplicate bytes và changed/deleted/restored paths. Integration credential chỉ
list/get; privileged setup credential chỉ seed fixture. Pagination >1,000, repeated token,
mid-scan mutation và fault injection dùng fake adapter để fixture nhỏ.

Existing F001 suite phải pass không sửa expectation. F002 ưu tiên domain rules, contract,
migration upgrade, atomic publication và một E2E; không thêm production IAM/TLS, scheduler,
dashboard, load/HA, retry tuning hoặc support/runbook expansion ngoài quickstart nghiệm thu.
