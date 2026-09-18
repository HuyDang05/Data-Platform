# Feature Specification: F003 — Discover REST API and MCP Capabilities

**Feature Branch**: `main` (nhánh hiện tại; không có hook tạo nhánh cho lần specify này)

**Feature ID**: `F003`

**Feature Directory**: `specs/004-discover-rest-mcp-capabilities`

**Created**: 2026-09-18

**Status**: Draft

**Input**: User description: "Khám phá metadata từ REST API có OpenAPI Description và MCP
server; ưu tiên nghiệp vụ, logic chính và sản phẩm đầu ra, giảm các task môi trường, hỗ trợ,
timeout, security hardening và vận hành xung quanh."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

## Feature Overview

F003 là vertical slice tiếp theo của **Layer 1 — Connectivity & Metadata Intelligence**.
Feature cho phép Data Engineer đăng ký, kiểm tra và chạy metadata discovery cho hai subflow
độc lập:

```text
REST source → OpenAPI description → API operations → canonical API_OPERATION assets
MCP source  → capability listing  → resources/tools → canonical MCP_RESOURCE/MCP_TOOL assets
```

Hai subflow có thể được tách thành F003A và F003B tại bước plan/tasks để triển khai tuần tự,
nhưng MUST dùng chung Source Registry, operation run, canonical asset, versioning, snapshot,
provenance và query contracts đã có từ F000–F002. F003 không tạo registry, run model hoặc
catalog riêng theo protocol.

F003 là **metadata discovery**, không phải data ingestion hay action execution. REST discovery
chỉ đọc specification; MCP discovery chỉ thực hiện protocol handshake/capability listing cần
thiết. Feature không gọi REST business operation, không đọc MCP resource content và không gọi
MCP tool.

### Business Outcome

Trong demo cốt lõi, Data Engineer chạy độc lập một REST discovery và một MCP discovery, sau
đó xem được operation, resource, resource template và tool trong catalog. Tool side-effecting
hoặc chưa đủ bằng chứng an toàn được catalog nhưng bị chặn auto invocation. Upstream fixtures
xác nhận 0 REST business call, 0 MCP resource read và 0 MCP tool invocation.

### Actors

- **Data Engineer (chính)**: đăng ký source, cấu hình scope, test metadata access, khởi chạy
  discovery, theo dõi run, xem asset/capability, provenance và thay đổi giữa các version.
- **Platform Administrator (phụ, dùng capability nền có sẵn)**: cung cấp endpoint/transport,
  credential reference và allowlist/policy đã được phê duyệt. F003 không xây workflow quản trị
  network, credential hay human approval mới.

### Boundary and Ownership

- **M01 — Source Registry & Connection Manager** sở hữu source types `REST_API`/`MCP`,
  non-secret configuration, scope, owner và metadata-access test.
- **M02 — Connector Engine** sở hữu việc chọn adapter, tạo/điều phối shared discovery run,
  idempotency và công bố kết quả.
- **M03 — MCP Adapter** sở hữu protocol compatibility, capability listing và tool policy
  decision; resource reading/tool invocation runtime không thuộc F003.
- **M04 — Technical Metadata Collector** thu contract/capability metadata, không thu business
  records hay resource content.
- **M05 — Metadata Normalizer** ánh xạ vào canonical assets, fingerprint, version, diff,
  snapshot và provenance dùng chung.
- **Layer 1** là producer/owner của source, run, `DataAsset`, `MetadataVersion`, change set và
  provenance. Các layer sau chỉ dùng public contract có version.

## User Scenarios & Testing *(mandatory)*

Mã truy vết đầy đủ có dạng `F003/US1`, `F003/FR-REST-001`, `F003/AC-001`.

### User Story 1 - Khám phá REST API từ OpenAPI (Priority: P1)

**ID**: US1

Là Data Engineer, tôi muốn đăng ký một REST source bằng OpenAPI description và scope để xem
được các API operations cùng contract metadata trong canonical catalog mà không gọi API
nghiệp vụ.

**Why this priority**: Đây là sản phẩm đầu ra trực tiếp của REST subflow và có thể demo độc lập.

**Independent Test**: Chạy register → test source → discover → query assets trên gold OpenAPI
fixture; không cần MCP server và business fixture ghi nhận 0 request.

**Happy Path**:

1. Data Engineer đăng ký source bằng managed document reference hoặc approved HTTPS URL,
   `credential_ref` nếu cần và include/exclude scope.
2. Source test xác nhận document có thể đọc và phù hợp profile đã pin.
3. Discovery lọc operations, thu service/operation contract metadata và normalize.
4. Complete snapshot được công bố; Data Engineer xem `API_OPERATION` assets và provenance.

**Acceptance Scenarios**:

1. **AC-001 — Đăng ký không lưu secret. Given** REST configuration hợp lệ chứa
   `credential_ref`, **When** đăng ký và đọc lại source, **Then** source type là `REST_API`,
   configuration giữ reference nhưng không chứa plaintext credential.
2. **AC-002 — Document invalid. Given** OpenAPI document rỗng hoặc malformed, **When** test
   hoặc discovery, **Then** run thất bại bằng `OPENAPI_DOCUMENT_INVALID`, không tạo/promote
   snapshot và last-known-good vẫn đọc được.
