# Feature Specification: F001 — Register and Discover PostgreSQL CRM Source

**Feature Branch**: `main` (nhánh hiện tại; không có hook tạo nhánh cho lần specify này)

**Feature ID**: `F001`

**Feature Directory**: `specs/002-register-postgresql-source`

**Created**: 2026-09-13

**Status**: Complete — implementation, clean Docker E2E/demo và toàn bộ quality gates đã xác minh ngày 2026-09-15

**Input**: User description: "Đặc tả F001 cho luồng đăng ký và discovery PostgreSQL CRM;
ưu tiên nghiệp vụ, logic chính và sản phẩm đầu ra; giảm các hạng mục môi trường, hỗ trợ,
hardening security, timeout và vận hành ngoại vi."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

F001 là vertical slice đầu tiên của **Layer 1 — Connectivity & Metadata Intelligence**, do
M01 Source Registry & Connection Manager sở hữu workflow nguồn, phối hợp M02 Connector
Engine, M04 Technical Metadata Collector và M05 Metadata Normalizer. Kết quả cần chứng
minh là một Data Engineer có thể đi hết luồng:

```text
Register PostgreSQL CRM Source
→ Test Connection
→ Discover Technical Metadata
→ Normalize Metadata
→ View Canonical Data Assets
→ Rediscover Unchanged/Changed Schema
```

F001 chỉ đọc metadata cấu trúc; không sao chép record và không tuyên bố hoàn thành toàn bộ
Connector Engine hay Layer 1.

## User Scenarios & Testing *(mandatory)*

Mã đầy đủ khi truy vết xuyên feature có dạng `F001/US1`, `F001/FR-001` và
`F001/AC-001`.

### User Story 1 - Đăng ký và xem nguồn PostgreSQL (Priority: P1)

**ID**: US1

Là Data Engineer, tôi muốn đăng ký PostgreSQL CRM bằng thông tin kết nối không chứa secret,
credential reference và discovery scope để platform biết nguồn nào cần quản lý và tôi có thể
xem lại trạng thái của nguồn.

**Why this priority**: Không có source có định danh, cấu hình và scope hợp lệ thì mọi bước
kết nối và discovery phía sau đều không có đầu vào đáng tin cậy.

**Independent Test**: Đăng ký một source từ dữ liệu hợp lệ rồi đọc danh sách/chi tiết trong
cùng tenant; xác nhận source ở `DRAFT`, có các version ban đầu và không cần chạy discovery.

**Acceptance Scenarios**:

1. **AC-001 — Đăng ký hợp lệ. Given** tên nguồn, tenant, host, port, database,
   credential reference và ít nhất một allow rule hợp lệ, **When** Data Engineer đăng ký,
   **Then** một source được tạo với stable ID, lifecycle `DRAFT`, health `UNKNOWN`,
   configuration version 1 và scope version 1.
2. **AC-002 — Dữ liệu đăng ký không hợp lệ. Given** request thiếu host, database,
   credential reference hoặc allow rule, **When** đăng ký, **Then** request bị từ chối với
   lỗi theo field và không tạo source một phần.
3. **AC-003 — Trùng nguồn. Given** một tenant đã có source cùng tên hoặc cùng logical
   PostgreSQL endpoint, **When** đăng ký lại, **Then** hệ thống trả conflict rõ ràng, không
   tạo duplicate; tenant khác vẫn có thể dùng cùng tên hoặc endpoint.
4. **AC-004 — Xem source theo tenant. Given** hai tenant có source riêng, **When** Data
   Engineer xem danh sách hoặc chi tiết trong tenant hiện tại, **Then** chỉ source của tenant
   đó xuất hiện và source không tồn tại/không thuộc tenant được trả như không tìm thấy.

---

### User Story 2 - Kiểm tra kết nối nguồn (Priority: P1)

**ID**: US2

Là Data Engineer, tôi muốn kiểm tra khả năng truy cập PostgreSQL bằng configuration version
hiện tại để chỉ cho phép discovery khi nguồn thực sự sẵn sàng.

**Why this priority**: Connection test là business gate giữa một bản đăng ký nháp và một
source đủ điều kiện discovery.

**Independent Test**: Với source `DRAFT`, chạy test bằng credential đúng và sai; quan sát
run riêng biệt, source lifecycle/health và điều kiện discovery mà chưa cần thu toàn bộ metadata.

**Acceptance Scenarios**:

