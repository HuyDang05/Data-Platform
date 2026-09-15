# Feature Specification: F002 — Discover PDF/File Collection Source

**Feature Branch**: `main` (nhánh hiện tại; không có hook tạo nhánh cho lần specify này)

**Feature ID**: `F002`

**Feature Directory**: `specs/003-discover-pdf-collection`

**Created**: 2026-09-15

**Status**: Draft

**Input**: User description: "Đặc tả F002 cho discovery tập tài liệu PDF; ưu tiên nghiệp vụ,
logic chính và sản phẩm đầu ra, đồng thời giảm các hạng mục môi trường, hỗ trợ, hardening
security, timeout và vận hành ngoại vi."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

F002 là vertical slice thứ hai của **Layer 1 — Connectivity & Metadata Intelligence**. M01
Source Registry & Connection Manager sở hữu source và operation workflow; M02 Connector
Engine, M04 Technical Metadata Collector và M05 Metadata Normalizer phối hợp tạo kết quả.
Mục tiêu nghiệp vụ là cho Data Engineer đi hết luồng:

```text
Register PDF Collection Source
→ Test Read Access
→ Configure File Scope
→ Start Asynchronous Discovery
→ Collect File/PDF Technical Metadata
→ Normalize Canonical Data Assets
→ Detect Added/Unchanged/Changed/Missing Files
→ View Assets and Versions
```

F002 mở rộng đúng Source Registry, operation run và canonical catalog của F001. Feature không
tạo registry, state machine, asset store hoặc endpoint family độc lập cho file. F002 chỉ nhận
biết file và đặc tính kỹ thuật PDF; không đọc hiểu nội dung, OCR, chunk, embedding hay gọi LLM.

### Baseline tương thích với code hiện tại

- F001 hiện có source lifecycle `DRAFT/ACTIVE`, health `UNKNOWN/HEALTHY/UNHEALTHY`, immutable
  configuration/scope version và connection-test gate theo configuration version.
- Operation hiện có hai loại connection test/discovery, pin configuration/scope, dùng
  idempotency key, chặn run cạnh tranh và chỉ có `QUEUED → RUNNING → SUCCEEDED|FAILED`.
- Canonical catalog hiện định danh asset bằng tenant + source + external identity, tạo version
  khi fingerprint đổi, giữ version khi không đổi và dùng `ACTIVE/NOT_OBSERVED` thay cho xóa.
- F002 MUST mở rộng các tập loại/configuration/identity/metadata hiện đang đặc thù PostgreSQL
  theo hướng tương thích ngược; hành vi F001 và dữ liệu table/view đã công bố không được đổi.

## User Scenarios & Testing *(mandatory)*

Mã đầy đủ khi truy vết xuyên feature có dạng `F002/US1`, `F002/FR-001` và `F002/AC-001`.

### User Story 1 - Đăng ký và cấu hình collection PDF (Priority: P1)

**ID**: US1

Là Data Engineer, tôi muốn đăng ký một collection bằng logical location, credential reference
và file scope để platform biết chính xác tập tài liệu được phép quan sát.

**Why this priority**: Source có định danh và boundary rõ là đầu vào bắt buộc cho mọi bước
access test, discovery, versioning và provenance phía sau.

**Independent Test**: Đăng ký source từ dữ liệu hợp lệ và đọc lại source trước khi kết nối;
xác nhận source ở trạng thái nháp, giữ configuration/scope version và không chứa secret.

**Acceptance Scenarios**:

1. **AC-001 — Đăng ký hợp lệ. Given** tên, collection location, root path, credential
   reference và ít nhất một include rule hợp lệ, **When** đăng ký, **Then** Source Registry
   hiện có tạo đúng một source `DRAFT/UNKNOWN` với stable ID, configuration version 1 và
   scope version 1.
2. **AC-002 — Input không hợp lệ hoặc chứa secret. Given** request thiếu logical location,
   root path/include rule hoặc chứa access key, secret key, password hay token trực tiếp,
   **When** đăng ký, **Then** toàn bộ request bị từ chối và không tạo state một phần.
3. **AC-003 — Trùng logical source. Given** tenant đã có cùng source name hoặc cùng logical
   collection location, **When** đăng ký lại, **Then** nhận conflict và không có duplicate;
   tenant khác vẫn có thể đăng ký cùng location.
4. **AC-004 — Scope deny thắng allow. Given** root `policies/`, include `**/*.pdf` và exclude
   `private/**`, **When** đánh giá scope, **Then** file PDF hợp lệ dưới root được chọn, còn
   mọi object trong `private/` hoặc ngoài root không được đọc hay tạo asset.

---

### User Story 2 - Kiểm tra quyền đọc collection (Priority: P1)

**ID**: US2

Là Data Engineer, tôi muốn kiểm tra location và quyền list/read của configuration hiện tại để
chỉ discovery source thực sự truy cập được.

**Why this priority**: Access test là gate nghiệp vụ ngăn run tốn công hoặc tạo kết luận sai từ
configuration/credential không dùng được.