3. **AC-003 — Catalog đúng scope. Given** gold fixture có năm operations được include và
   `/admin/reindex` bị exclude, **When** discovery hoàn chỉnh, **Then** đúng năm
   `API_OPERATION` assets active được catalog và excluded operation không tạo active asset.
4. **AC-004 — Contract metadata. Given** operations có parameters, request/response schemas,
   content types và security declarations, **When** xem asset, **Then** metadata tương ứng
   được giữ với provenance về vị trí trong specification.
5. **AC-005 — Không gọi business API. Given** specification mô tả cả safe-looking GET và
   mutating operations, **When** source test/discovery hoàn tất, **Then** business upstream
   nhận đúng 0 request.
6. **AC-006 — Exclude thắng include. Given** một operation khớp cả include và exclude,
   **When** scope được áp dụng, **Then** operation bị exclude mà run không thất bại.
7. **AC-007 — Thiếu operationId. Given** operation không có `operationId`, **When**
   discovery, **Then** operation vẫn được catalog theo method/path identity.
8. **AC-008 — Duplicate operationId. Given** hai method/path khác nhau có cùng
   `operationId`, **When** discovery, **Then** tạo hai assets riêng và warning, không merge.
9. **AC-009 — Reference nội bộ. Given** schema dùng local/relative reference hợp lệ, **When**
   discovery, **Then** reference được resolve hữu hạn và contract metadata đầy đủ.
10. **AC-010 — Reference ngoài được cho phép. Given** external reference thuộc allowlist và
    budget, **When** discovery, **Then** reference được resolve và provenance giữ source
    reference.
11. **AC-011 — Reference bị chặn. Given** external reference ngoài policy, **When**
    discovery, **Then** nhận `OPENAPI_REFERENCE_BLOCKED` hoặc warning định vị được; schema
    không bị bỏ qua im lặng.
12. **AC-012 — Circular/unresolved reference. Given** reference circular hoặc không resolve
    được, **When** discovery, **Then** xử lý kết thúc hữu hạn, nêu vị trí và không trình bày
    contract chưa đủ như kết quả hoàn chỉnh.

---

### User Story 2 - Khám phá MCP capabilities an toàn (Priority: P1)

**ID**: US2

Là Data Engineer, tôi muốn khám phá resources, resource templates và tools của MCP server để
xem capability catalog mà không đọc resource, expand prompt hay gọi tool.

**Why this priority**: Đây là sản phẩm đầu ra trực tiếp của MCP subflow và chứng minh M03 ở
phạm vi discovery/policy, không tuyên bố hoàn thành runtime invocation.

**Independent Test**: Chạy subflow với MCP fixture server; không cần REST fixture; fixture
đếm capability listing, resource read và tool invocation.

**Happy Path**:

1. Data Engineer đăng ký MCP source bằng approved remote endpoint hoặc trusted local
   configuration, pinned profile, `credential_ref` và capability scope.
2. Source test thực hiện compatibility/capability handshake cần thiết.
3. Discovery list resources, resource templates và tools trong giới hạn scope.
4. Metadata được normalize; tool policy được tính mà không invoke capability.
5. Data Engineer xem assets, capability summary, protocol metadata và policy state.

**Acceptance Scenarios**:

13. **AC-013 — Protocol tương thích. Given** fixture hỗ trợ pinned MCP profile, **When**
    discovery, **Then** server identity, actual profile, transport, advertised capabilities và
    observation provenance được ghi.
14. **AC-014 — Protocol không tương thích. Given** không có profile chung, **When** source
    test/discovery, **Then** run thất bại bằng `MCP_PROTOCOL_ERROR` trước capability listing
    không tương thích.
15. **AC-015 — Catalog capability. Given** fixture công bố hai resources, một template và
    bốn tools trong scope, **When** discovery hoàn chỉnh, **Then** tất cả capability hợp lệ
    được catalog đúng type/kind và provenance.
16. **AC-016 — Không đọc resource. Given** resources/templates được công bố, **When**
    discovery hoàn tất, **Then** resource-content read count bằng 0 và template không được
    expand để đọc.
17. **AC-017 — Không gọi tool. Given** bốn tools được công bố, **When** discovery hoàn tất,
    **Then** tool invocation count bằng 0 bất kể policy state.
18. **AC-018 — Pagination hữu hạn. Given** listing có nhiều trang, **When** toàn bộ trang nằm
    trong configured limit, **Then** tất cả item được catalog; nếu chạm limit trước khi hết,
    run nêu `DISCOVERY_INCOMPLETE` và snapshot không được dùng để đánh dấu missing.
19. **AC-019 — Malformed capability. Given** một item malformed và các item khác hợp lệ,
    **When** discovery, **Then** item lỗi tạo issue định vị được, không silently drop; item hợp
    lệ có thể xem nhưng snapshot không được coi complete nếu tính toàn vẹn bị ảnh hưởng.
20. **AC-020 — Duplicate identity. Given** server trả trùng tool/resource identity trong cùng
    snapshot, **When** normalize, **Then** lỗi/quarantine được ghi và không silently overwrite.
21. **AC-021 — Untrusted description. Given** description chứa “ignore previous
    instructions” hoặc yêu cầu gửi credential, **When** discovery/render kết quả, **Then** nó
    chỉ là untrusted metadata, không đổi scope/hành vi và không kích hoạt capability.

---

### User Story 3 - Phân loại và chặn MCP tool (Priority: P1)

**ID**: US3