1. **AC-005 — Test thành công. Given** source `DRAFT`, configuration hợp lệ và credential
   có thể đọc metadata, **When** khởi chạy connection test, **Then** hệ thống trả run ID,
   run đi qua `QUEUED → RUNNING → SUCCEEDED`, source trở thành `ACTIVE/HEALTHY`, và kết
   quả gắn với đúng configuration version.
2. **AC-006 — Test thất bại. Given** credential sai, không đủ quyền hoặc source không thể
   truy cập, **When** chạy test, **Then** run kết thúc `FAILED` với error code phân biệt được
   nguyên nhân, source không đủ điều kiện discovery và không có metadata asset nào được tạo.
3. **AC-007 — Retest source đang active. Given** source từng `ACTIVE/HEALTHY` và đã có
   asset, **When** lần test mới thất bại, **Then** health phản ánh `UNHEALTHY` nhưng source,
   lịch sử và canonical snapshot trước đó vẫn được giữ.

---

### User Story 3 - Cấu hình phạm vi discovery (Priority: P1)

**ID**: US3

Là Data Engineer, tôi muốn khai báo schema và table/view được phép hoặc bị loại trừ để kết
quả discovery chỉ chứa đúng phạm vi nghiệp vụ CRM đã duyệt.

**Why this priority**: Scope quyết định trực tiếp tập asset đầu ra và ngăn việc mở rộng khám
phá ngoài ý định.

**Independent Test**: Đánh giá một tập tên schema/object đại diện với allow và deny rule;
xác nhận deny thắng allow, không cần kết nối PostgreSQL.

**Acceptance Scenarios**:

1. **AC-008 — Include/exclude. Given** scope allow các object CRM và deny `audit_log`,
   **When** đánh giá scope, **Then** object CRM phù hợp được chọn còn `audit_log` bị loại,
   kể cả khi cả allow và deny cùng match.
2. **AC-009 — Scope rỗng. Given** source không có allow rule hợp lệ, **When** đăng ký,
   cập nhật scope hoặc yêu cầu discovery, **Then** thao tác không tạo ra một scope/discovery
   hợp lệ và trả `CONFIG_ERROR`.
3. **AC-010 — Scope thay đổi. Given** source đã có scope version 1, **When** Data Engineer
   thay đổi rule hợp lệ, **Then** scope version tăng, run đang thực hiện vẫn dùng version đã
   chốt lúc bắt đầu, còn run mới dùng version mới.

---

### User Story 4 - Khởi chạy và theo dõi discovery (Priority: P1)

**ID**: US4

Là Data Engineer, tôi muốn khởi chạy discovery sau khi source vượt connection test và xem
trạng thái run để biết khi nào kết quả đã sẵn sàng.

**Why this priority**: Đây là workflow điều phối nghiệp vụ biến source đã đăng ký thành kết
quả metadata quan sát được.

**Independent Test**: Khởi chạy discovery trên source đủ điều kiện, nhận run ID ngay, theo dõi
đến terminal state và xác nhận run pin đúng config/scope version.

**Acceptance Scenarios**:

1. **AC-011 — Discovery đủ điều kiện. Given** source `ACTIVE`, có connection test thành
   công cho configuration version hiện tại và scope hợp lệ, **When** yêu cầu discovery,
   **Then** hệ thống trả run ID mà không chờ hoàn tất; run pin source, config version và scope
   version rồi đi qua `QUEUED → RUNNING → SUCCEEDED`.
2. **AC-012 — Discovery chưa đủ điều kiện. Given** source chưa có connection test thành
   công cho configuration version hiện tại, **When** yêu cầu discovery, **Then** yêu cầu bị
   từ chối và không tạo canonical asset.
3. **AC-013 — Request trùng. Given** một discovery đã được nhận, **When** cùng tenant,
   source, input versions và idempotency key được gửi lại, **Then** hệ thống trả cùng run,
   không thực thi thêm một discovery.
4. **AC-014 — Run cạnh tranh. Given** source đang có discovery `QUEUED` hoặc `RUNNING`,
   **When** có request discovery khác, **Then** hệ thống trả active run hiện tại và không tạo
   run cạnh tranh.

---

### User Story 5 - Thu và chuẩn hóa technical metadata (Priority: P1)

**ID**: US5

Là Data Engineer, tôi muốn các table/view và cấu trúc column/constraint trong scope được
chuẩn hóa thành DataAsset để hiểu cấu trúc CRM mà không cần mở công cụ quản trị PostgreSQL.

**Why this priority**: Canonical metadata là sản phẩm đầu ra chính và là nền cho những loại
source khác ở các feature sau.