**Independent Test**: Chạy test với collection tồn tại, không tồn tại và credential thiếu
quyền; quan sát run và source health mà không chạy full discovery.

**Acceptance Scenarios**:

1. **AC-005 — Access test thành công. Given** collection tồn tại và credential có quyền
   list/read cần thiết, **When** test access, **Then** run kết thúc `SUCCEEDED`, source trở
   thành `ACTIVE/HEALTHY` cho configuration version đó và nguồn không bị thay đổi.
2. **AC-006 — Location hoặc quyền không hợp lệ. Given** collection không tồn tại, credential
   không resolve được hoặc không có quyền list/read, **When** test, **Then** run `FAILED` với
   lỗi phù hợp, source không đủ điều kiện discovery và hệ thống không yêu cầu quyền write/delete.
3. **AC-007 — Configuration thay đổi. Given** source từng test thành công, **When** logical
   connection configuration hoặc credential reference đổi, **Then** tạo configuration version
   mới, source về `DRAFT/UNKNOWN` và phải test lại; scope-only change không vô hiệu access test.

---

### User Story 3 - Discovery và xem technical metadata PDF (Priority: P1)

**ID**: US3

Là Data Engineer, tôi muốn khởi chạy discovery bất đồng bộ và xem mỗi file trong scope dưới
dạng canonical DataAsset để biết tài liệu nào tồn tại, nằm ở đâu và có đặc tính kỹ thuật gì.

**Why this priority**: Đây là sản phẩm đầu ra chính chứng minh Layer 1 không bị khóa vào nguồn
cấu trúc và cung cấp catalog đầu vào cho F004.

**Independent Test**: Trên gold collection, start discovery, theo dõi run tới terminal rồi so
asset list/detail và run summary với expectation mà không thực hiện rediscovery.

**Acceptance Scenarios**:

1. **AC-008 — Chấp nhận discovery. Given** source `ACTIVE/HEALTHY`, access test còn hợp lệ
   cho current configuration và scope hợp lệ, **When** yêu cầu discovery, **Then** nhận run ID
   trước khi hoàn tất; run pin đúng source, configuration version và scope version.
2. **AC-009 — Metadata đúng. Given** gold collection trong scope, **When** discovery hoàn
   chỉnh, **Then** 100% PDF candidate có canonical path, name, size, declared/detected type,
   checksum cùng thuật toán, source timestamps/version properties và validation status đúng
   theo gold expectation.
3. **AC-010 — PDF technical properties. Given** PDF hợp lệ nhiều trang, scanned PDF và PDF
   có document metadata, **When** discovery, **Then** file trở thành asset; PDF version, page
   count, encrypted/corrupted flags được ghi khi xác định an toàn, còn text layer không bị
   diễn giải thành nội dung trích xuất.
4. **AC-011 — Truy vấn kết quả. Given** run thành công, **When** xem run, asset list/detail và
   version history, **Then** Data Engineer lọc được theo source, asset type, observation status
   và validation status, đồng thời xem checksum, technical metadata, issue và provenance.
5. **AC-012 — Không xử lý nội dung. Given** discovery hoàn tất, **When** kiểm tra mọi output
   F002, **Then** không có extracted/OCR text, page content, chunk, embedding, semantic summary,
   classification hoặc LLM result.

---

### User Story 4 - Cô lập lỗi theo từng file (Priority: P1)

**ID**: US4

Là Data Steward, tôi muốn biết file nào encrypted, corrupted hoặc giả PDF mà vẫn nhận được
kết quả của các file tốt trong collection.

**Why this priority**: Một collection doanh nghiệp thực tế thường có file lỗi; bỏ cả snapshot
vì một file sẽ làm feature mất giá trị, còn bỏ qua im lặng làm catalog không đáng tin.

**Independent Test**: Chạy discovery trên collection gồm valid, encrypted, corrupted, fake
PDF và non-PDF; xác nhận issue/status và tổng hợp mà không cần thay đổi file giữa hai run.

**Acceptance Scenarios**:

1. **AC-013 — Encrypted PDF. Given** password-protected PDF có đủ metadata nền, **When**
   discovery, **Then** tạo asset với encrypted status, không thử giải mã và run vẫn có thể
   thành công kèm warning.
2. **AC-014 — Corrupted/fake PDF. Given** corrupted PDF hoặc `.pdf` không có cấu trúc PDF
   hợp lệ, **When** discovery, **Then** tạo asset nếu còn đủ identity/metadata quan sát, đánh
   dấu invalid/corrupted và gắn per-file issue; không trình bày file như PDF hợp lệ.
3. **AC-015 — Non-PDF. Given** object không phải PDF trong collection chỉ-PDF, **When**
   discovery, **Then** object không tạo PDF asset và được tính `skipped`.
4. **AC-016 — File biến mất giữa scan. Given** object đã được list nhưng biến mất trước khi
   thu đủ metadata, **When** run tiếp tục, **Then** ghi issue cho path, giữ kết quả file khác
   và không dùng sự cố này làm bằng chứng missing sai.