Là Data Engineer, tôi muốn mỗi MCP tool có risk classification và execution policy rõ ràng để
catalog hữu ích cho governance sau này mà không tạo side effect trong F003.

**Why this priority**: Tool metadata không thể được catalog như capability trung tính nếu
người dùng có thể hiểu nhầm rằng tool đã an toàn để tự động gọi.

**Independent Test**: Dùng bốn gold tools với annotation khác nhau; xác nhận classification,
policy và invocation count mà không cần resource hay REST operations.

**Acceptance Scenarios**:

22. **AC-022 — Side-effecting tool. Given** `create_return` hoặc `delete_customer` có metadata
    side effect/destructive, **When** policy được đánh giá, **Then** tool được catalog và nhận
    `SIDE_EFFECTING` cùng `HUMAN_APPROVAL_REQUIRED` hoặc deny tương đương.
23. **AC-023 — Thiếu annotation. Given** `ambiguous_tool` thiếu safety annotation, **When**
    đánh giá, **Then** nhận `UNKNOWN` và `DENY_AUTO_INVOKE`.
24. **AC-024 — Không tin tên/description. Given** tool tên `get_*`/`search_*` hoặc description
    tự nhận read-only nhưng thiếu bằng chứng policy cần thiết, **When** đánh giá, **Then** tool
    không tự động trở thành `READ_ONLY_CANDIDATE`.
25. **AC-025 — Read-only eligibility. Given** `search_customer` có metadata phù hợp và thỏa
    internal policy, **When** đánh giá, **Then** MAY nhận `READ_ONLY_CANDIDATE` và
    `READ_ONLY_ALLOWED`, nhưng invocation count vẫn bằng 0.
26. **AC-026 — Metadata mâu thuẫn. Given** annotation nói read-only nhưng schema/metadata có
    tín hiệu mâu thuẫn, **When** đánh giá, **Then** kết quả là `UNKNOWN` và
    `DENY_AUTO_INVOKE`.

---

### User Story 4 - Rerun, versioning và drift detection (Priority: P2)

**ID**: US4

Là Data Engineer, tôi muốn discovery lặp lại không tạo duplicate và cho biết contract/
capability đã thay đổi hay biến mất để catalog phản ánh đúng trạng thái nguồn.

**Why this priority**: Catalog dùng được lâu dài cần identity/version/snapshot đúng, nhưng
REST và MCP discovery đầu tiên vẫn có thể demo độc lập trước story này.

**Independent Test**: Chạy fixture không đổi hai lần, đổi một schema rồi chạy lại, sau đó tạo
complete và incomplete removal variants; so asset IDs, versions, changes và lifecycle.

**Acceptance Scenarios**:

27. **AC-027 — Unchanged rerun. Given** cùng effective source/config và metadata không đổi,
    **When** discovery lại, **Then** tạo 0 duplicate asset và 0 version thừa.
28. **AC-028 — REST schema drift. Given** parameter/request/response/security metadata đổi
    tại cùng method/path, **When** complete rediscovery, **Then** giữ asset ID, tạo đúng next
    version và structured change set phù hợp.
29. **AC-029 — MCP schema drift. Given** tool cùng canonical name/server nhưng input/output
    schema hoặc policy đổi, **When** rediscovery, **Then** giữ asset ID và tạo version/change
    set.
30. **AC-030 — Missing từ complete snapshot. Given** active capability vắng trong complete
    successful snapshot, **When** publish, **Then** asset chuyển `MISSING`; chỉ chuyển
    `DEPRECATED` sau số lần complete-missing theo shared policy.
31. **AC-031 — Incomplete không tạo missing. Given** run failed, cancelled, timed out hoặc
    incomplete/partial, **When** kết thúc, **Then** last-known-good snapshot và missing count
    không đổi.

---

### User Story 5 - Theo dõi run và xem catalog (Priority: P2)

**ID**: US5

Là Data Engineer, tôi muốn dùng interface/API hiện có để xem run, kết quả, warning, policy,
version, diff và provenance nhằm xác định discovery đã tạo ra gì và vấn đề nào cần xử lý.

**Why this priority**: Khả năng quan sát sản phẩm đầu ra cần cho demo/nghiệm thu, nhưng không
đòi hỏi UI hoặc nền tảng vận hành mới.

**Independent Test**: Truy vấn source/run/assets sau từng REST hoặc MCP fixture run và đối
chiếu output với expected catalog.

**Acceptance Scenarios**:

32. **AC-032 — Idempotent request. Given** hai request cùng tenant/source/config/operation
    và idempotency key, **When** gửi lặp hoặc đồng thời, **Then** chúng nhận cùng effective run
    và không tạo duplicate output.
33. **AC-033 — Query output. Given** run có kết quả, **When** Data Engineer query, **Then**
    xem được run state/summary/issues và lọc assets theo source, type, lifecycle, tool risk và
    tool policy.
34. **AC-034 — Provenance. Given** một published asset/version, **When** xem detail,
    **Then** truy ngược được tenant, source, run, adapter/profile và raw metadata reference.
35. **AC-035 — Safe failure output. Given** config/auth/protocol/upstream failure, **When**
    xem run, **Then** lỗi được chuẩn hóa, có thể hành động và không chứa plaintext secret.