**Independent Test**: Discovery demo CRM có gold expectation; so khớp chính xác asset,
field, datatype, nullable, PK/FK và xác nhận object ngoài scope không thành asset.

**Acceptance Scenarios**:

1. **AC-015 — Metadata chính xác. Given** demo CRM có `customer`, `product`, `orders`,
   `order_item`, một view và các PK/FK đã biết, **When** discovery thành công, **Then** mỗi
   table/view trong scope có một DataAsset; column, source/canonical datatype, nullable,
   ordinal, PK và FK khớp gold expectation.
2. **AC-016 — Không vượt scope. Given** `audit_log` bị deny và một FK trỏ tới object ngoài
   scope, **When** discovery hoàn tất, **Then** `audit_log` không thành DataAsset và target
   ngoài scope chỉ được biểu diễn là external/unresolved reference.
3. **AC-017 — Công bố nguyên vẹn. Given** collection, normalization hoặc lưu kết quả thất
   bại, **When** run kết thúc, **Then** run là `FAILED`, không có snapshot dở dang được công
   bố và snapshot thành công gần nhất vẫn đọc được.

---

### User Story 6 - Xem canonical assets (Priority: P1)

**ID**: US6

Là Data Engineer, tôi muốn xem danh sách và chi tiết DataAsset theo source và asset type để
xác minh kết quả discovery cùng nguồn gốc tạo ra nó.

**Why this priority**: Discovery chưa tạo giá trị sử dụng nếu người dùng không đọc và kiểm
chứng được kết quả chuẩn hóa.

**Independent Test**: Sau một discovery thành công, lọc asset theo source/type rồi mở chi
tiết một table và một view; xác nhận fields, constraint, version, fingerprint và provenance.

**Acceptance Scenarios**:

1. **AC-018 — Đọc asset. Given** source có snapshot thành công, **When** Data Engineer
   liệt kê hoặc xem chi tiết asset trong tenant, **Then** kết quả thể hiện identity, type,
   fields, PK/FK, fingerprint, current version, observation status và discovery provenance.
2. **AC-019 — Asset theo tenant. Given** hai tenant có asset riêng, **When** một tenant đọc
   asset, **Then** không thấy hoặc suy ra asset của tenant còn lại.

---

### User Story 7 - Rediscovery không đổi (Priority: P1)

**ID**: US7

Là Data Engineer, tôi muốn chạy lại discovery trên schema không đổi mà không tạo asset hoặc
metadata version thừa.

**Why this priority**: Stable identity và idempotency là bất biến nền để lịch sử metadata có
ý nghĩa.

**Independent Test**: Chạy discovery hai lần trên cùng fixture với thứ tự metadata có thể
khác; so sánh asset IDs, fingerprints và số metadata versions.

**Acceptance Scenarios**:

1. **AC-020 — Unchanged rerun. Given** schema nguồn không đổi từ snapshot thành công
   trước, **When** discovery chạy lại, **Then** asset ID và fingerprint giữ nguyên, tạo 0
   DataAsset duplicate và 0 MetadataVersion mới; run mới vẫn có provenance riêng và cập nhật
   lần quan sát gần nhất.

---

### User Story 8 - Phát hiện schema drift tối thiểu (Priority: P2)

**ID**: US8

Là Data Engineer, tôi muốn biết cấu trúc source đã thay đổi để có thể xem phiên bản mới và
diff so với phiên bản trước.

**Why this priority**: Schema drift chứng minh metadata versioning hoạt động, nhưng chỉ cần
sau khi luồng discovery cơ bản đã hoàn chỉnh.

**Independent Test**: Thêm `customer.loyalty_tier`, rediscover rồi kiểm tra stable asset ID,
fingerprint mới, đúng một version mới và diff `FIELD_ADDED`.

**Acceptance Scenarios**:

1. **AC-021 — Schema drift. Given** `customer` đã có metadata version hiện hành, **When**
   thêm column `loyalty_tier` và rediscover, **Then** asset ID giữ nguyên, fingerprint đổi,
   đúng một MetadataVersion mới được công bố và diff ghi `FIELD_ADDED` với provenance tới
   run mới.
2. **AC-022 — Object biến mất. Given** một asset tồn tại trong snapshot trước nhưng không
   còn được quan sát trong một discovery hoàn chỉnh cùng scope, **When** snapshot mới được
   công bố, **Then** asset không bị hard delete, được đánh dấu `NOT_OBSERVED`, và lịch sử
   version vẫn đọc được.

### Edge Cases