5. **AC-017 — Collection scan không hoàn chỉnh. Given** listing bị lỗi hoặc không thể xác
   nhận đã duyệt hết scope, **When** run kết thúc, **Then** run `FAILED`, không công bố snapshot
   một phần và snapshot thành công trước vẫn giữ nguyên.

---

### User Story 5 - Phát hiện file không đổi và thay đổi (Priority: P1)

**ID**: US5

Là Data Engineer, tôi muốn rediscovery giữ nguyên asset khi file không đổi và tạo đúng version
khi content/technical metadata có ý nghĩa thay đổi.

**Why this priority**: Identity và version đúng là điều kiện để downstream chỉ xử lý tài liệu
thực sự mới hoặc đổi, không lặp việc vô ích.

**Independent Test**: Chạy cùng fixture hai lần, sau đó thay nội dung một PDF tại cùng path và
chạy lần ba; so asset IDs, checksum, fingerprints, versions và diff.

**Acceptance Scenarios**:

1. **AC-018 — Unchanged rerun. Given** collection không đổi, **When** discovery lại, **Then**
   giữ 100% asset IDs/checksums/fingerprints, tạo 0 duplicate asset và 0 version mới; provenance
   quan sát mới vẫn được ghi.
2. **AC-019 — Content đổi cùng path. Given** PDF đã có asset và content tại cùng canonical
   path đổi, **When** rediscovery, **Then** giữ asset ID, đổi checksum/fingerprint, tạo đúng một
   metadata version mới và diff nêu các thuộc tính thay đổi.
3. **AC-020 — Last-modified-only change. Given** source timestamp đổi nhưng bytes và technical
   metadata có ý nghĩa không đổi, **When** rediscovery, **Then** không tạo content/metadata
   version thừa.
4. **AC-021 — Duplicate content khác path. Given** hai PDF có checksum giống nhau nhưng path
   khác nhau, **When** discovery, **Then** tạo hai asset; có thể nêu duplicate-content signal
   nhưng không merge, xóa hoặc đổi identity.

---

### User Story 6 - Theo dõi file biến mất và xuất hiện lại (Priority: P2)

**ID**: US6

Là Data Steward, tôi muốn biết file từng được catalog nhưng không còn quan sát được, đồng thời
giữ lịch sử để truy nguyên và phục hồi identity nếu file xuất hiện lại.

**Why this priority**: Missing state hoàn thiện bức tranh thay đổi collection nhưng chỉ có ý
nghĩa sau khi discovery cơ bản đã đáng tin.

**Independent Test**: Xóa một PDF đã biết, discovery hoàn chỉnh, sau đó khôi phục đúng path và
discovery lại; kiểm tra status, history và identity.

**Acceptance Scenarios**:

1. **AC-022 — File missing. Given** PDF thuộc cùng effective scope từng `ACTIVE`, **When**
   complete discovery mới không còn thấy path đó, **Then** asset thành `NOT_OBSERVED`, không
   hard-delete, giữ current version và ghi run phát hiện thiếu.
2. **AC-023 — File xuất hiện lại. Given** asset `NOT_OBSERVED`, **When** file xuất hiện tại
   cùng canonical path, **Then** asset cũ trở lại `ACTIVE`; nếu fingerprint không đổi thì không
   có version mới, nếu đổi thì áp dụng AC-019.
3. **AC-024 — Scope hoặc run không đủ bằng chứng. Given** file bị loại chỉ vì scope version
   mới hoặc run thất bại/incomplete, **When** kết thúc run, **Then** observation status và
   snapshot hiện hành của asset không bị đổi thành missing.

---

### User Story 7 - Ngăn discovery trùng và cạnh tranh (Priority: P2)

**ID**: US7

Là Data Engineer, tôi muốn request lặp hoặc đồng thời không tạo nhiều run cạnh tranh trên cùng
source để kết quả catalog có một thứ tự công bố rõ ràng.

**Why this priority**: Quy tắc này bảo vệ tính xác định của snapshot và tái sử dụng nền F001.

**Independent Test**: Gửi lại cùng key và gửi key khác trong khi run đang active; xác nhận chỉ
một logical run được chạy và terminal result không thay đổi ngược.

**Acceptance Scenarios**:

1. **AC-025 — Idempotency và concurrency. Given** một request đã được chấp nhận hoặc source
   có discovery `QUEUED/RUNNING`, **When** request tương đương được gửi lại, **Then** trả cùng
   logical/active run; key cũ dùng cho input đã đổi bị conflict và không tạo run cạnh tranh.

### Edge Cases

- Empty collection tạo complete snapshot với 0 candidate; chỉ các asset thực sự thuộc cùng
  effective scope mới có thể chuyển `NOT_OBSERVED`.
- Nested path sâu, Unicode, khoảng trắng, ký tự đặc biệt và uppercase `.PDF` được canonicalize
  ổn định mà không làm mất path identity; `a/report.pdf` và `b/report.pdf` là hai asset.
- File không extension nhưng detected type là PDF là PDF candidate; `.pdf` giả hoặc declared
  type sai được biểu diễn bằng validation status/issue, không được tin chỉ theo extension/header.