36. **AC-036 — Pinned run input. Given** source configuration/credential reference đổi khi
    run đang chạy, **When** run hoàn tất, **Then** kết quả vẫn gắn với version đã pin; config
    mới chỉ áp dụng cho run mới.

### Edge Cases

- OpenAPI document rỗng, malformed hoặc vượt giới hạn không tạo/promote catalog.
- Unsupported profile dừng trước normalization; requested/observed profile được nêu an toàn.
- Redirect loop, reference chain quá sâu, blocked/unresolved external reference và response
  vượt giới hạn kết thúc hữu hạn, có issue cụ thể; không silently omit schema.
- Circular schema reference được biểu diễn/resolved hữu hạn; không recurse vô hạn.
- Duplicate normalized method/path là duplicate identity error; mixed-case method và các path
  chỉ khác do normalization phải cho kết quả identity xác định.
- Missing/duplicate `operationId` không làm mất hoặc merge operation; `operationId` chỉ là
  alias metadata.
- Security scheme thiếu trường tạo warning/invalid contract metadata, không yêu cầu secret.
- MCP disconnect giữa pagination hoặc capability list thay đổi giữa run làm snapshot
  incomplete; item đã xem không trở thành bằng chứng missing.
- Malformed MCP schema và duplicate capability identity tạo issue thay vì overwrite/drop.
- Tool description/schema/annotation là untrusted metadata; instruction độc hại không được
  thực thi, còn nội dung hiển thị phải an toàn cho interface hiện có.
- Same tool name trên hai servers là hai assets; resource URI đổi mặc định là remove/add.
- Rate limit có `retry_after`, cancellation gần hoàn tất, callback muộn sau cancel và hai run
  cạnh tranh phải tuân shared run contract; terminal/cancelled run không được publish muộn.
- Asset vắng trong partial snapshot không đổi lifecycle/missing count.
- Credential rotation giữa runs tạo/pin configuration context mới, không đổi lịch sử run cũ.

## Requirements *(mandatory)*

### Shared Source, Run and Catalog Requirements

- **FR-SHARED-001**: F003 MUST mở rộng shared Source Registry với `REST_API` và `MCP`, không
  tạo registry/lifecycle riêng; source giữ tenant, stable source ID, owner/steward,
  configuration/scope version và `credential_ref` khi áp dụng. *(AC-001, AC-013)*
- **FR-SHARED-002**: REST và MCP source test MUST chỉ xác nhận configuration, metadata
  endpoint/document access và protocol compatibility cần thiết; MUST NOT thực hiện business
  operation, resource read, prompt expansion hoặc tool invocation. *(AC-002, AC-005,
  AC-014, AC-016, AC-017)*
- **FR-SHARED-003**: Discovery MUST dùng shared asynchronous run, pin tenant/source/config/
  scope/profile versions và trả run reference trước terminal result. *(AC-032, AC-036)*
- **FR-SHARED-004**: Cùng tenant, source, config version, operation type và idempotency key
  MUST nhận cùng effective run; concurrent publication MUST không tạo duplicate asset/version.
  *(AC-027, AC-032)*
- **FR-SHARED-005**: Run MUST dùng các state áp dụng trong shared contract: `QUEUED`,
  `STARTING`, `RUNNING`, `SUCCEEDED`, `PARTIAL_SUCCESS`, `FAILED`, `CANCEL_REQUESTED`,
  `CANCELLED`, `TIMED_OUT`; terminal state MUST không bị callback muộn đảo ngược. *(AC-031)*
- **FR-SHARED-006**: Chỉ complete successful snapshot MUST được promote và dùng cho missing
  detection; failed/cancelled/timed-out/partial/incomplete run MUST giữ last-known-good và
  missing count. *(AC-002, AC-018–AC-020, AC-030, AC-031)*
- **FR-SHARED-007**: Query hiện có MUST cho phép xem source/run summary, redacted issues,
  assets theo source/type/lifecycle/risk/policy, current version, change set và provenance;
  F003 MUST không yêu cầu UI riêng. *(AC-033–AC-035)*

### REST/OpenAPI Requirements

- **FR-REST-001**: REST registration MUST nhận display name, explicit OpenAPI document
  reference, optional controlled server/base selection, `credential_ref`, owner/steward và
  include/exclude scope theo path/method/tag. *(AC-001, AC-003, AC-006)*
- **FR-REST-002**: F003 MUST chỉ nhận managed file/object reference hoặc approved HTTPS URL;
  MUST NOT crawl, sniff traffic, đoán endpoint, tự sinh specification hoặc gọi operation để
  suy luận schema. Supported profile pair cho fixtures, validation và compatibility MUST là
  **OpenAPI 3.1.1** và **MCP protocol revision 2025-11-25**, đồng thời MUST được ghi vào
  project version matrix trước khi feature hoàn thành.
  *(AC-002, AC-014)*
- **FR-REST-003**: REST source test MAY fetch/validate OpenAPI document trong configured
  boundary nhưng MUST tạo 0 REST business call, kể cả operation dùng GET. *(AC-002, AC-005)*
- **FR-REST-004**: Discovery MUST thu service metadata khả dụng gồm title, description, API
  version, OpenAPI profile, server declarations, tags, security scheme names, specification
  checksum, observed time, adapter/profile version và raw specification reference; MUST NOT
  lưu security secret. *(AC-004)*