- Tên source được chuẩn hóa để kiểm tra trùng trong cùng tenant; cùng tên ở tenant khác hợp lệ.
- Port PostgreSQL không mặc định được giữ như một phần logical endpoint.
- Credential reference không tồn tại hoặc không resolve được khiến test/discovery thất bại;
  không làm mất source hay snapshot cũ.
- Plaintext secret ở field trực tiếp hoặc nested connection options đều bị từ chối.
- PostgreSQL identifier có chữ hoa, khoảng trắng hoặc ký tự đặc biệt được giữ đúng theo tên
  nguồn; scope matching dùng giá trị định danh PostgreSQL thực tế, không tự đổi case.
- View không có primary key vẫn là DataAsset hợp lệ với PK rỗng.
- Composite primary/foreign key giữ thứ tự các cột; quan hệ vòng không gây lặp asset.
- Array, enum, JSON/JSONB và user-defined type giữ nguyên source datatype; nếu chưa có
  canonical type chuyên biệt thì ánh xạ về nhóm tổng quát mà không làm mất source type.
- Default expression dài hoặc có dấu hiệu nhạy cảm không bắt buộc xuất hiện trong public
  asset; việc bỏ qua không làm sai fingerprint của các thuộc tính cốt lõi.
- Thứ tự schema, table, column hoặc constraint trả về khác nhau không tạo fingerprint mới.
- Config thay đổi tạo configuration version mới, đưa source về `DRAFT/UNKNOWN` và yêu cầu
  test lại; scope thay đổi chỉ tăng scope version và không vô hiệu connection test.
- Schema thay đổi trong lúc run chỉ được phản ánh theo observation mà run thực sự thu được;
  run không trộn dữ liệu từ hai config/scope version.
- Chỉ discovery hoàn tất mới được dùng để đánh dấu asset `NOT_OBSERVED`; run lỗi không suy
  ra object đã bị xóa.

## Requirements *(mandatory)*

### Functional Requirements

#### Source Registry và Connection Gate

- **FR-001**: Hệ thống MUST cho phép đăng ký source loại PostgreSQL bằng tên, tenant,
  host, port, database, non-secret connection options, credential reference và discovery
  scope. *(AC-001, AC-002)*
- **FR-002**: Source MUST có stable ID, lifecycle, health, configuration version và scope
  version tách biệt. Source mới MUST là `DRAFT/UNKNOWN`. *(AC-001)*
- **FR-003**: Tên source và logical endpoint MUST không trùng trong cùng tenant; dữ liệu
  giữa các tenant không cùng uniqueness boundary. *(AC-003)*
- **FR-004**: Data Engineer MUST xem được danh sách/chi tiết source thuộc tenant hiện tại,
  gồm lifecycle, health, versions, connection test gần nhất và discovery gần nhất. *(AC-004)*
- **FR-005**: Plaintext password/token ở bất kỳ cấp nào của registration input MUST bị từ
  chối; persisted source và public result chỉ giữ credential reference. *(AC-001, AC-002)*
- **FR-006**: Connection test MUST là operation có run ID và state quan sát được, dùng
  credential reference tại thời điểm chạy, không discovery toàn phần và không thay đổi dữ
  liệu nguồn. *(AC-005, AC-006)*
- **FR-007**: Connection test thành công cho configuration version hiện tại MUST đưa source
  về `ACTIVE/HEALTHY`; test thất bại MUST cập nhật health nhưng không xóa source, history
  hoặc asset. *(AC-005–AC-007)*
- **FR-008**: Mọi thay đổi connection configuration MUST tạo version mới, đưa source về
  `DRAFT/UNKNOWN` và làm cho kết quả test của version cũ không còn đủ điều kiện discovery.
  *(AC-012)*

#### Discovery Scope và Workflow

- **FR-009**: Scope MUST có version và hỗ trợ allow/deny theo schema và table/view; ít nhất
  một allow rule hợp lệ là bắt buộc. *(AC-008–AC-010)*
- **FR-010**: Deny MUST thắng allow; object ngoài scope MUST không trở thành DataAsset và
  quan hệ tới object ngoài scope MUST không tự mở rộng scope. *(AC-008, AC-016)*
- **FR-011**: Discovery chỉ được chấp nhận cho source `ACTIVE` có connection test thành
  công trên configuration version hiện tại và scope hợp lệ. *(AC-011, AC-012)*
- **FR-012**: Discovery MUST chạy như background operation, trả run ID ngay sau khi được
  chấp nhận và cho phép đọc trạng thái/kết quả sau đó. *(AC-011)*