- Zero-byte, encrypted, corrupted, scanned/image-only và multi-page PDF không kích hoạt OCR hay
  content extraction; khả năng đọc technical metadata quyết định asset/issue có thể tạo.
- ETag hoặc storage version ID là source property/provenance, không mặc định là content hash.
  Checksum unavailable tạo issue và không được giả lập một checksum đáng tin cậy.
- File đổi trong lúc scan hoặc mất sau list không được dùng để tạo version/missing không chắc
  chắn; asset hiện hành được giữ nếu observation chưa hoàn chỉnh.
- Move/rename không có stable source identity đáng tin được biểu diễn là old path missing và
  new path added; F002 không suy luận rename thông minh.
- Hai run đồng thời, page token lặp hoặc object xuất hiện lặp trong listing không được tạo
  duplicate asset/count. Collection quá lớn chỉ bị giới hạn theo policy được chốt ở plan.

## Requirements *(mandatory)*

### Functional Requirements

#### Source Registry và access gate

- **FR-001**: Source Registry hiện có MUST hỗ trợ source type biểu diễn PDF/file collection và
  giữ stable source ID, tenant, lifecycle, health, current configuration/scope version cùng run
  pointers như F001. *(AC-001, AC-007)*
- **FR-002**: Registration MUST nhận non-secret logical collection location, root path,
  credential reference, scope và optional business description/owner. *(AC-001)*
- **FR-003**: Logical source uniqueness MUST được đánh giá trong tenant theo source type và
  canonical collection location; duplicate MUST không tạo state mới. *(AC-003)*
- **FR-004**: Configuration change MUST tạo immutable next version, đưa source về
  `DRAFT/UNKNOWN` và vô hiệu gate của version cũ; scope-only change MUST chỉ tạo scope version
  mới. *(AC-007)*
- **FR-005**: Access test MUST là operation quan sát được, kiểm tra location/collection tồn tại,
  credential resolve được và có quyền list/read tối thiểu mà không quét/parse toàn collection.
  *(AC-005, AC-006)*
- **FR-006**: Chỉ successful access test cho current configuration version mới MUST cho phép
  discovery; failure MUST cập nhật health mà không xóa source/history. *(AC-005–AC-007)*
- **FR-007**: F002 MUST tái sử dụng registry, run và catalog behavior F001; mọi public behavior
  PostgreSQL hiện có MUST tiếp tục tương thích. *(AC-001, AC-008, AC-011)*

#### File scope

- **FR-008**: Scope MUST có root path và ít nhất một include rule, đồng thời MAY có exclude
  rules và PDF-only policy. *(AC-001, AC-004)*
- **FR-009**: Scope matching MUST dùng canonical relative path; exclude MUST thắng include và
  mọi path ngoài root MUST bị loại trước khi đọc content. *(AC-004)*
- **FR-010**: Scope version MUST bất biến và mỗi discovery run MUST pin đúng version dùng để
  chọn file. *(AC-008)*
- **FR-011**: Object ngoài scope MUST không tạo DataAsset, issue chứa metadata nhạy cảm hay
  khiến discovery tự mở rộng sang prefix/location khác. *(AC-004, AC-015)*
- **FR-012**: PDF candidate policy MUST xét extension và detected/declared type đủ để nhận biết
  PDF không extension, uppercase extension, fake extension và MIME mismatch. *(AC-009,
  AC-014, AC-015)*

#### Discovery workflow và snapshot

- **FR-013**: Discovery MUST chạy ngoài request tương tác và trả run reference ngay khi được
  chấp nhận. *(AC-008)*
- **FR-014**: DiscoveryRun MUST pin tenant, source, configuration version, scope version,
  request identity, timestamps và correlation context tại thời điểm tạo. *(AC-008, AC-025)*
- **FR-015**: Run MUST tái sử dụng `QUEUED → RUNNING → SUCCEEDED|FAILED`; terminal result MUST
  không chuyển ngược và không cần thêm state mới cho warning. *(AC-008, AC-017, AC-025)*
- **FR-016**: Cùng idempotency key và logical input MUST trả cùng run; key dùng lại với input
  khác MUST conflict; một source chỉ có tối đa một active discovery. *(AC-025)*
- **FR-017**: Worker MUST list object trong scope, thu metadata và đọc lượng byte tối thiểu cần
  cho checksum/technical validation; MUST không upload, overwrite, move hoặc delete nguồn.
  *(AC-005, AC-009, AC-012)*
- **FR-018**: Chỉ complete, internally consistent scan mới MUST được công bố atomically và mới
  được dùng cho missing detection. *(AC-017, AC-022, AC-024)*
- **FR-019**: Failed/incomplete run MUST không thay current snapshot, current versions hoặc
  observation status đã công bố. *(AC-017, AC-024)*
- **FR-020**: Run summary MUST phân biệt tối thiểu total examined, in-scope candidates, added,
  unchanged, changed, reactivated, missing, skipped non-PDF, warning/invalid và failed items;
  mỗi object/path chỉ được tính một lần trong nhóm kết quả phù hợp. *(AC-009, AC-015,
  AC-018–AC-024)*