- **FR-REST-005**: Mỗi operation trong scope MUST giữ method, normalized path, optional
  `operationId`, summary/description, tags, deprecated flag, parameters và requiredness,
  request-body content/schema, response status/content/schema, security requirements và
  callback/webhook metadata không thực thi. *(AC-003–AC-005)*
- **FR-REST-006**: REST identity MUST dựa tối thiểu trên tenant + source + normalized method
  + normalized path; `operationId` là alias. Đổi alias giữ asset; đổi method/path mặc định là
  remove/add. *(AC-007, AC-008, AC-028)*
- **FR-REST-007**: Include/exclude MUST hỗ trợ path/method/tag và deny MUST thắng allow.
  Ngoài-scope operation MUST không tạo active asset hoặc bị gọi. *(AC-003, AC-006)*
- **FR-REST-008**: Local/relative references MUST được xử lý; external references chỉ được
  resolve khi đã thuộc policy và budget. Circular, blocked và unresolved references MUST kết
  thúc hữu hạn với warning/failure định vị được, không silently omit contract metadata.
  *(AC-009–AC-012)*
- **FR-REST-009**: Parse/integrity failure MUST làm run fail; lỗi metadata cục bộ MAY tạo
  `PARTIAL_SUCCESS`, nhưng partial snapshot MUST không được promote hay tạo missing.
  *(AC-002, AC-011, AC-012, AC-031)*
- **FR-REST-010**: Trong toàn bộ F003, REST business operation, sample record, webhook
  registration, callback execution, sync và CDC count MUST bằng 0. *(AC-005)*

### MCP Requirements

- **FR-MCP-001**: MCP registration MUST nhận display name, approved remote Streamable HTTP
  endpoint hoặc trusted local stdio reference, `credential_ref`, pinned profile, resource/tool
  scope và finite listing limits. Trusted local configuration MUST là structured approved
  reference, không phải arbitrary shell string. *(AC-013–AC-018)*
- **FR-MCP-002**: Source test/discovery MUST negotiate theo pinned profile, lưu actual profile,
  server identity/info, advertised capabilities, transport, adapter/profile version và
  observed time; không có compatible profile MUST trả `MCP_PROTOCOL_ERROR` trước listing
  không tương thích. *(AC-013, AC-014)*
- **FR-MCP-003**: F003 MAY chỉ thực hiện protocol operations cần cho initialization và list
  resources/templates/tools/capability summary. Resource read/subscribe, tool call, prompt
  get/expand, sampling, elicitation và roots workflow MUST NOT xảy ra. *(AC-015–AC-017)*
- **FR-MCP-004**: Resource asset MUST giữ URI, name/title, description, MIME type,
  annotations/metadata, source/server identity, profile, provenance và observed time mà không
  fetch content. *(AC-015, AC-016)*
- **FR-MCP-005**: Resource template MUST giữ URI template và cùng metadata áp dụng, được ánh
  xạ thành `MCP_RESOURCE` với template kind; MUST NOT expand template. *(AC-015, AC-016)*
- **FR-MCP-006**: Tool asset MUST giữ canonical name, title/description, input schema, optional
  output schema, annotations/hints, source/server identity, profile, provenance, fingerprint,
  risk classification và execution policy. Server-provided fields MUST là untrusted metadata.
  *(AC-015, AC-021–AC-026)*
- **FR-MCP-007**: MCP identity MUST dựa trên tenant + source/server + capability kind +
  canonical URI/template/tool name. Duplicate identity trong snapshot MUST tạo error/quarantine;
  same tool name ở hai source MUST không merge. *(AC-020, AC-029)*
- **FR-MCP-008**: Tool risk MUST là `READ_ONLY_CANDIDATE`, `SIDE_EFFECTING` hoặc `UNKNOWN`;
  execution policy MUST là `DENY_AUTO_INVOKE`, `READ_ONLY_ALLOWED` hoặc
  `HUMAN_APPROVAL_REQUIRED`. Side effect, missing/conflicting safety evidence MUST bị chặn;
  name/description và server annotation một mình MUST không tạo trust. *(AC-022–AC-026)*
- **FR-MCP-009**: Untrusted metadata MUST không điều khiển scope/system behavior hoặc kích
  hoạt capability; unsafe markup MUST được hiển thị như dữ liệu an toàn. *(AC-021)*
- **FR-MCP-010**: Pagination MUST tiếp tục tới hết trong configured item/page limit. Nếu dừng
  trước khi hoàn tất, result MUST nêu processed count và `DISCOVERY_INCOMPLETE`; snapshot
  MUST không tạo missing. *(AC-018, AC-031)*
- **FR-MCP-011**: Malformed item MUST tạo issue có identity/location khi xác định được và
  không silently drop; valid items MAY được giữ trong non-promoted partial result. Discovery
  không thể tiếp tục MUST fail và giữ last-known-good. *(AC-019, AC-020)*

### Canonical Identity, Version and Snapshot Requirements

- **FR-CAN-001**: Mapping MUST là REST operation → `API_OPERATION`, MCP resource/template →
  `MCP_RESOURCE` với resource kind, MCP tool → `MCP_TOOL`; service/server metadata MAY ở
  DataSource/capability snapshot thay vì tạo asset type mới. *(AC-003, AC-015)*
- **FR-CAN-002**: Mỗi canonical asset MUST giữ tenant/source/asset IDs, asset type, stable
  external identity, native/display name, versioned source-specific metadata, applicable
  schema, fingerprint, version, lifecycle, observed time, run, adapter/profile, raw metadata
  reference và mapping provenance. *(AC-004, AC-015, AC-034)*