- **FR-013**: DiscoveryRun MUST pin tenant, source, configuration version, scope version,
  idempotency key, timestamps và provenance cần thiết ngay khi được tạo. *(AC-010–AC-013)*
- **FR-014**: Cùng một idempotency key và logical discovery input MUST trả cùng run; một
  source chỉ có tối đa một discovery `QUEUED`/`RUNNING`, request cạnh tranh MUST nhận active
  run thay vì tạo run mới. *(AC-013, AC-014)*
- **FR-015**: Run MUST chỉ chuyển theo state machine đã định nghĩa và chỉ `SUCCEEDED` sau
  khi canonical snapshot hoàn chỉnh đã được công bố. *(AC-011, AC-017)*
- **FR-016**: Lỗi collection, normalization hoặc persistence MUST kết thúc run bằng
  `FAILED`, không công bố partial result và không làm hỏng snapshot thành công trước.
  *(AC-017)*

#### Technical và Canonical Metadata

- **FR-017**: Discovery MUST chỉ đọc metadata cấu trúc của schema, table và view trong
  scope; MUST NOT đọc/copy toàn bộ record, đồng bộ dữ liệu hoặc bật CDC. *(AC-015, AC-016)*
- **FR-018**: Technical observation MUST chứa database/schema identity; object name/type,
  namespace và comment nếu có; column name/order/source datatype/nullability/default/comment;
  primary key và foreign key. *(AC-015)*
- **FR-019**: Mỗi table/view trong scope MUST ánh xạ thành đúng một DataAsset và mỗi column
  thành một SchemaField thuộc asset đó. *(AC-015)*
- **FR-020**: DataAsset MUST có tenant, source, stable identity, external fully qualified
  identity, type, display name, fields, PK/FK, source-specific properties, current fingerprint,
  current version, first-seen/last-observed và observation status. *(AC-015, AC-018)*
- **FR-021**: Stable asset identity MUST dựa trên tenant, source và external object identity;
  một discovery lại không được đổi ID nếu logical object không đổi. *(AC-020, AC-021)*
- **FR-022**: Fingerprint MUST được xác định từ canonical metadata có ý nghĩa nghiệp vụ và
  không phụ thuộc thứ tự trả về; source datatype MUST được giữ bên cạnh canonical datatype.
  *(AC-015, AC-020)*
- **FR-023**: Unchanged rediscovery MUST không tạo DataAsset hoặc MetadataVersion mới;
  changed metadata MUST tạo đúng một version mới cho asset bị đổi. *(AC-020, AC-021)*
- **FR-024**: Diff giữa hai version liên tiếp MUST phân biệt tối thiểu field added/removed,
  datatype changed, nullability changed, primary key changed và foreign key changed; rename
  không có identity đáng tin được biểu diễn là remove + add. *(AC-021)*
- **FR-025**: Mỗi MetadataVersion MUST truy được về source và discovery run đã công bố nó;
  mỗi run mới vẫn có record riêng dù schema không đổi. *(AC-018, AC-020, AC-021)*
- **FR-026**: Sau một discovery hoàn chỉnh, asset trong cùng scope không còn được quan sát
  MUST chuyển thành `NOT_OBSERVED`, không bị hard delete; run lỗi không thay đổi observation
  status hiện hành. *(AC-017, AC-022)*
- **FR-027**: Data Engineer MUST lọc asset theo source và asset type, đồng thời xem chi tiết
  fields, PK/FK, current version, fingerprint, status và provenance trong tenant. *(AC-018,
  AC-019)*

#### Bất biến nền bắt buộc

- **FR-028**: Source, run, asset và version MUST thuộc một tenant; mọi command/query MUST
  áp dụng tenant boundary. *(AC-004, AC-019)*
- **FR-029**: Credential value MUST không xuất hiện trong public response, persisted business
  data hoặc payload công việc; discovery MUST không thực hiện write lên source. *(AC-001,
  AC-005–AC-007)*
- **FR-030**: Connection test và discovery MUST có giới hạn thực thi hữu hạn và error code
  an toàn; giá trị timeout, retry và vận hành nâng cao được quyết định ở plan, không phải là
  outcome nghiệp vụ của F001. *(AC-006, AC-017)*

### Domain Concepts

- **Logical source**: Một PostgreSQL endpoint trong tenant, xác định bởi source type, host,
  port và database. Display name là duy nhất trong cùng tenant nhưng không thay thế endpoint.