#### Technical metadata và PDF validation

- **FR-021**: Mỗi object quan sát trong scope MUST có canonical relative path/object key và
  display name; canonical location MUST không chứa signed/ephemeral access parameter.
  *(AC-009)*
- **FR-022**: Observation MUST giữ size bytes, extension, declared type, detected type hoặc
  validation result, source last-modified, storage version ID/ETag nếu có và observation time.
  *(AC-009)*
- **FR-023**: Mọi file trong checksum policy MUST có stable content checksum kèm algorithm;
  ETag MUST không được coi là checksum nếu nguồn không bảo đảm semantics đó. *(AC-009,
  AC-018–AC-021)*
- **FR-024**: Nếu checksum không thể xác định đáng tin cậy, result MUST nêu
  `CHECKSUM_UNAVAILABLE`; MUST không tạo giá trị giả hoặc kết luận content unchanged chỉ từ
  ETag/last-modified. *(AC-016, AC-020)*
- **FR-025**: Technical validation MUST phân biệt valid PDF, encrypted/password-protected,
  corrupted/unreadable, MIME mismatch và unsupported/non-PDF. *(AC-010, AC-013–AC-015)*
- **FR-026**: PDF format version và page count SHOULD được lưu khi xác định an toàn; embedded
  title/author MAY được lưu như technical document property nhưng không phải điều kiện thành
  công. *(AC-010)*
- **FR-027**: F002 MUST NOT tạo extracted/OCR text, page content, layout/table/image extraction,
  chunks, embeddings, summary, entity, classification hoặc LLM output. *(AC-012)*

#### Canonical identity và versioning

- **FR-028**: Mỗi PDF candidate có đủ stable location metadata MUST ánh xạ thành một canonical
  DataAsset loại document/PDF, kể cả encrypted hoặc invalid/corrupted candidate; non-PDF bị
  skip không được trình bày như PDF asset. *(AC-009, AC-013–AC-015)*
- **FR-029**: Stable asset identity MUST dựa trên tenant, source và canonical location, không
  dựa riêng filename, checksum, ETag hay display name. *(AC-019, AC-021–AC-023)*
- **FR-030**: Hai canonical paths khác nhau MUST là hai asset dù cùng filename/checksum; F002
  MUST không tự merge hoặc deduplicate asset. *(AC-021)*
- **FR-031**: Canonical file metadata MUST chứa source-independent fields và cô lập các
  storage-specific properties để downstream không phụ thuộc provider cụ thể. *(AC-009,
  AC-011)*
- **FR-032**: Fingerprint MUST được tính từ canonical technical metadata có ý nghĩa, gồm
  checksum/algorithm, size, type/validation và PDF properties áp dụng; MUST loại observation
  timestamps, run ID và source timestamp/ETag biến động không chứng minh content đổi.
  *(AC-018–AC-020)*
- **FR-033**: Unchanged rediscovery MUST giữ asset ID, checksum, fingerprint và current version,
  tạo 0 duplicate/version thừa nhưng cập nhật last-observed/provenance. *(AC-018, AC-020)*
- **FR-034**: Content hoặc canonical technical metadata có ý nghĩa đổi tại cùng path MUST giữ
  asset ID và tạo đúng một immutable next MetadataVersion. *(AC-019)*
- **FR-035**: Version mới MUST trỏ predecessor, creating run và structured diff; diff MUST nêu
  tối thiểu content/checksum, size, MIME/validation, PDF version, page count và encryption state
  khi các giá trị tương ứng đổi. *(AC-019)*
- **FR-036**: Complete discovery không thấy asset `ACTIVE` thuộc cùng effective scope MUST đổi
  nó thành `NOT_OBSERVED` mà không hard-delete identity/version history. *(AC-022)*
- **FR-037**: Quan sát lại cùng canonical path MUST tái sử dụng asset cũ và chuyển `ACTIVE`;
  chỉ tạo version nếu fingerprint mới khác. *(AC-023)*
- **FR-038**: Scope exclusion hoặc incomplete observation MUST không được diễn giải là source
  deletion. *(AC-016, AC-024)*

#### Per-file issues và khả năng xem kết quả

- **FR-039**: Lỗi của một file MUST được cô lập thành issue khi collection vẫn list đầy đủ;
  các asset hợp lệ khác MUST vẫn được công bố. *(AC-013–AC-016)*
- **FR-040**: Per-file issue MUST có stable code, safe message, source/run/path reference,
  timestamp và retryability khi có ý nghĩa. *(AC-013–AC-016)*
- **FR-041**: Issue codes tối thiểu MUST phân biệt `UNSUPPORTED_FILE_TYPE`, `MIME_MISMATCH`,
  `INVALID_PDF`, `ENCRYPTED_PDF`, `CORRUPTED_PDF`, `CHECKSUM_UNAVAILABLE`, `FILE_READ_ERROR`
  và `FILE_DISAPPEARED_DURING_SCAN`; policy limit MAY bổ sung `FILE_TOO_LARGE`. *(AC-013–AC-016)*