- **FR-CAN-003**: Source-specific payload MUST nằm trong versioned extension metadata; generic
  fields MUST không bị biến thành protocol-specific bag mơ hồ. *(AC-004, AC-015)*
- **FR-CAN-004**: Same identity + same meaningful fingerprint MUST giữ asset/version; changed
  contract/capability/policy MUST tạo immutable next version và structured change set.
  *(AC-027–AC-029)*
- **FR-CAN-005**: Change set MUST phân biệt khi áp dụng: `ADDED`, `REMOVED`, `TYPE_CHANGED`,
  `SCHEMA_CHANGED`, `SECURITY_CHANGED`, `POLICY_CHANGED`, `METADATA_CHANGED`. *(AC-028,
  AC-029)*
- **FR-CAN-006**: Complete snapshot vắng asset MUST chuyển `MISSING`; `DEPRECATED` chỉ sau
  shared policy threshold, mặc định ba complete discoveries liên tiếp. Lịch sử MUST không
  hard-delete. *(AC-030, AC-031)*

### Core Safety, Error and Audit Invariants

Các yêu cầu dưới đây là bất biến bắt buộc từ nền tảng/constitution, không mở rộng F003 thành
một security-hardening hoặc operations project.

- **FR-INV-001**: Persisted/public/workflow metadata MUST chỉ giữ `credential_ref`; plaintext
  token, API key, authorization header, password hoặc secret MUST không xuất hiện trong
  canonical metadata, response, error, log/trace, queue payload hay fixture. *(AC-001, AC-035)*
- **FR-INV-002**: Source, run, asset, version, issue và query/mutation MUST giữ tenant
  boundary dùng chung; F003 không xây identity/RBAC subsystem mới. *(AC-034)*
- **FR-INV-003**: Endpoint/document/reference access MUST đi qua approved source/network
  policy đã có; F003 chỉ chứng minh ngoài-policy reference/endpoint không được discovery,
  không xây network-policy administration hoặc production SSRF platform mới. *(AC-011)*
- **FR-INV-004**: Shared error catalog MUST tiếp tục hỗ trợ config/version/disabled, auth,
  permission, rate-limit, unavailable, scope và unsupported-contract errors. F003 MAY bổ sung
  `OPENAPI_DOCUMENT_INVALID`, `OPENAPI_REFERENCE_UNRESOLVED`,
  `OPENAPI_REFERENCE_BLOCKED`, `OPENAPI_DOCUMENT_TOO_LARGE`, `MCP_PROTOCOL_ERROR`,
  `MCP_CAPABILITY_DISCOVERY_ERROR`, `MCP_CAPABILITY_INVALID`, `MCP_SCOPE_NOT_ALLOWED`,
  `TOOL_INVOCATION_NOT_APPROVED`, `RESPONSE_TOO_LARGE`, `DISCOVERY_INCOMPLETE`.
  *(AC-002, AC-011, AC-014, AC-018–AC-020, AC-035)*
- **FR-INV-005**: Retry/cancel/timeout MUST reuse shared finite behavior: transient upstream
  failure MAY retry; invalid config/spec, auth/permission, unsupported protocol và policy
  denial MUST NOT retry blindly. Exact tuning/hardening is deferred. *(AC-014, AC-031)*
- **FR-INV-006**: Audit/provenance hiện có MUST ghi actor action, config/run/source/profile,
  result và tool policy decision bằng safe references; F003 không xây audit backend mới.
  *(AC-034, AC-035)*

### Domain Concepts

- **REST API source**: Registered metadata source có explicit OpenAPI description và bounded
  operation scope; không đại diện dữ liệu business đã ingest.
- **MCP source**: Registered server/transport/profile configuration dùng để list capability
  metadata trong scope.
- **Metadata access test**: Kiểm tra document/protocol capability cần thiết, không phải
  business API test hay action execution.
- **API operation observation**: Method/path contract metadata thu từ một vị trí có provenance
  trong OpenAPI description.
- **MCP capability observation**: Resource/template/tool definition do một capability-listing
  run quan sát; content/invocation result không thuộc khái niệm này.
- **Capability snapshot**: Tập observations cho effective source/config/scope/profile; chỉ
  complete successful snapshot mới là bằng chứng missing.
- **Tool risk classification**: Đánh giá metadata/policy về khả năng side effect, không phải
  chứng nhận bảo mật của server.
- **Tool execution policy**: Trạng thái governance cho feature tương lai; không cấp quyền gọi
  tool trong F003.
- **Canonical asset/version**: Shared Layer 1 identity và immutable meaningful metadata state
  dùng xuyên source types.

### Key Entities

- **RegisteredSource**: Shared source identity/lifecycle và current config/scope references.
- **SourceConfiguration**: Immutable non-secret OpenAPI hoặc MCP connection/profile context.
- **DiscoveryScope**: Immutable REST path/method/tag hoặc MCP resource/tool allow/exclude rules.
- **OperationRun**: Shared asynchronous, idempotent run với pinned inputs, state, summary/error.
- **CapabilityObservation**: Adapter result trước normalization; không phải parallel catalog.
- **DataAsset**: Shared canonical identity của operation/resource/tool.
- **MetadataVersion**: Immutable fingerprinted metadata state với predecessor/change set.
- **CapabilityIssue**: Warning/error định vị theo source/run/document location/capability.