- **Configuration version**: Snapshot bất biến của thông tin kết nối không chứa secret và
  credential reference. Discovery eligibility luôn gắn với một version cụ thể.
- **Scope version**: Snapshot bất biến của allow/deny rules. Run dùng đúng version đã pin;
  deny luôn có ưu tiên cao hơn allow.
- **Technical observation**: Kết quả PostgreSQL-specific do một run nhìn thấy. Đây là đầu vào
  chuẩn hóa, không phải public canonical contract và không bắt buộc lưu dài hạn trong F001.
- **Canonical asset**: Biểu diễn nguồn-độc-lập của một table/view. Thuộc tính PostgreSQL đặc
  thù được cô lập nhưng không bị mất.
- **Metadata fingerprint**: Dấu nhận diện nội dung canonical; cùng nội dung cho cùng một
  fingerprint bất kể thứ tự metadata đầu vào.
- **Metadata version**: Snapshot canonical bất biến được tạo chỉ khi fingerprint thay đổi.
- **Discovery provenance**: Liên kết giải thích asset/version đến tenant, source, run,
  configuration version, scope version và thời điểm quan sát.

### Key Entities *(include if feature involves data)*

- **RegisteredSource**: Nguồn PostgreSQL do một tenant sở hữu; giữ stable ID, tên, logical
  endpoint, lifecycle, health, current config/scope version và liên kết tới run gần nhất.
- **SourceConfiguration**: Phiên bản bất biến của non-secret connection data và credential
  reference; thay đổi tạo version mới và yêu cầu test lại.
- **DiscoveryScope**: Phiên bản allow/deny rules áp dụng cho schema và object.
- **OperationRun**: Lịch sử connection test hoặc discovery, gồm operation type, state,
  pinned versions, idempotency identity, timestamps, result summary và safe error.
- **DataAsset**: Identity bền vững của table/view cùng trạng thái quan sát và con trỏ tới
  MetadataVersion hiện hành.
- **SchemaField**: Column canonical thuộc một MetadataVersion, gồm name, ordinal,
  source/canonical datatype, nullability và metadata constraint liên quan.
- **MetadataVersion**: Snapshot canonical bất biến của một asset, fingerprint, diff với
  version trước và provenance tới run tạo ra nó.
- **AssetRelationship**: Quan hệ foreign key trong scope hoặc external/unresolved reference
  khi target ngoài scope.

### State Transitions

#### Source lifecycle và health

```text
Register                      Successful current-config test
  └─> DRAFT / UNKNOWN  ─────────────────────────────────────> ACTIVE / HEALTHY

Connection configuration changed: any lifecycle ───────────> DRAFT / UNKNOWN
Failed retest of ACTIVE source: ACTIVE / HEALTHY ───────────> ACTIVE / UNHEALTHY
Successful retest: DRAFT|ACTIVE / any health ───────────────> ACTIVE / HEALTHY
```

Lifecycle mô tả nguồn có được phép dùng; health mô tả quan sát kết nối gần nhất. F001 không
bao gồm deactivation, archival hay deletion lifecycle.

#### Connection-test và discovery run

```text
QUEUED → RUNNING → SUCCEEDED
                 └→ FAILED
```

`SUCCEEDED` và `FAILED` là terminal, không chuyển ngược. Cancellation được hoãn để giảm
phạm vi; job bị gián đoạn phải kết thúc/được thu hồi theo policy hữu hạn chứ không được báo
thành công giả.

#### Asset observation

```text
First successful observation → ACTIVE
Observed again               → ACTIVE
Absent from complete run     → NOT_OBSERVED
Observed in later run        → ACTIVE
Failed run                   → no status change
```

### Business Input/Output Contracts

- **Register input**: tenant context, source name/type, endpoint, non-secret options,
  credential reference, scope rules và optional description. Output là source summary và
  versions; không trả credential value.
- **Start-operation input**: tenant context, source reference và idempotency key. Discovery
  output ban đầu là run reference; connection/discovery result được đọc qua run detail.
- **Run detail**: contract version, producer, tenant, correlation/idempotency context, source,
  operation, state, pinned versions, timestamps, safe error code và result summary.
- **Asset output**: contract version, producer, tenant, source, asset identity/type, canonical
  metadata, fingerprint/version, provenance và observation status.
- `payload_reference` không áp dụng trong F001 vì contract không bàn giao payload lớn giữa
  các layer. `checksum` được thể hiện bằng metadata fingerprint. F001 chưa kích hoạt handoff
  tới Layer 2; `ProcessingPlan` nằm ngoài phạm vi feature này.