- **FR-042**: Data Engineer MUST xem run summary, lọc asset theo source/type/status/validation,
  xem detail, current metadata, issue, checksum, provenance, version history và diff trong tenant.
  *(AC-011)*

#### Bất biến nền tối thiểu

- **FR-043**: Source, run, asset, version và issue MUST thuộc cùng tenant; query/mutation MUST
  không lộ tài nguyên tenant khác. *(AC-001, AC-003, AC-011)*
- **FR-044**: Persisted/public/workflow data MUST chỉ giữ credential reference; plaintext secret
  và signed URL có secret MUST không xuất hiện trong kết quả hay canonical location. *(AC-002,
  AC-005, AC-009)*
- **FR-045**: Mỗi DataAsset/MetadataVersion MUST truy được về tenant, source, discovery run,
  configuration version, scope version và thời điểm quan sát áp dụng. *(AC-008, AC-011,
  AC-019, AC-022)*
- **FR-046**: F002 MUST giữ một execution boundary hữu hạn và error contract an toàn đã có từ
  F001; con số timeout/retry, capacity tuning và hardening nâng cao không phải outcome nghiệp
  vụ của spec này. *(AC-006, AC-017)*

### Domain Concepts

- **PDF collection source**: Logical file/object collection trong một tenant, được nhận diện
  bởi source type và canonical collection location; không đồng nhất với provider SDK object.
- **Collection configuration version**: Immutable snapshot của non-secret location/options và
  credential reference. Đổi configuration cần access test lại.
- **File scope version**: Immutable root/include/exclude/PDF policy; deny thắng allow. Scope
  change không tự chứng minh file nguồn bị mất.
- **File technical observation**: Provider-specific fact một run nhìn thấy trước normalization,
  gồm location, source properties, checksum result và PDF validation result.
- **Canonical document asset**: Provider-independent identity của một file tại canonical path;
  source-specific properties được cô lập nhưng không bị mất.
- **Content checksum**: Dấu xác nhận bytes theo thuật toán công bố; không thay thế path identity.
- **Metadata fingerprint**: Dấu của canonical technical state có ý nghĩa để quyết định version.
- **Complete collection snapshot**: Tập observation đã duyệt hết effective scope và đủ tin cậy
  để publish/missing detection.
- **Per-file issue**: Vấn đề cục bộ không nhất thiết phủ định completeness của collection scan.

### Key Entities *(include if feature involves data)*

- **RegisteredSource**: Source Registry entity dùng chung F001/F002, giữ source type, stable ID,
  tenant, lifecycle/health, current versions và latest operation references.
- **SourceConfiguration**: Immutable non-secret location/options và credential reference của
  một PDF collection source.
- **DiscoveryScope**: Immutable root/include/exclude/PDF policy và fingerprint.
- **OperationRun**: Connection-test/discovery history với pinned versions, state, request
  identity, provenance, summary hoặc safe error.
- **FileObservation**: Kết quả kỹ thuật tạm của một listed object; không phải public canonical
  contract và không bắt buộc lưu dài hạn.
- **DataAsset**: Stable canonical identity của file/document cùng current fingerprint/version,
  first-seen/last-observed và observation status.
- **MetadataVersion**: Immutable snapshot của technical metadata, checksum, validation/PDF
  properties, predecessor, diff và creating-run provenance.
- **AssetIssue**: Warning/error gắn với source/run/path và asset nếu asset đã xác định được.

### Identity and Versioning Rules

1. `tenant + source + canonical relative path` xác định file asset; checksum chỉ mô tả content.
2. Canonicalization phải cho cùng source location cùng một identity qua các run, nhưng không
   gộp hai path khác nhau hoặc làm mất Unicode/ký tự hợp lệ.
3. Same path + same fingerprint: cập nhật observation/provenance, không tạo version.
4. Same path + different fingerprint: giữ asset, tạo immutable next version và diff.
5. Old path absent + new path present: missing + added, trừ khi tương lai có source identity
   đáng tin; checksum giống nhau một mình không đủ suy luận rename.
6. `NOT_OBSERVED` + same path present: reactivate; version chỉ đổi khi fingerprint đổi.
7. Chỉ complete scan của effective scope mới được quyền tạo missing transitions.

### State and Error Behavior

#### Source và run

```text
Register                     Successful current-config access test
  └─> DRAFT / UNKNOWN ─────────────────────────────────────> ACTIVE / HEALTHY

Connection config changed: any state ──────────────────────> DRAFT / UNKNOWN
Failed current-config test: ACTIVE / any health ───────────> ACTIVE / UNHEALTHY
Successful retest: DRAFT|ACTIVE / any health ──────────────> ACTIVE / HEALTHY

Operation: QUEUED → RUNNING → SUCCEEDED
                         └──→ FAILED
```

`SUCCEEDED` có thể mang warning/item-failure counts nếu collection scan vẫn complete. F002
không thêm user cancellation state. Collection-level errors tiếp tục dùng nhóm F001:
`CONFIG_ERROR`, `AUTH_ERROR`, `PERMISSION_ERROR`, `NOT_FOUND`, `CONFLICT`,
`DEPENDENCY_UNAVAILABLE`, `METADATA_COLLECTION_ERROR`, `INTERNAL_ERROR`. Error luôn là safe
business error; chi tiết provider/raw stack không phải public result.