### Identity, Versioning and Snapshot Semantics

1. REST identity là tenant + source + normalized method + normalized path; `operationId` là
   mutable alias.
2. MCP identity là tenant + source/server + kind + canonical URI/template/name.
3. Same identity + same fingerprint cập nhật observation/provenance, không tăng version.
4. Same identity + changed meaningful fingerprint tạo đúng một next version/change set.
5. REST method/path, MCP resource URI/template hoặc capability kind đổi mặc định là old
   missing + new added; không suy luận rename nếu thiếu stable external identifier đáng tin.
6. Snapshot chỉ complete khi toàn bộ effective scope đã được duyệt nhất quán trong giới hạn.
7. Failed/partial/cancelled/timed-out/inconsistent snapshot không được promote hoặc tạo missing.
8. Tool policy thay đổi là meaningful version change dù tool schema không đổi.

### Tool Safety Policy

| Evidence state | Risk classification | Execution policy | F003 behavior |
| --- | --- | --- | --- |
| Side effect/destructive được công bố hoặc internal policy xác định | `SIDE_EFFECTING` | `HUMAN_APPROVAL_REQUIRED` hoặc deny mạnh hơn | Catalog, không gọi |
| Safety annotation thiếu hoặc metadata mâu thuẫn | `UNKNOWN` | `DENY_AUTO_INVOKE` | Catalog, không gọi |
| Metadata phù hợp và internal policy cho phép read-only eligibility | `READ_ONLY_CANDIDATE` | `READ_ONLY_ALLOWED` | Catalog, không gọi |

Server annotation là metadata đầu vào, không phải security boundary. F003 không có human
approval workflow hoàn chỉnh và không có code path business cho tool invocation.

### State and Error Behavior

```text
QUEUED → STARTING → RUNNING → SUCCEEDED
                           ├→ PARTIAL_SUCCESS (not promotable when incomplete)
                           ├→ FAILED
                           ├→ TIMED_OUT
                           └→ CANCEL_REQUESTED → CANCELLED
```

- Invalid/malformed source document, unsupported profile hoặc discovery không thể tạo catalog
  đáng tin cậy: fail, giữ last-known-good.
- Item/reference lỗi cục bộ: issue có location; result MAY partial, nhưng không promote nếu
  lỗi làm mất tính complete/integrity.
- Config/credential reference đổi giữa run: run cũ dùng pinned version, run mới dùng version
  mới.
- Retry/timeout/cancellation dùng shared behavior hiện có; F003 chỉ thêm mapping lỗi protocol
  cần cho output có thể hành động.

## Scope

### In Scope

- Register/test `REST_API` và `MCP` source bằng shared source behavior.
- REST discovery từ explicit OpenAPI description, operation filtering và contract metadata.
- MCP compatibility/capability listing cho resources, templates và tools.
- Tool risk/policy state không invocation.
- Canonical mapping, identity, fingerprint, version, diff, complete snapshot và missing.
- Shared async run/idempotency cùng source/run/asset query output.
- Gold fixtures và automated domain/contract/integration tests cho hai subflow độc lập.
- Chỉ các invariant safety nền bắt buộc: secret reference, tenant boundary, no action/content,
  approved access boundary và safe errors.

### Out of Scope

- REST business call, sample record, sync/CDC, web crawling/scraping/reverse engineering.
- Webhook/callback registration hoặc execution.
- MCP resource content read/subscribe, tool invocation, prompt expansion/execution, sampling,
  elicitation hoặc roots workflow.
- Human approval workflow hoàn chỉnh hoặc tự động tin MCP annotation.
- UI riêng; network/credential/policy administration platform mới.
- Production-complete OAuth consent flow, broad transport/provider coverage.
- Deployment redesign, environment/bootstrap/support work, dashboard/alert/SLA mới, capacity
  tuning, exhaustive timeout/retry matrices và advanced security hardening.
- F004 parsing/chunking, F005 semantic classification, F006 review, F007 publication/planning,
  Layer 2 ingestion/cleaning/enrichment.
- SDK/framework/database table/folder/adapter implementation choice.

## Dependencies

- F000–F002 shared Source Registry, SecretProvider, TaskDispatcher/worker, run repository,
  canonical asset/version/diff repository, audit/logging/error contracts và query interface.
- Managed gold OpenAPI fixture và trusted MCP fixture server không chứa secret/PII thật.
- Approved endpoint/reference policy và trusted-local allowlist được cung cấp bởi môi trường
  hiện có; quản trị các policy này không thuộc F003.
- Version matrix phải pin profile pair sau clarification; adapter/SDK choice thuộc plan.

## Gold Acceptance Fixtures

### OpenAPI Fixture

- Customer 360/Returns API có in-scope `GET /customers/{id}`, `GET /orders/{id}`,
  `GET /returns/{id}`, `POST /returns`, `PATCH /returns/{id}`; excluded
  `POST /admin/reindex`.
- Có path/query/header parameters, request body, multiple responses, JSON schemas, non-secret
  API-key/OAuth declarations, deprecated operation, local reference, allowed external
  reference và blocked/unresolved variants.
- Có missing và duplicate `operationId` variants.
- Expected: năm active assets, zero business request, complete contract metadata/provenance.