### Error Behavior

F001 chỉ chuẩn hóa nhóm lỗi cần để người dùng quyết định sửa input, credential/scope hay chạy
lại. Mọi error có stable code, safe message, operation/run reference nếu đã tạo, correlation
reference và timestamp; không chứa connection string, credential value hoặc raw stack trace.

| Error code | Khi dùng | Hành vi nghiệp vụ |
|---|---|---|
| `CONFIG_ERROR` | Thiếu/sai connection input, scope rỗng hoặc config version không hợp lệ | Từ chối trước discovery; không tạo partial business state |
| `AUTH_ERROR` | Credential không xác thực được | Run thất bại; source không đủ điều kiện discovery |
| `PERMISSION_ERROR` | Kết nối được nhưng không đọc được metadata cần thiết | Run thất bại; không tự mở rộng quyền hoặc scope |
| `NOT_FOUND` | Tài nguyên không tồn tại trong tenant | Không tiết lộ tài nguyên tenant khác |
| `CONFLICT` | Đăng ký trùng hoặc state không cho phép | Không tạo duplicate; discovery cạnh tranh trả active run |
| `DEPENDENCY_UNAVAILABLE` | Source hoặc dependency thực thi tạm không dùng được | Run thất bại sau policy hữu hạn; snapshot cũ giữ nguyên |
| `METADATA_COLLECTION_ERROR` | Không thể thu/chuẩn hóa metadata hợp lệ | Không công bố partial snapshot |
| `INTERNAL_ERROR` | Lỗi không phân loại được | Safe failure; không thay đổi current snapshot |

`TIMEOUT` có thể là specialization của `DEPENDENCY_UNAVAILABLE` ở contract nền; con số và
retry matrix không được mở rộng trong spec này. `CANCELLED` không thuộc F001 vì user-facing
cancellation ngoài phạm vi.

### In Scope

- Đăng ký, list/detail PostgreSQL source bằng non-secret configuration và credential reference.
- Lifecycle/health cơ bản, config version và scope version.
- Connection test làm gate cho discovery.
- Scope include/exclude cho schema và table/view, deny thắng allow.
- Async discovery run, trạng thái và idempotency/concurrency rule tối thiểu.
- Thu schema, table/view, column, datatype, nullable, PK, FK và comments nếu có.
- Chuẩn hóa DataAsset/SchemaField, stable identity, deterministic fingerprint và provenance.
- List/detail canonical asset theo source/type.
- Rediscovery không đổi, metadata version và structured schema diff tối thiểu.
- Giữ snapshot cũ khi run lỗi và đánh dấu object không còn quan sát mà không hard delete.
- Tenant/credential/read-only invariants tối thiểu do Constitution bắt buộc.
- Automated verification tập trung vào domain rule và một vertical E2E trên demo CRM.

### Out of Scope

- MongoDB, PDF/file, REST/OpenAPI, website, MCP hoặc Google Drive source.
- Airbyte là điều kiện bắt buộc; tuyên bố M02 hoặc Layer 1 hoàn thành toàn bộ.
- Full/incremental data extraction, sync, CDC, replication slot, row sampling hoặc profiling.
- Index đầy đủ, trigger, procedure, function body, query plan, statistics hay partition topology.
- Rename inference phức tạp; hard-delete asset; manual asset editing.
- Web management UI, scheduled discovery, user-facing cancellation và orchestration phục hồi
  nâng cao.
- Production identity/secret manager integration, enterprise RBAC, PII classification và
  security hardening ngoài các bất biến tối thiểu đã nêu.
- Dashboard, alerting, SLA, runbook, capacity/load tuning, production-scale limits và chi tiết
  timeout/retry policy.
- ProcessingPlan, OpenMetadata publishing và logic nghiệp vụ Layer 2–5.
- Thiết lập lại môi trường, dependency installation hoặc bootstrap đã thuộc F000.

### Dependencies

- F000 đã cung cấp runtime API/worker, operational database, broker, migration foundation,
  configuration validation, standard error/log foundation và môi trường local dùng được.
- Demo PostgreSQL CRM tách biệt operational database và có read-only credential reference.
- Constitution v1.0.0 quản trị boundary, contracts, versioning, tenant và credential invariants.
- F001 không phụ thuộc F002–F008 và không yêu cầu platform ngoài để hoàn thành vertical slice.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Data Engineer hoàn thành chuỗi register → test → discover → view assets trên
  demo CRM trong một walkthrough, không nhập plaintext password vào registration input.