#### Asset observation

```text
First complete observation → ACTIVE
Observed unchanged/changed → ACTIVE
Absent from complete scan  → NOT_OBSERVED
Observed at same path later→ ACTIVE
Failed/incomplete scan     → no current-status change
Excluded by newer scope    → no missing transition
```

### Partial Failure Policy

- **Item-level**: Listing complete nhưng một file không đọc/checksum/validate được. Run tiếp
  tục, issue được ghi, asset tối thiểu được tạo hoặc giữ nếu stable identity đủ; summary phản
  ánh warning/failed item.
- **Collection-level**: Không list hết effective scope, không pin/đọc được configuration/scope,
  hoặc không thể công bố atomically. Run thất bại; không publish partial snapshot và không
  đánh dấu missing.
- **Race với nguồn**: File mất/đổi giữa list và read là item issue; không kết luận unchanged,
  changed hay missing nếu evidence cho file chưa nhất quán.
- **Snapshot safety**: Version/asset hợp lệ của run thành công trước luôn đọc được sau run lỗi.

### Business Output Contract

- Layer 1 là owner/producer của source, operation run, canonical DataAsset, MetadataVersion và
  AssetIssue. Data Engineer/Data Steward là người dùng hiện tại; F004 là consumer tương lai.
- Public contract MUST có version và mở rộng tương thích để phân biệt PostgreSQL table/view với
  PDF document; consumer cũ không được nhận shape mơ hồ hoặc silently reinterpret data.
- Run result ban đầu chỉ là reference; result cuối gồm terminal state, pinned versions, summary
  hoặc error. Asset result gồm identity, technical metadata, checksum, validation, current
  version/status, issues và provenance.
- F002 chưa phát hành payload file hay ProcessingPlan cho Layer 2–5. F004 có thể dùng asset
  identity/version để chọn file cần parse nhưng không nhận extracted content từ F002.

### In Scope

- Đăng ký/list/detail PDF collection source bằng shared Source Registry behavior.
- Non-secret collection configuration, credential reference và versioning.
- Read-only access test làm gate cho discovery.
- Root/include/exclude/PDF scope và scope version.
- Async discovery, idempotency/concurrency và complete-snapshot publication.
- File metadata, content checksum và minimal technical PDF validation.
- Canonical document DataAsset, stable path identity, fingerprint, version và diff.
- Added/unchanged/changed/reactivated/missing behavior và run summary.
- Per-file issue cho encrypted/corrupted/invalid/unreadable/checksum cases.
- Asset/run/version queries và provenance đủ cho Data Engineer/Data Steward, F004 tương lai.
- Các bất biến bắt buộc: read-only, credential reference, tenant isolation và không LLM/content
  extraction. Verification tập trung domain/contract và gold-collection vertical flow.

### Out of Scope

- Text extraction, OCR, layout/table/image extraction, chunking, embedding, vector index,
  semantic search, summary, entity/PII extraction, classification hoặc LLM processing.
- Upload, download UI, sửa, move, rename hoặc delete source file; antivirus/malware scanning,
  thumbnails, merge/deduplicate content hay intelligent rename detection.
- File format ngoài PDF dưới dạng supported asset; historical object-version discovery; Google
  Drive hoặc tuyên bố hỗ trợ mọi file provider.
- ProcessingPlan, OpenMetadata publication, full ingestion và logic nghiệp vụ Layer 2–5.
- Scheduled discovery, user cancellation, dashboard/alert/SLA/runbook mới, production capacity
  tuning, exact timeout/retry/checksum/concurrency thresholds và operational hardening mở rộng.
- Thiết lập lại F000 environment, dependency installation, deployment/support task hoặc chọn
  storage/PDF/checksum library trong bước specify.

### Dependencies

- F000 cung cấp runtime API/worker, operational database, queue, migration, error/log foundation
  và môi trường local đã hoạt động; F002 không làm lại bootstrap.
- F001 cung cấp shared Source Registry behavior, connection-test/discovery run, credential
  reference, scope/version/idempotency foundation, canonical asset/version/diff và tenant rules.
- Một representative read-only object collection (có thể là S3-compatible) và gold PDF fixture
  có expectation được version hóa.
- F002 không phụ thuộc F003–F008. F004 phụ thuộc output F002 nhưng không mở rộng scope F002.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Data Engineer hoàn thành register → test access → discover → view assets trên
  gold collection trong một walkthrough dưới 10 phút và không nhập plaintext credential vào
  registration data.
- **SC-002**: 100% registration case thiếu boundary bắt buộc, chứa plaintext secret hoặc trùng
  logical source bị từ chối với 0 partial/duplicate source.
- **SC-003**: 100% access-test fixtures hợp lệ/không tồn tại/sai credential/thiếu quyền được
  phân loại đúng; failure tạo 0 asset và không thực hiện write/delete lên nguồn.