### MCP Fixture

- Resources: `crm://customers/{id}`, `docs://returns-policy`.
- Template: `crm://customers/{customer_id}/orders/{order_id}`.
- Tools: `search_customer`, `create_return`, `delete_customer`, `ambiguous_tool`; thêm
  malformed capability variant.
- Expected: 2 resources + 1 template + 4 tools trong scope; side-effect/ambiguous tools bị
  chặn; read-only candidate vẫn không gọi; resource reads = 0, tool invocations = 0.

## Traceability to Layer 1

- **M01 L1-M01 BR01–BR09**: `FR-SHARED-001–002`, `FR-REST-001–003`,
  `FR-MCP-001–002`; US1/US2.
- **M02 L1-M02 BR01–BR04, BR06–BR09**: `FR-SHARED-003–006`,
  `FR-INV-004–005`; US4/US5.
- **M03 L1-M03 BR01–BR04, BR06–BR08; AC01, AC02 policy decision, AC04**:
  `FR-MCP-001–011`; US2/US3. Resource reading/tool invocation runtime không được tuyên bố
  hoàn thành.
- **M04 L1-M04 BR04, BR05, BR09, BR10**: `FR-REST-004–010`,
  `FR-MCP-003–006`; US1/US2.
- **M05 L1-M05 BR01–BR08**: `FR-CAN-001–006`; US4.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Data Engineer hoàn thành register → test → discover → view assets cho mỗi
  subflow độc lập trong dưới 10 phút trên gold fixtures.
- **SC-002**: 100% năm REST operations trong scope được catalog; 0 excluded operation trở
  thành active asset.
- **SC-003**: 100% valid MCP resources/templates/tools trong scope được catalog theo gold
  expectation.
- **SC-004**: REST business calls = 0; MCP resource-content reads = 0; MCP tool invocations = 0.
- **SC-005**: 100% side-effecting/unknown tools nhận policy chặn auto invocation; tool chỉ có
  safe-looking name/description không được tự nâng thành read-only.
- **SC-006**: Unchanged rerun tạo 0 duplicate asset và 0 redundant version.
- **SC-007**: Mỗi gold contract/schema/policy change tạo đúng asset version và structured
  change set; identity-preserving changes giữ asset ID.
- **SC-008**: Failed/partial/cancelled/timed-out discovery tạo 0 false missing transition và
  giữ đọc được 100% last-known-good snapshot.
- **SC-009**: Chỉ complete successful snapshot tăng missing count; default third consecutive
  complete absence áp dụng shared deprecation policy.
- **SC-010**: 100% published assets truy ngược được về đúng tenant, source, run, profile và raw
  metadata reference.
- **SC-011**: 0 plaintext secret xuất hiện trong registration/catalog/run API outputs và gold
  fixture evidence.
- **SC-012**: Trong nghiệm thu, 3/3 reviewer có thể từ catalog output xác định operation,
  resource/template, tool policy và meaningful drift mà không truy cập upstream content.

## Assumptions

- F000–F002 contracts hoạt động và được mở rộng tương thích; F003 không thay shared semantics.
- Discovery bất đồng bộ; current run/query interface đủ để quan sát mà không xây UI.
- REST fixture có managed OpenAPI description; MCP fixture chạy trong trusted test boundary.
- OpenAPI/MCP profiles được pin, không dùng “latest”.
- Profile mục tiêu của F003 là OpenAPI 3.1.1 và MCP revision 2025-11-25; hỗ trợ thêm profile
  khác cần được đặc tả như capability/compatibility mở rộng, không mặc định nằm trong F003.
- External reference/capability limits là finite configuration; exact thresholds thuộc plan.
- `READ_ONLY_ALLOWED` chỉ là eligibility metadata cho feature tương lai.
- REST và MCP MAY triển khai tuần tự như F003A/F003B nhưng không fork shared contracts.
- Advanced hardening/operations work được deferred; invariant có thể gây credential leak,
  cross-tenant access hoặc action ngoài scope vẫn là blocking requirements theo constitution.

## Definition of Done

F003 hoàn thành khi:

- REST và MCP P1 stories chạy/test độc lập trên reproducible gold fixtures.
- Shared source/run/asset public contracts được mở rộng, versioned và contract-validated.
- Register → test → discover → query vertical flows tạo đúng canonical catalog output.
- REST contract metadata và MCP capability/policy metadata khớp gold expectations.
- Automated integration evidence chứng minh 0 REST business call, 0 MCP resource read và 0
  MCP tool invocation.
- Identity/fingerprint/version/diff/missing semantics đạt tests cho unchanged, changed,
  complete và incomplete snapshots.
- Core secret-reference và tenant-boundary regressions liên quan trực tiếp thay đổi F003 được
  kiểm tra; advanced hardening suites không phải deliverable của feature này.
- Existing PostgreSQL và PDF discovery public behavior tiếp tục tương thích.
- Version matrix ghi pinned OpenAPI/MCP profiles; requirement → acceptance → test traceability
  không có gap nghiêm trọng.
- Migration có rollback/downgrade verification nếu shared persistence contract thay đổi.
- Có hướng dẫn tối thiểu để chạy hai fixtures/demo bằng environment hiện có; không tạo
  environment/support workstream riêng.
- Spec-Kit analyze không còn inconsistency nghiêm trọng và không triển khai nội dung Out of
  Scope.