- **SC-002**: 100% registration case thiếu field bắt buộc, chứa plaintext secret hoặc trùng
  logical source bị từ chối mà tạo 0 source một phần/duplicate.
- **SC-003**: 100% connection test với credential hợp lệ đạt `SUCCEEDED`; credential sai và
  thiếu quyền được phân loại đúng ở các fixture tương ứng và tạo 0 asset.
- **SC-004**: 100% discovery request chưa có successful test cho current config version bị
  từ chối; request hợp lệ trả run ID trước khi run đạt terminal state.
- **SC-005**: 100% table/view trong gold allow scope xuất hiện đúng một lần; 0 object chỉ nằm
  trong deny scope xuất hiện dưới dạng DataAsset.
- **SC-006**: Canonical metadata của demo CRM khớp 100% gold expectation về object type,
  column/order, source/canonical datatype, nullable, PK và FK.
- **SC-007**: Mọi DataAsset/MetadataVersion công bố đều truy được về đúng tenant, source,
  discovery run, config version và scope version.
- **SC-008**: Hai discovery liên tiếp trên schema không đổi tạo 0 asset duplicate, 0 metadata
  version thừa và giữ nguyên 100% asset IDs/fingerprints.
- **SC-009**: Scenario thêm `customer.loyalty_tier` giữ nguyên asset ID, tạo đúng 1 version
  mới cho asset bị đổi và đúng 1 diff `FIELD_ADDED`.
- **SC-010**: Với mọi failure được tiêm ở collection/normalization/persistence, 0 partial
  snapshot được công bố và 100% snapshot thành công trước đó vẫn đọc được.
- **SC-011**: 100% request discovery lặp cùng idempotency key hoặc trong lúc source có active
  run tạo 0 run cạnh tranh.
- **SC-012**: 100% truy vấn kiểm thử chéo tenant trả 0 source/run/asset của tenant khác.
- **SC-013**: 0 plaintext credential xuất hiện trong registration result, persisted business
  state, operation result hoặc work payload của các scenario nghiệm thu.

## Assumptions

- F000 đã hoàn thành đúng contract và không cần làm lại bootstrap/environment trong F001.
- Người dùng đã được xác định tenant context; F001 áp dụng tenant boundary nhưng không xây
  identity provider hay mô hình phân quyền enterprise.
- Demo CRM là fixture tổng hợp, có ít nhất `customer`, `product`, `orders`, `order_item`,
  `audit_log`, một view, nullable/numeric/date/boolean/JSONB fields và PK/FK đại diện.
- Gold expectation liệt kê chính xác object/field cần xuất hiện; `audit_log` bị deny.
- Display source name và logical PostgreSQL endpoint đều unique trong một tenant; duplicate
  registration trả conflict. Idempotency riêng áp dụng cho operation runs.
- Request discovery khi đã có active run trả active run hiện tại; không xếp hàng run thứ hai.
- Scope rule sử dụng tên PostgreSQL thực tế; deny thắng allow. F001 không cung cấp ngôn ngữ
  rule nâng cao ngoài pattern schema/object đủ cho fixture.
- Configuration change cần test lại; scope-only change không cần test lại nhưng run luôn pin
  đúng scope version.
- Technical observation có thể chỉ tồn tại trong thời gian run; canonical version và provenance
  là kết quả bền vững bắt buộc.
- Timeout/retry hữu hạn vẫn tồn tại theo Constitution, nhưng giá trị và ma trận cụ thể được
  chốt tại plan để tránh kéo F001 sang bài toán vận hành.

## Definition of Done

F001 hoàn thành khi:

- Spec được review, không còn placeholder hoặc câu hỏi hành vi chưa được quyết định.
- Contract cho source, operation run và canonical asset được định nghĩa/version hóa ở mức
  cần thiết cho vertical slice.
- Register, source query, connection gate, scoped async discovery và asset query hoạt động
  xuyên suốt trên demo CRM.
- Technical metadata được chuẩn hóa đúng gold expectation; object deny không thành asset.
- Unchanged rerun không tạo duplicate; scenario schema drift tạo đúng version/diff mới.
- Failed run không phá current snapshot; asset biến mất không bị hard delete.
- Các bất biến tenant, credential reference và read-only discovery có verification phù hợp.
- Domain tests cho scope/state/fingerprint/diff, contract tests cần thiết và một integration/E2E
  flow chính đều đạt; không yêu cầu benchmark hay test production-scale.
- Không triển khai các mục Out of Scope và không sinh `plan.md`/`tasks.md` trong bước specify.