- **SC-004**: 100% accepted discovery request trả run reference trước terminal result; 100%
  request chưa có successful current-config access test bị từ chối.
- **SC-005**: 100% PDF candidates trong allow scope của gold fixture được quan sát; 0 object chỉ
  thuộc deny/outside-root scope tạo DataAsset.
- **SC-006**: Canonical path, size, detected/declared type, checksum/algorithm, validation và
  PDF technical properties khớp 100% gold expectation cho các thuộc tính xác định trước.
- **SC-007**: Encrypted, corrupted, fake-PDF và non-PDF fixture đều có đúng asset/issue/skipped
  behavior; lỗi từng file không làm mất bất kỳ valid asset nào.
- **SC-008**: Mỗi published asset/version truy được 100% về đúng tenant, source, run,
  configuration version và scope version; 0 cross-tenant query trả tài nguyên tenant khác.
- **SC-009**: Unchanged rerun tạo 0 duplicate asset, 0 version thừa và giữ nguyên 100% asset
  IDs, checksums và fingerprints.
- **SC-010**: Sửa content một PDF tại cùng path giữ asset ID, tạo đúng 1 new version và một diff
  phản ánh toàn bộ gold changes; last-modified-only change tạo 0 version.
- **SC-011**: Hai file khác path nhưng cùng checksum tạo đúng 2 assets và 0 merge/delete.
- **SC-012**: File mất sau complete scan chuyển đúng 1 asset thành `NOT_OBSERVED`; failed,
  incomplete hoặc scope-exclusion run tạo 0 false-missing transition; reappearance tái sử dụng
  đúng asset ID.
- **SC-013**: Mọi injected collection-level failure công bố 0 partial snapshot và giữ đọc được
  100% snapshot thành công trước đó.
- **SC-014**: Replay cùng idempotency key và request đồng thời tạo 0 competing discovery run.
- **SC-015**: 0 output F002 chứa extracted text, OCR text, chunks, embeddings, semantic/LLM
  result hoặc plaintext credential/signed URL secret.
- **SC-016**: Trong review nghiệm thu, 3/3 người đánh giá có thể chỉ từ run/asset output xác định
  đúng file mới, đổi, missing, encrypted và corrupted mà không mở collection nguồn.

## Assumptions

- F001 code và contracts hiện hành là baseline phải bảo toàn; F002 được phép mở rộng contract
  có version nhưng không được thay semantics của PostgreSQL source/table/view đã công bố.
- Tenant/actor context đã có; F002 áp dụng tenant boundary nhưng không xây identity provider,
  enterprise RBAC hoặc permission management UI.
- Representative source là object collection read-only; provider cụ thể chỉ là acceptance
  environment, không phải domain identity hay tuyên bố tích hợp rộng.
- Root path và include/exclude patterns dùng canonical relative path; deny thắng allow. Syntax
  pattern cụ thể, checksum algorithm, file/scan limit và concurrency implementation chốt ở plan.
- Gold fixture có 8–12 objects đại diện: text PDF, scanned PDF, multi-page PDF, encrypted PDF,
  corrupted PDF, fake `.pdf`, duplicate-content paths, excluded PDF và non-PDF; một phiên bản
  tiếp theo sửa một file, xóa một file rồi khôi phục nó.
- Corrupted/encrypted/fake PDF vẫn tạo asset khi list metadata cung cấp đủ stable path/identity;
  object không đủ identity không tạo partial asset mà chỉ tạo run-level item issue.
- Embedded title/author là optional technical property; vắng chúng không làm file invalid.
- A complete empty collection là kết quả hợp lệ. Missing chỉ so với assets thuộc cùng effective
  scope; đổi scope không được dùng như evidence rằng file đã bị xóa khỏi nguồn.
- Warning/item failure không cần run state mới. User-facing cancellation, exact timeout/retry
  matrix và large-scale performance là deferred để ưu tiên sản phẩm đầu ra.

## Definition of Done

F002 hoàn thành khi:

- Spec/contract được review và không mâu thuẫn Constitution hoặc F001 public behavior.
- Shared Source Registry nhận PDF collection source; access gate và version semantics hoạt động.
- Scope path include/exclude/PDF-only hoạt động, deny thắng allow và không vượt root.
- Async discovery công bố complete snapshot, run summary và canonical PDF assets end-to-end.
- Technical metadata, checksum, validation, stable identity và provenance khớp gold expectation.
- Unchanged rerun không duplicate/version thừa; content change tạo version/diff đúng.
- Missing/reactivation đúng và failed/incomplete/scope-change run không gây false missing.
- Encrypted/corrupted/fake/non-PDF cases được cô lập bằng asset status/issue/skipped behavior.
- Existing PostgreSQL flow và contracts tương thích tiếp tục đạt verification.
- Domain tests cho scope/identity/fingerprint/version/missing, contract verification và một
  representative integration/E2E flow chính đều đạt; security verification chỉ tập trung các
  bất biến read-only, credential/tenant boundary bắt buộc.
- Không triển khai nội dung Out of Scope và không sinh `plan.md`/`tasks.md` trong bước specify.
