# Research — F002 PDF/File Collection Discovery

## R01 — Backward-compatible domain polymorphism

**Decision**: Giữ nguyên F001 PostgreSQL types/algorithms; thêm sibling PDF types và narrow
union/protocol ở application boundaries. `RegisteredSource` thêm `PDF_COLLECTION`, còn caller
cũ mặc định `POSTGRESQL`.

**Rationale**: F001 tests/imports và published UUID phụ thuộc constructors hiện tại. Cách này
tránh rewrite và không ép file vào schema/table vocabulary.

**Alternatives considered**: Generic dictionary domain (mất type safety); discriminator bắt
buộc cho mọi F001 caller (breaking); registry riêng cho file (trái spec).

## R02 — S3-compatible client

**Decision**: Pin `boto3==1.43.93`; dùng low-level S3 client với explicit endpoint, region,
signature v4 và path addressing trong infrastructure. Không để SDK types qua port.

**Rationale**: Có ListObjectsV2, HEAD, conditional GET, VersionId và custom endpoint; release
hỗ trợ Python >=3.10/3.12.

**Alternatives considered**: MinIO SDK (provider coupling); filesystem adapter (không chứng
minh object-store behavior); generic cloud framework (thừa abstraction).

**Primary references**: [boto3 1.43.93](https://pypi.org/project/boto3/1.43.93/),
[Session client](https://docs.aws.amazon.com/boto3/latest/reference/core/session.html),
[Botocore Config](https://docs.aws.amazon.com/botocore/latest/reference/config.html).

## R03 — Root ownership và access test

**Decision**: Configuration giữ endpoint origin, bucket, root prefix, region/addressing option
và credential reference. Scope rules chỉ tương đối dưới root. Đổi root là config change cần
test lại; đổi include/exclude không cần. Access test chỉ HEAD bucket, list một object dưới root
và HEAD object nếu có. Empty collection success với `UNVERIFIED_EMPTY`; không write probe.

**Rationale**: F001 gate pin configuration version nhưng không pin scope; root trong config giữ
gate đúng và vẫn cho empty collection hợp lệ.

**Alternatives considered**: Root chỉ ở scope (có thể mở prefix chưa test); write sentinel
(vi phạm read-only); bắt empty collection fail (trái spec).

## R04 — Exact object path và scope

**Decision**: Root canonical là rỗng hoặc prefix không leading slash, đúng một trailing slash.
Reject absolute/NUL/dot-traversal/empty `//` segment. Relative path là exact decoded key suffix;
giữ case, Unicode, spaces/punctuation; không Unicode/filesystem/URL normalize. Deny thắng allow.

**Rationale**: S3 key là flat, case-sensitive Unicode; normalize quá mức có thể merge keys.

**Alternatives considered**: NFKC/casefold, basename, URL hoặc checksum identity.

**Primary reference**: [Amazon S3 object keys](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-keys.html).

## R05 — Pagination, completeness và dedupe

**Decision**: Explicit ListObjectsV2 loop, page size 1,000; require fresh continuation token,
reject repeated token, dedupe exact key, sort observations. Listing/token error hoặc >10,000
objects làm scan incomplete/failed. Mark in-scope identity present trước per-file read.

**Rationale**: Explicit complete envelope và present/inconclusive set ngăn false missing.

**Alternatives considered**: Implicit sequence/paginator; loose boolean; staging table.

**Primary reference**: [ListObjectsV2](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/paginator/ListObjectsV2.html).

## R06 — Conditional streaming checksum

**Decision**: HEAD candidate; full GET pin VersionId hoặc If-Match ETag. Stream một lần qua
SHA-256 vào seekable spool, kiểm byte count rồi inspect PDF. SHA-256 lowercase là canonical;
ETag/provider checksum/version chỉ là provenance. Read mismatch tạo issue, không tạo version.

**Rationale**: Full bytes cần cho provider-independent checksum và seekable PDF parsing. AWS
xác nhận multipart/encrypted ETag không nhất thiết là whole-object MD5.

**Alternatives considered**: ETag checksum; range-only parsing; materialize full bytes in RAM.

**Primary references**: [S3 integrity](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html),
[GetObject](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/get_object.html),
[hashlib](https://docs.python.org/3.12/library/hashlib.html).

## R07 — PDF technical inspector

**Decision**: Pin base `pypdf==6.18.1`; `PdfReader(strict=False)` trên seekable stream. Chỉ đọc
header/version, encryption, root/page count và optional regular title/author. Không decrypt,
extract text, XMP, page content, image hoặc writer. Classify `VALID`, `ENCRYPTED`, `INVALID`,
`CORRUPTED`, `UNREADABLE`; MIME mismatch là issue bổ sung.

**Rationale**: Pure Python, hỗ trợ Python 3.12, base package không thêm dependency trên Python
>=3.11. Best-effort mode tránh false-invalid nhưng forced structural probes vẫn lộ unreadable.

**Alternatives considered**: pikepdf/qpdf (native + mutation surface); PyMuPDF (native/broad,
license restrictive); pdfminer.six (text-extraction oriented).

**Primary references**: [pypdf](https://pypi.org/project/pypdf/),
[PdfReader API](https://pypdf.readthedocs.io/en/stable/modules/PdfReader.html),
[strict behavior](https://pypdf.readthedocs.io/en/stable/user/robustness.html).

## R08 — PoC resource guard

**Decision**: Reuse F001 deadline/two-attempt policy, process sequentially, cap candidate at
100 MiB và listing at 10,000 objects. Spool keeps a small prefix in RAM then spills to disk.
File cap creates `FILE_TOO_LARGE` + inconclusive presence; collection cap prevents publication.

**Rationale**: Guard nhỏ nhất chống unbounded disk/time mà không thêm concurrency/resume/tuning.

**Alternatives considered**: Không cap; global byte budget; concurrent multipart downloads.

## R09 — Identity, fingerprint và inconclusive result

**Decision**: Stable ID = tenant + source + `FILE` + exact path; legacy PostgreSQL hash không
đổi. Fingerprint gồm checksum/status, size, declared/detected type, validation và PDF properties;
loại timestamps, last-modified, ETag, VersionId. Checksum unavailable không tự kết luận
unchanged/changed: existing version giữ nguyên, issue/presence vẫn ghi; initial asset có thể tạo
v1 checksum-null nếu identity/metadata đủ.

**Rationale**: Path là identity; checksum là content evidence. Tách hai khái niệm giữ duplicate
content và idempotent versioning đúng.

**Alternatives considered**: ETag/mtime fingerprint; checksum identity; version mỗi read lỗi.

## R10 — Expand/backfill persistence

**Decision**: `f002_0002_pdf_collection` không drop F001 data. Widen source/asset checks; common
configuration thêm discriminator + file payload, giữ nullable legacy PostgreSQL columns; scope
thêm discriminator. Reuse run/asset/version tables, thêm validation/status provenance và một
`asset_issues` table.

**Rationale**: Operation FK cần common configuration header; MetadataVersion JSONB đã phù hợp.
Issue table hỗ trợ no-asset race, unchanged-run issue và run/path provenance.

**Alternatives considered**: File registry/version tables riêng; subtype tables; drop legacy;
issue chỉ trong version/run summary.

## R11 — Atomic complete snapshot

**Decision**: Connector tạo `DiscoveryScan`; application chỉ dựng typed
`CompleteDiscoverySnapshot`. Một transaction verify pinned input, dedupe, upsert, insert
versions/issues, change status, mark eligible missing, update source/run. Present/inconclusive
identities không bị missing. Failure rollback về snapshot trước.

**Rationale**: Mở rộng publication F001 và làm completeness không thể bị bỏ quên.

**Alternatives considered**: Commit từng file; snapshot/staging table; loose complete boolean.

## R12 — Connector registry, credential và queue

**Decision**: Application connector registry dispatch theo source type. Credential resolver
nhận source type + reference và trả typed ephemeral credential. Queue v1.0 giữ exact wire shape.

**Rationale**: Registry là thay đổi nhỏ nhất để bỏ hardwired PostgreSQL; queue đã provider-neutral.

**Alternatives considered**: `isinstance` xuyên use case; queue/worker riêng; message thêm
provider/config; adapter tự resolve secret.

## R13 — Public API compatibility

**Decision**: Giữ `/api/v1` PostgreSQL-only byte-for-byte. Publish shared `/api/v2` với closed
discriminated unions `POSTGRESQL|PDF_COLLECTION` và `TABLE|VIEW|PDF_DOCUMENT`; v1 chỉ trả
PostgreSQL rows, v2 trả mọi supported type. Cùng application/repository phía dưới.

**Rationale**: Nới literal/nested shape v1 phá strict list consumers. v2 là generic, không phải
PDF-only endpoint family.

**Alternatives considered**: Same-path v1.1; version header negotiation; PDF-only routes.

## R14 — Fixture và verification

**Decision**: Một pinned MinIO acceptance service và small synthetic gold bucket; connector
credential chỉ list/get, seed credential tách riêng. Pagination/repeated token/mid-read race dùng
fake. Toàn bộ F001 tests giữ expectation, gồm golden PostgreSQL UUID/fingerprint.

Representative image là `minio/minio:RELEASE.2025-09-07T16-13-09Z`; MinIO chỉ là acceptance
fixture, không phải production recommendation.

**Rationale**: Một real vertical path chứng minh adapter; deterministic fakes phủ edge cases
nhanh, phù hợp ưu tiên sản phẩm đầu ra.

**Alternatives considered**: Production AWS/IAM/TLS; large dataset; fake-only E2E; rewrite F001.

**Primary references**: [MinIO container guidance](https://min.io/docs/minio/container/index.html),
[official MinIO releases](https://github.com/minio/minio/releases).

## Resolution Summary

Không còn unknown cần quyết định. Deferred: production IAM/TLS/provider matrix, Google Drive,
scheduler/cancellation, HA/load tuning, multipart parallelism, resume, dashboards/runbooks,
antivirus, OCR/content/LLM và ProcessingPlan/Layer 2–5 handoff.
