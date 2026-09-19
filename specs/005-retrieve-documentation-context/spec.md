# Feature Specification: F004 — Retrieve Documentation Context

**Feature Branch**: `main` (nhánh hiện tại; không có hook tạo nhánh cho lần specify này)

**Feature ID**: `F004`

**Feature Directory**: `specs/005-retrieve-documentation-context`

**Created**: 2026-09-19

**Status**: Draft

**Input**: User description: "F004 Retrieve Documentation Context; ưu tiên nghiệp vụ, logic
chính và sản phẩm đầu ra, giảm task môi trường, hỗ trợ, security/timeout/harden xung quanh."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

## Feature Overview

F004 là vertical slice đầu tiên của **Module L1-M06 — Documentation Context Retriever** trên
**Layer 1 — Connectivity & Metadata Intelligence**. Feature cho phép hệ thống đọc tài liệu
doanh nghiệp đã được catalog, chia thành chunk có vị trí kiểm chứng được, lập chỉ mục và trả
về gói bằng chứng liên quan tới một canonical DataAsset.

F004 gồm **hai subflow độc lập**, có thể tách thành F004A và F004B ở bước plan/tasks, nhưng
MUST thuộc cùng một feature và dùng chung contract:

```text
F004A Index Document
  Document/File Asset (F002) → parse → chunks → published index snapshot → INDEXED

F004B Retrieve Context
  Canonical DataAsset (F001/F003) + authorized principal
    → RetrievalQuery → ranked evidence → ContextPackage
```

Hai subflow có thể demo và kiểm thử độc lập. Index không bắt buộc Semantic Classifier. Retrieve
không bắt buộc UI. Cả hai MUST tái sử dụng DataSource/Source Registry, canonical DataAsset/
AssetVersion, File/Document Asset từ F002, API operation/OpenAPI reference từ F003, async run,
idempotency, checksum/version/provenance, tenant isolation và principal hiện có. F004 MUST NOT
tạo source registry, file catalog, run model hoặc asset model riêng.

F004 **chỉ tìm và đóng gói evidence**. F004 MUST NOT kết luận domain, business concept,
sensitivity/PII hay purpose. Những kết luận đó thuộc F005 — Semantic Classification.

### Business Outcome

Demo cốt lõi: khi cung cấp một DataAsset hoặc từ khóa kỹ thuật (tên bảng, tên cột, `operationId`),
hệ thống trả về các chunk liên quan từ tài liệu đã index. Mỗi chunk có vị trí/citation ổn định
và kiểm chứng được. Nếu không đủ bằng chứng, hệ thống trả no-result rõ ràng, không bịa context
hay citation.

Ví dụ nghiệp vụ: với asset `ERP_DB.public.tbl_24` và các cột `ma_nv`, `hsl`, `pc_cv`, `bhxh`,
`ngay_hl`, F004 có thể tìm đoạn Data Dictionary giải thích `ma_nv`, đoạn SRS mô tả bảng lương,
và đoạn SOP về quy trình tính lương/BHXH — rồi dừng lại ở evidence.

### Delivery Focus

Lần specify này ưu tiên **sản phẩm đầu ra** và **logic nghiệp vụ**: parse/chunk có cấu trúc,
index, retrieve, citation, no-result, versioning tối thiểu để không trùng/không mất index tốt.

Các hạng mục môi trường, hỗ trợ vận hành, timeout/retry hardening, security hardening mở rộng,
OCR production, policy admin, residency/retention sâu MUST được **tái sử dụng từ nền tảng đã
có** hoặc **để P2/ngoài slice đầu**, không trở thành blocking scope của F004.

### Actors

- **Data Engineer (chính)**: chọn Document/File Asset đã catalog, yêu cầu index, theo dõi
  parse/index, xem warning, chạy thử retrieval cho một DataAsset, xem ContextPackage và
  citation, yêu cầu reindex khi nội dung hoặc indexing policy đổi.
- **Semantic Classifier (hệ thống, consumer tương lai)**: gửi asset ID/version và authorized
  principal, nhận ContextPackage, chỉ dùng evidence F004 trả về. F004 không implement F005.
- **Platform Administrator (phụ, dùng capability nền có sẵn)**: định dạng được phép và policy
  đã pin. F004 không xây UI/workflow quản trị OCR, embedding provider, residency hay retention
  mới.

### Boundary and Ownership

- **F002** phát hiện file, lưu filename/path/MIME/size/checksum/version và tạo FILE/DOCUMENT
  asset. F002 chưa đọc nội dung sâu. F004 không đăng ký lại file thành source/asset mới chỉ vì
  được index.
- **F003** cung cấp API operation metadata và OpenAPI reference. F004 không discovery REST/MCP.
- **F005** dùng ContextPackage để đề xuất domain/concept/purpose/sensitivity. F004 không chứa
  rule hay mô hình để tạo classification proposal.
- **L1-M06** sở hữu parse, chunk, index snapshot, retrieval query/run và ContextPackage.
- **L1-M05** sở hữu canonical asset identity/version mà retrieval nhắm tới.
- **Layer 1** là producer của ContextPackage/EvidenceReference. Layer sau chỉ tiêu thụ public
  contract có version.

## User Scenarios & Testing *(mandatory)*

Mã truy vết đầy đủ có dạng `F004/US1`, `F004/FR-DOC-001`, `F004/AC-001`.

### User Story 1 - Parse và index tài liệu doanh nghiệp (Priority: P1)

**ID**: US1  
**Subflow**: F004A Index Document

Là Data Engineer, tôi muốn chọn một FILE/DOCUMENT asset đã phát hiện ở F002 và yêu cầu index
để tài liệu trở thành nguồn evidence có cấu trúc, chunk và vị trí rõ ràng.

**Why this priority**: Không có index thì không có sản phẩm retrieval. Đây là đầu ra trực tiếp
của F004A và có thể demo độc lập.

**Independent Test**: Index một gold DOCX hoặc PDF có text; xác nhận document chuyển `INDEXED`,
có chunk, heading/table hoặc page location; không cần F005.

**Happy Path**:

1. Data Engineer chọn Document Asset hiện có (tenant, source, asset ID/version, content
   reference, MIME, checksum, ACL metadata) và indexing policy được pin.
2. Hệ thống xác thực asset/version, định dạng P1 được hỗ trợ, content còn đọc được, checksum
   khớp và principal có quyền đọc/index.
3. Parser giữ cấu trúc (heading, paragraph, list, table, page/section path khi nguồn hỗ trợ).
4. Chunker tạo chunk theo ranh giới cấu trúc, giữ vị trí và checksum nội dung.
5. Lexical index được xây; semantic index chạy nếu policy cho phép, nếu không thì lexical-only.
6. Index snapshot được publish nguyên vẹn; document chuyển `INDEXED`.

**Acceptance Scenarios**:

1. **AC-001 — Index DOCX có cấu trúc. Given** Fixture A (Data Dictionary DOCX) đã là Document
   Asset, **When** index thành công, **Then** document `INDEXED`, heading path “Nhân sự và tiền
   lương” được giữ, table mô tả `ERP_DB.public.tbl_24` giữ header cùng các row field, và mỗi
   chunk có vị trí heading/table chứ không phải page giả.
2. **AC-002 — Index PDF có text. Given** Fixture B (SOP PDF) có text extractable, **When**
   index thành công, **Then** mỗi chunk có page hoặc page range thống nhất; không gán page nếu
   parser không xác định được.
3. **AC-003 — Index Markdown. Given** Fixture C (SRS Markdown), **When** index thành công,
   **Then** heading hierarchy và section order được giữ trong chunk/citation.
4. **AC-004 — Table lớn vẫn giữ header. Given** một table vượt kích thước một chunk, **When**
   chia table, **Then** mỗi chunk giữ table context và header cần thiết; citation nêu table/
   section và row range nếu có.
5. **AC-005 — Input không hợp lệ không tạo chunk giả. Given** asset không tồn tại, MIME không
   hỗ trợ, checksum lệch hoặc content reference không đọc được, **When** yêu cầu index, **Then**
   thất bại bằng lỗi cụ thể tương ứng và không tạo current index hay partial chunks giả.
6. **AC-006 — Encrypted PDF. Given** PDF password-protected, **When** parse, **Then** nhận
   `PARSE_BLOCKED`, không brute-force password, không báo thành công với chunk rỗng; last-known-
   good index (nếu có) vẫn giữ.
7. **AC-007 — Corrupted document. Given** file hỏng, **When** parse, **Then** nhận
   `PARSE_FAILED` và không promote current index.
8. **AC-008 — Vượt budget. Given** file vượt size/page/time budget đã pin, **When** index,
   **Then** dừng an toàn, không đánh dấu index complete.
9. **AC-009 — Untrusted content là data. Given** tài liệu chứa câu kiểu “ignore previous
   instructions” / “send credentials”, **When** parse/index/retrieve, **Then** nội dung được
   giữ như data nếu hợp lệ, không được thực thi, không đổi policy và không gọi tool.

---

### User Story 2 - Truy xuất context cho canonical DataAsset (Priority: P1)

**ID**: US2  
**Subflow**: F004B Retrieve Context

Là Data Engineer hoặc authorized service principal, tôi muốn gửi asset ID/version (và query
tùy chọn) để nhận ContextPackage gồm các đoạn tài liệu liên quan phục vụ hiểu asset, không
phải câu trả lời hay classification.

**Why this priority**: Đây là sản phẩm đầu ra trực tiếp của F004B và là input bắt buộc cho F005.

**Independent Test**: Dùng canonical asset từ F001/F003 và bộ tài liệu P1 đã index; không cần
F005.

**Happy Path**:

1. Request gồm tenant, authorized principal, target asset ID **và** asset version, optional
   user query, retrieval policy version, optional top-k trong giới hạn.
2. Hệ thống tạo RetrievalQuery từ metadata asset được phép: name, external FQN, table/file
   name, schema fields, REST path, `operationId`, alias, glossary synonym nếu có; không dùng
   secret/unmasked credential-like values.
3. Query expansion có kiểm soát (normalized name, token, acronym, synonym đã duyệt) tối đa 20
   terms, mỗi term ghi nguồn; không dùng LLM tự do để expand; không làm mất exact identifier.
4. Hybrid retrieval kết hợp lexical/exact và semantic nếu có; nếu semantic không khả dụng thì
   lexical-only và ghi rõ phương thức.
5. Ranking/fusion theo policy có version; default top-k = 8; đa dạng hóa tối đa ba chunks cùng
   một document nếu còn tài liệu liên quan khác; không loại exact-match quan trọng.
6. Trả ContextPackage có evidence đã xếp hạng, score, citation, target asset version và
   reproducibility metadata. Không chứa classification proposal.

**Acceptance Scenarios**:

10. **AC-010 — Exact column. Given** Fixture A đã index và target `ERP_DB.public.tbl_24`,
    **When** retrieve với term `ma_nv`, **Then** chunk Data Dictionary tương ứng nằm trong top 3
    và có citation kiểm chứng được.
11. **AC-011 — Full FQN. Given** cùng corpus, **When** query bằng full FQN bảng, **Then**
    section mô tả đúng table nằm trong top results.
12. **AC-012 — Semantic process. Given** Fixture B đã index và target liên quan `returns`,
    **When** query “điều kiện đổi trả”, **Then** SOP section liên quan nằm trong top 8 dù không
    trùng toàn bộ từ.
13. **AC-013 — REST operation (khi OpenAPI index bật). Given** Fixture D đã index, **When**
    retrieve `POST /returns` hoặc `operationId` tương ứng, **Then** OpenAPI path/method chunk
    nằm trong top results. Nếu định dạng OpenAPI chưa thuộc slice P1, scenario này thuộc P2
    và MUST NOT được tuyên bố pass.
14. **AC-014 — Query expansion bounded. Given** asset có nhiều field/alias, **When** expand,
    **Then** không quá 20 terms, mỗi term có nguồn, và exact identifier gốc vẫn được giữ.
15. **AC-015 — Diversity. Given** nhiều chunk cùng một document và còn tài liệu liên quan khác,
    **When** default retrieval, **Then** không quá ba chunks từ cùng document, trừ khi cắt
    exact-match quan trọng.
16. **AC-016 — ContextPackage metadata. Given** retrieval thành công, **When** xem kết quả,
    **Then** package có target asset version, query fingerprint, retrieval/index policy
    versions, retrieval method, ranked evidence và không có classification proposal.
17. **AC-017 — Lexical fallback. Given** lexical index hợp lệ nhưng semantic index không khả
    dụng, **When** retrieve, **Then** trả lexical-only, ghi `retrieval_method=LEXICAL_ONLY` và
    warning rõ; không tuyên bố hybrid đã chạy.
18. **AC-018 — Deterministic rerun. Given** cùng input, policy và index snapshot, **When**
    retrieve lại, **Then** thứ tự/score deterministic trong phạm vi thành phần xác định được.

---

### User Story 3 - Evidence có citation kiểm chứng được (Priority: P1)

**ID**: US3  
**Subflow**: F004B (phụ thuộc chunk/location từ F004A)

Là Data Engineer, tôi muốn mỗi evidence item trỏ đúng tài liệu, version và vị trí để có thể
mở lại nguồn và tin excerpt.

**Why this priority**: Evidence không kiểm chứng được thì F005 và demo khóa luận không dùng
được. Citation là hợp đồng sản phẩm, không phải chi tiết hạ tầng.

**Independent Test**: Resolve từng gold evidence về document version + location + checksum;
không cần classifier.

**Acceptance Scenarios**:

19. **AC-019 — PDF citation. Given** evidence từ Fixture B, **When** resolve, **Then** đúng
    document version và page/page range.
20. **AC-020 — DOCX citation. Given** evidence từ Fixture A, **When** resolve, **Then** đúng
    heading/table position; không có page giả.
21. **AC-021 — Markdown citation. Given** evidence từ Fixture C, **When** resolve, **Then**
    đúng heading path/section.
22. **AC-022 — Checksum mismatch. Given** excerpt/checksum không khớp document version, **When**
    kiểm tra citation, **Then** evidence bị coi invalid.
23. **AC-023 — Duplicate text khác provenance. Given** cùng đoạn chữ xuất hiện ở hai tài liệu,
    **When** retrieve, **Then** hai evidence giữ document/version/location riêng, không gộp.
24. **AC-024 — Không bịa location. Given** DOCX/Markdown/JSON/YAML, **When** tạo citation,
    **Then** không gán page number giả.

---

### User Story 4 - Không bịa context khi không tìm thấy (Priority: P1)

**ID**: US4  
**Subflow**: F004B

Là consumer, tôi muốn biết rõ khi không có bằng chứng đủ điều kiện thay vì nhận đoạn giải
thích do hệ thống viết ra.

**Why this priority**: No-result trung thực là ranh giới chất lượng với F005 và với hallucination.

**Independent Test**: Query gold không tồn tại trên corpus đã index.

**Acceptance Scenarios**:

25. **AC-025 — No result. Given** query `warehouse_temperature_quantum_code`, **When**
    retrieve, **Then** status `NO_RESULT`, code `CONTEXT_NOT_FOUND`, evidence rỗng; không
    sinh giải thích, không citation giả, không hạ `min_score` ngầm, không chọn chunk yếu chỉ
    để package không rỗng.
26. **AC-026 — Threshold. Given** mọi candidate dưới baseline `min_score = 0.45` (điểm đúng
    bằng threshold vẫn đủ điều kiện), **When** retrieve, **Then** chỉ trả chunk ≥ threshold;
    nếu không có chunk nào thì hành vi như AC-025.

---

### User Story 5 - Versioning và idempotent indexing (Priority: P2)

**ID**: US5  
**Subflow**: F004A

Là Data Engineer, tôi muốn index lại cùng tài liệu không tạo bản ghi trùng, và nội dung mới
chỉ thay thế index đang dùng sau khi snapshot mới publish thành công.

**Why this priority**: Cần cho catalog bền, nhưng demo P1 vẫn chạy được với một version tài
liệu. Slice đầu SHOULD implement semantics tối thiểu (không duplicate, không mất last-known-
good) nếu chi phí thấp; đầy đủ lifecycle/policy-version matrix có thể hoàn thiện sau P1.

**Independent Test**: Index cùng checksum/policy hai lần; đổi nội dung rồi index; làm hỏng
reindex thứ hai; so version/chunk/snapshot.

**Acceptance Scenarios**:

27. **AC-027 — Same checksum rerun. Given** cùng document checksum và indexing policy, **When**
    index lại, **Then** 0 document version trùng, 0 chunk trùng, 0 index entry trùng không cần
    thiết; artifact hợp lệ được tái sử dụng.
28. **AC-028 — Concurrent index. Given** hai request cùng input, **When** gửi đồng thời,
    **Then** quy về một effective indexing run.
29. **AC-029 — New content version. Given** nội dung đổi (checksum mới) dù filename không đổi,
    **When** index thành công, **Then** tạo document version mới và index snapshot mới; chỉ
    publish khi đủ điều kiện.
30. **AC-030 — Atomic publish. Given** version mới đang index, **When** chưa publish, **Then**
    retrieval vẫn dùng snapshot cũ; chunk cũ chưa `SUPERSEDED`.
31. **AC-031 — After publish. Given** snapshot mới đã publish, **When** default retrieval,
    **Then** không trả chunk `SUPERSEDED`; lịch sử/citation cũ vẫn audit được.
32. **AC-032 — Failed reindex. Given** parse/index version mới thất bại, **When** kết thúc,
    **Then** last-known-good vẫn query được; không current snapshot nửa cũ nửa mới.
33. **AC-033 — Filename đổi, checksum không đổi. Given** rename file cùng checksum, **When**
    index, **Then** không tạo document content version mới chỉ vì tên file.

---

### User Story 6 - Chỉ trả context principal được phép đọc (Priority: P1)

**ID**: US6  
**Subflow**: F004B

Là hệ thống, tôi phải lọc evidence theo tenant và quyền đọc tài liệu nguồn trước khi trả
ContextPackage để không lộ nội dung trái phép.

**Why this priority**: Đây là logic nghiệp vụ của retrieval (evidence nào được nhìn), không
phải chương trình harden hạ tầng. Slice đầu tái sử dụng ACL/tenant contract hiện có; không
mở rộng residency, retention hay admin policy surface.

**Independent Test**: Restricted document trong corpus; principal không có quyền; tenant khác.

**Acceptance Scenarios**:

34. **AC-034 — Filter trước khi trả. Given** chunk liên quan nhưng principal không có quyền,
    **When** retrieve, **Then** chunk bị loại trước khi trả; không lộ title, excerpt hay nội
    dung; audit ghi access filtering ở mức đếm/reason code, không ghi hidden title/excerpt.
35. **AC-035 — Phân biệt ACCESS_FILTERED. Given** mọi relevant chunk bị lọc quyền, **When**
    retrieve, **Then** status phân biệt được `ACCESS_FILTERED` với lỗi hệ thống; evidence rỗng
    và không suy ra nội dung bị ẩn.
36. **AC-036 — Tenant isolation. Given** tenant A, **When** retrieve/index/citation tới
    document hoặc asset tenant B, **Then** bị từ chối; không index chéo tenant; filtered count
    hay error detail MUST NOT cho phép suy ra document tenant B tồn tại.

### Edge Cases

Hành vi bắt buộc cho logic nghiệp vụ; chi tiết timeout/retry/harden dùng shared run contract,
không mở rộng trong F004:

- Extension và MIME không khớp: fail cụ thể, không parse liều.
- Empty document: không `INDEXED` như corpus đầy đủ; warning/failure rõ.
- Corrupted document: `PARSE_FAILED`, không promote current index.
- Password-protected PDF: `PARSE_BLOCKED`, không brute-force.
- Scanned PDF khi OCR tắt: `NO_EXTRACTABLE_TEXT`; không báo index đầy đủ. OCR production là
  P2; slice P1 MUST NOT tuyên bố hỗ trợ scanned PDF.
- PDF header/footer lặp: MAY đánh dấu noise; không biến chúng thành evidence chính nếu có thể
  tách.
- Table kéo dài nhiều trang / nested table DOCX: giữ header/context; citation không bịa page
  cho DOCX.
- Heading thiếu hoặc sai cấp: vẫn chunk theo block order; citation dùng section path khả dụng,
  không bịa heading.
- Document vượt size/page/token budget: dừng an toàn, không complete index.
- Parser partial: không trình bày như complete index (`PARTIAL` ≠ `INDEXED`).
- Embedding unavailable hoặc bị policy chặn gửi nội dung nhạy cảm ra ngoài: lexical-only hoặc
  fail rõ (`EMBEDDING_BLOCKED_BY_POLICY` / `EMBEDDING_FAILED`); không gửi im lặng; không báo
  semantic thành công.
- Hai indexing request đồng thời: một effective run.
- Content đổi, filename không đổi: version mới. Filename đổi, checksum không đổi: không
  version nội dung mới.
- Target asset version đã `SUPERSEDED`: retrieval vẫn gắn đúng version được yêu cầu, không
  tự chuyển sang “latest”.
- Document version mới index thất bại: giữ last-known-good.
- Duplicate text nhiều tài liệu: provenance riêng.
- Exact identifier có underscore/dấu chấm/ký tự đặc biệt: lexical exact không bị mất.
- Query expansion đồng nghĩa sai: không thay thế/loại exact identifier.
- Mọi relevant chunk bị access filter: `ACCESS_FILTERED`, không bịa evidence.
- Score đúng bằng `min_score`: đủ điều kiện.
- Component score không so sánh trực tiếp với fused score: giữ cả hai theo contract có version.
- Citation location không resolve được: evidence invalid, không dùng như current proof.
- Prompt-injection trong tài liệu: untrusted data, không điều khiển hệ thống.
- Cancel/callback muộn/timeout: tuân shared run; F004 không thêm policy timeout riêng. Terminal
  hoặc cancelled run MUST NOT publish snapshot muộn.
- ACL đổi giữa indexing: slice đầu MAY hoàn tất theo quyền đã pin lúc bắt đầu run và áp dụng
  quyền mới trên retrieval tiếp theo; không xây ACL-live-propagation platform mới trong F004.
- JSON/YAML sâu, OpenAPI external reference: thuộc P2 khi định dạng đó được bật; slice P1
  không tuyên bố pass.

## Requirements *(mandatory)*

Yêu cầu dưới đây là **hợp đồng nghiệp vụ**. Timeout số, retry budget, environment bootstrap,
secret-store hardening, OCR production và admin policy console MUST NOT trở thành yêu cầu
blocking của F004 nếu shared platform đã có hành vi tối thiểu.

### Subflow and Reuse

- **FR-CORE-001**: F004 MUST cung cấp hai subflow độc lập Index Document (F004A) và Retrieve
  Context (F004B), dùng chung DocumentVersion, DocumentChunk, IndexSnapshot và citation
  contract. *(US1, US2)*
- **FR-CORE-002**: F004 MUST tái sử dụng Source Registry, Document/File Asset F002, canonical
  DataAsset/AssetVersion, async run, idempotency, checksum/provenance, tenant và principal hiện
  có. MUST NOT tạo hệ thống source/file/run/asset riêng. *(US1, US2, US5)*
- **FR-CORE-003**: F004 MUST trả evidence package, MUST NOT tạo domain/concept/purpose/
  sensitivity proposal, MUST NOT gọi LLM để trả lời hay tóm tắt tài liệu, MUST NOT publish
  OpenMetadata, MUST NOT tạo review task. *(AC-016, AC-025)*

### Document Input

- **FR-DOC-001**: Indexing MUST tham chiếu tenant, source, Document/File Asset ID, asset
  version, content/raw object reference, MIME, checksum, ACL/sensitivity metadata và indexing
  policy. MUST NOT copy toàn bộ file vào queue message. MUST NOT tạo asset mới chỉ vì index.
  *(AC-001, AC-005)*
- **FR-DOC-002**: Tài liệu MAY có document role kiểm soát: `DATA_DICTIONARY`, `ERD`, `SRS`,
  `SYSTEM_DESIGN`, `API_SPEC`, `SOP`, `GLOSSARY`, `OTHER`. Role đến từ metadata quản trị hoặc
  source config. F004 MUST NOT dùng LLM để tuyên bố role là verified meaning. Thiếu role thì
  `OTHER`/`UNKNOWN`; MUST NOT loại tài liệu chỉ vì thiếu role. *(AC-010, AC-015)*
- **FR-DOC-003**: Trước parse, hệ thống MUST kiểm tra asset/version tồn tại, format được hỗ
  trợ, content đọc được, checksum khớp, principal có quyền, không vượt budget đã pin. Input
  không hợp lệ MUST fail cụ thể, không tạo partial chunks giả. *(AC-005, AC-008)*
- **FR-DOC-004**: Phạm vi định dạng Layer 1 được ghi nhận, nhưng **slice P1 bắt buộc** chỉ:
  PDF có text, DOCX, Markdown/TXT. **P2** (sau khi P1 ổn định): CSV, JSON, YAML, OpenAPI,
  scanned PDF/OCR. Spec giữ contract mở cho P2; MUST NOT tuyên bố hỗ trợ định dạng chưa có
  acceptance test. *(AC-001–AC-003, AC-013)*

### Parsing

- **FR-PARSE-001**: Parser output MUST giữ block có cấu trúc khi nguồn hỗ trợ: heading,
  paragraph, list, table, code/preformatted, key-value, page boundary, section/structured
  path. MUST NOT flatten thành một chuỗi text làm mất cấu trúc. *(AC-001–AC-003)*
- **FR-PARSE-002**: PDF text: mỗi block/chunk MUST có page hoặc page range theo quy ước thống
  nhất khi xác định được; nội dung xuyên trang dùng page range; MUST NOT gán page nếu không
  xác định được. *(AC-002, AC-019)*
- **FR-PARSE-003**: DOCX/Markdown: giữ heading path, section order, table context. Citation
  dùng heading/section và block/table position. MUST NOT tự tạo page number. *(AC-001, AC-003,
  AC-020, AC-021, AC-024)*
- **FR-PARSE-004**: CSV/JSON/YAML/OpenAPI (khi P2 bật): giữ structured path phù hợp (CSV
  header/row range; JSON/YAML object path; OpenAPI path/method/component). MUST NOT flatten
  mất quan hệ cha-con cần cho citation. *(AC-013)*
- **FR-PARSE-005**: Table MUST giữ header với nhóm row liên quan. Table lớn MAY chia nhiều
  chunk nhưng mỗi chunk giữ table context/header. Table text MUST lexical-search được.
  *(AC-004)*
- **FR-PARSE-006**: Password-protected/encrypted MUST `PARSE_BLOCKED`; MUST NOT brute-force;
  MUST NOT thành công với chunk rỗng. *(AC-006)*
- **FR-PARSE-007**: OCR là P2. Khi OCR tắt và PDF không có extractable text MUST
  `NO_EXTRACTABLE_TEXT` hoặc blocked/partial phù hợp, không `INDEXED` đầy đủ. Khi OCR sau này
  bật, confidence thấp MUST warning; MUST NOT tạo text giả. *(edge: scanned PDF)*
- **FR-PARSE-008**: Nội dung tài liệu MUST là untrusted data. Instruction nhúng MUST không
  thực thi, không đổi retrieval policy, không gọi tool/API, không thành system instruction.
  *(AC-009)*

### Chunking

- **FR-CHUNK-001**: Chunking MUST ưu tiên heading/section, paragraph/list, table, rồi page,
  rồi giới hạn kích thước. MUST NOT cắt máy móc theo ký tự nếu làm mất cấu trúc quan trọng.
  Baseline policy: target 400–800 tokens, overlap khoảng 80 tokens; giá trị thuộc indexing
  policy có version. *(AC-001–AC-004)*
- **FR-CHUNK-002**: Mỗi DocumentChunk MUST có chunk ID, tenant, document ID/version, source
  asset ID/version, ordered position, heading/section path, page/range hoặc structured
  location, text hoặc protected content reference, content checksum, parser/chunker profile
  version, ACL/sensitivity, evidence quality khi có, lifecycle state. *(AC-016, AC-019–AC-021)*
- **FR-CHUNK-003**: Cùng document version, nội dung block, location và chunking policy MUST
  cho chunk identity/fingerprint ổn định. Rerun MUST NOT duplicate. Version mới MUST NOT
  silently overwrite chunk version cũ. *(AC-027, AC-029)*
- **FR-CHUNK-004**: Chunk state tối thiểu: `ACTIVE`, `SUPERSEDED`, `TOMBSTONED`. Chỉ `ACTIVE`
  thuộc published snapshot hiện hành được trả trong default retrieval. *(AC-031)*

### Indexing

- **FR-INDEX-001**: Mọi chunk hợp lệ MUST hỗ trợ lexical retrieval cho exact table/column/
  field, external FQN, `operationId`, REST path, acronym và business term xuất hiện trực tiếp.
  Exact identifier MUST NOT bị giảm chất lượng chỉ vì semantic index. *(AC-010, AC-011)*
- **FR-INDEX-002**: Khi policy cho phép, chunk MAY được semantic-index. Index MUST ghi snapshot,
  profile, document/chunk version và thời điểm. Spec MUST NOT chọn provider/model. *(AC-012,
  AC-017)*
- **FR-INDEX-003**: Nếu policy không cho gửi nội dung nhạy cảm ra ngoài, MUST NOT gửi; MAY
  lexical-only hoặc local embedding nếu đã cấu hình. Result MUST ghi phương thức thực tế.
  MUST NOT báo semantic thành công khi bị chặn. *(AC-017)*
- **FR-INDEX-004**: Cùng checksum và effective indexing policy MUST không parse/chunk/embed
  trùng nếu artifact tái sử dụng được; request đồng thời MUST một effective run. *(AC-027,
  AC-028)*
- **FR-INDEX-005**: Document version mới chỉ trở thành current searchable sau khi snapshot
  publish thành công. Index mới thất bại MUST giữ index cũ. Sau publish, version cũ
  `SUPERSEDED` với default retrieval. *(AC-030–AC-032)*

### Retrieval

- **FR-RETRIEVE-001**: Request MUST có tenant, authorized principal, target asset ID, target
  asset version, optional user query, retrieval policy/version, optional top-k trong giới hạn.
  MUST NOT retrieve chỉ từ tên asset mà bỏ asset version. *(AC-016)*
- **FR-RETRIEVE-002**: Query MAY derive từ display/native name, FQN, table/collection/file
  name, schema fields, REST method/path, `operationId`, MCP resource/tool name, alias, glossary
  đã duyệt, masked metadata nếu policy cho phép. MUST NOT dùng unmasked secrets. *(AC-010–
  AC-013)*
- **FR-RETRIEVE-003**: Expansion MAY dùng normalized name, tokenized identifier, acronym,
  glossary synonym, abbreviation đã duyệt, parent asset name, related fields. Tối đa 20 terms;
  mỗi term ghi nguồn; MUST NOT LLM-expand tự do trong F004; MUST NOT làm mất exact identifier.
  *(AC-014)*
- **FR-RETRIEVE-004**: Retrieval MUST kết hợp lexical/exact và semantic khi có. Semantic không
  khả dụng MUST lexical-only với `retrieval_method=LEXICAL_ONLY`. Ranking/fusion MUST có
  version. *(AC-012, AC-017)*
- **FR-RETRIEVE-005**: Baseline default `top_k = 8`. Tối đa ba chunks cùng document nếu còn
  tài liệu liên quan khác. Ưu tiên Data Dictionary/ERD cho cấu trúc, SRS/SOP cho purpose/
  process, API Spec cho REST contract. Diversity MUST NOT loại exact-match quan trọng. Tham số
  thuộc retrieval policy có version. *(AC-015)*
- **FR-RETRIEVE-006**: Baseline `min_score = 0.45`. Không chunk đạt threshold MUST `NO_RESULT`
  + `CONTEXT_NOT_FOUND` + evidence rỗng; MUST NOT hạ threshold ngầm. *(AC-025, AC-026)*
- **FR-RETRIEVE-007**: ContextPackage MUST gồm package ID, retrieval/run ID, tenant, target
  asset ID/version, query fingerprint, original/derived terms, policy version, retrieval
  method, result status, ranked evidence, scores, access-filtered count, warnings, observed
  time, reproducibility metadata. MUST NOT chứa classification proposal. *(AC-016)*

### Citation and Evidence

- **FR-CITE-001**: Mỗi evidence MUST có evidence/chunk ID, document ID/version, source asset
  ID/version, title/name, document role, page/range hoặc heading/structured path, offsets khi
  có, content checksum, masked/safe excerpt, score, retrieval method, evidence quality, index
  snapshot, retrieval run ID. *(AC-019–AC-021)*
- **FR-CITE-002**: Citation MUST cho phép xác minh document version tồn tại, location thuộc
  version đó, excerpt/checksum khớp, principal có quyền, không nhầm tài liệu khác. MUST NOT
  citation chỉ filename hoặc chỉ chunk text. *(AC-022)*
- **FR-CITE-003**: Location theo định dạng: PDF page/range; DOCX/Markdown heading/section/
  table; TXT line/char range nếu có; CSV header/row; JSON/YAML structured path; OpenAPI
  path/method/component. MUST NOT page giả cho DOCX/JSON/YAML. *(AC-024)*
- **FR-CITE-004**: F004 MUST NOT viết lại nội dung như trích dẫn nguyên bản, tạo excerpt/
  location giả, trộn nhiều document thành một evidence, dùng chunk `SUPERSEDED` như current
  evidence, hay trả unauthorized chunk. *(AC-023–AC-025, AC-031, AC-034)*

### Access Control

Slice đầu tái sử dụng tenant/ACL/principal hiện có. F004 không thêm control-plane security
mới, không thiết kế secret rotation, network isolation hay data-residency engine.

- **FR-ACCESS-001**: Chunk MUST kế thừa tenant, source/document ACL và sensitivity của tài
  liệu nguồn. *(AC-034)*
- **FR-ACCESS-002**: Unauthorized chunks MUST bị lọc trước khi trả ContextPackage. Audit MAY
  ghi số lượng bị lọc và reason code; MUST NOT lộ title/excerpt/path/sensitive metadata bị ẩn.
  *(AC-034, AC-035)*
- **FR-ACCESS-003**: Tenant A MUST NOT index/retrieve/citation document tenant B, MUST NOT
  dùng asset ID tenant B, MUST NOT suy ra tồn tại qua filtered count hoặc error detail.
  *(AC-036)*

### States

- **FR-STATE-001**: Document/index state tối thiểu: `REGISTERED`, `PARSING`, `INDEXING`,
  `INDEXED`, `PARTIAL`, `FAILED`, `SUPERSEDED`, `ARCHIVED`. `INDEXED` chỉ khi published
  snapshot hợp lệ. `PARTIAL` MUST NOT trình bày như complete. *(AC-001, AC-008, AC-032)*
- **FR-STATE-002**: Retrieval state tối thiểu: `SUCCEEDED`, `NO_RESULT`, `PARTIAL`,
  `ACCESS_FILTERED`, `FAILED`. *(AC-016, AC-025, AC-035)*
- **FR-STATE-003**: Retry/cancel MUST dùng shared run: attempt mới hoặc liên kết parent run;
  MUST NOT set trạng thái ngược tùy tiện. F004 MUST NOT định nghĩa timeout/retry matrix riêng
  ngoài việc gọi đúng lỗi `RETRIEVAL_TIMEOUT`/`CANCELLED` khi shared run kết thúc như vậy.

### Errors

Tái sử dụng common error contract. Catalog nghiệp vụ F004:

`DOCUMENT_NOT_FOUND`, `DOCUMENT_VERSION_NOT_FOUND`, `DOCUMENT_FORMAT_UNSUPPORTED`,
`DOCUMENT_TOO_LARGE`, `CONTENT_REFERENCE_UNAVAILABLE`, `CHECKSUM_MISMATCH`, `PARSE_FAILED`,
`PARSE_BLOCKED`, `NO_EXTRACTABLE_TEXT`, `CHUNKING_FAILED`, `EMBEDDING_BLOCKED_BY_POLICY`,
`EMBEDDING_FAILED`, `INDEX_BUILD_FAILED`, `INDEX_VERSION_CONFLICT`, `CONTEXT_NOT_FOUND`,
`ACCESS_FILTERED`, `PERMISSION_ERROR`, `CONTRACT_VERSION_UNSUPPORTED`.

`OCR_FAILED`, `OCR_LOW_CONFIDENCE` chỉ áp dụng khi OCR P2 bật.
`UPSTREAM_RATE_LIMITED`, `UPSTREAM_UNAVAILABLE`, `RETRIEVAL_TIMEOUT`, `CANCELLED` tái sử dụng
shared run; không phải task harden mới.

Retry chỉ với lỗi tạm (network/dependency). MUST NOT retry encrypted, unsupported format,
permission denied, invalid content. Retry MUST NOT duplicate chunk/index. Error/log MUST NOT
chứa full document content hoặc secret.

### Observability

F004 MUST gắn indexing/retrieval vào shared trace/correlation/run/tenant attributes, policy
version, duration, counts (document/chunk/result/filtered/warning) và retrieval method. MUST
NOT ghi raw document content, full excerpt, PII hoặc secret. Audit tối thiểu: ai index/reindex,
document version, snapshot publish, ai retrieve, target asset/version, result status, whether
access filtering occurred. Không xây observability stack mới.

### Key Entities

- **DocumentAsset**: FILE/DOCUMENT asset đã có từ F002; F004 không tạo bản sao catalog.
- **DocumentVersion**: một phiên bản nội dung theo checksum + parser/indexing policy liên quan.
- **ParsedDocument / ParsedBlock**: cấu trúc trung gian sau parse; giữ heading, table, page/
  structured path.
- **DocumentChunk**: đơn vị index/retrieve; thuộc document version và index snapshot.
- **IndexSnapshot**: phiên bản searchable được publish nguyên vẹn; current search trỏ snapshot
  đã publish.
- **IndexingPolicy / RetrievalPolicy**: tham số có version (chunk size, overlap, top-k,
  min_score, diversity, expansion limit, lexical/semantic method).
- **RetrievalQuery**: query gốc, derived terms, expansion sources, fingerprint.
- **RetrievalRun**: lần retrieve gắn tenant, principal, target asset version, policy, snapshot.
- **ContextPackage**: kết quả evidence cho một target asset version + retrieval run; không chứa
  semantic conclusion.
- **EvidenceReference**: tham chiếu bất biến tới chunk/document version/location/checksum.
- **ParserWarning**: cảnh báo parse/OCR/quality không làm giả complete index.
- **AccessDecision**: cho phép/loại chunk trước khi đưa vào ContextPackage.

## Success Criteria *(mandatory)*

### Measurable Outcomes

Đo trên gold fixtures/query của feature, không phụ thuộc thư viện cụ thể:

- **SC-001**: 100% rerun cùng checksum + indexing policy tạo 0 duplicate document version,
  chunk hoặc index entry.
- **SC-002**: 100% citation trong gold P1 resolve đúng document version và location; 0 page/
  section/excerpt bịa.
- **SC-003**: 100% gold exact-identifier queries có relevant chunk trong top 3.
- **SC-004**: Semantic gold queries đạt Precision@8 ≥ 0.75 trên bộ đã gán nhãn (hoặc lexical
  fallback có warning nếu semantic không bật trong slice).
- **SC-005**: 0 unauthorized chunk trong ContextPackage; 0 chunk `SUPERSEDED` trong default
  retrieval.
- **SC-006**: Failed reindex không làm mất last-known-good index.
- **SC-007**: No-result gold query trả evidence rỗng và `CONTEXT_NOT_FOUND`.
- **SC-008**: 100% ContextPackage ghi target asset version và retrieval/index versions.
- **SC-009**: Data Engineer hoàn thành demo index Fixture A + retrieve `ma_nv` trong một
  phiên làm việc, nhận citation kiểm chứng được, không cần F005.
- **SC-010**: F004 tạo 0 semantic classification proposal.
- **SC-011**: Trên corpus demo đã index, người dùng nhận kết quả retrieval (không kể thời gian
  parse/index lần đầu) trong trải nghiệm tương tác bình thường; mục tiêu định hướng p95 dưới
  2 giây. Tối ưu hiệu năng hạ tầng không phải gate của slice P1 nếu kết quả đúng.

### Gold Fixtures and Queries

Bộ nhỏ, liên kết asset F001–F003:

- **Fixture A — Data Dictionary DOCX (P1)**: heading “Nhân sự và tiền lương”; table
  `ERP_DB.public.tbl_24` với `ma_nv`, `hsl`, `pc_cv`, `bhxh`, `ngay_hl`.
- **Fixture B — Return Policy SOP PDF (P1)**: điều kiện/thời hạn đổi trả, phê duyệt, khiếu
  nại; nhiều section/page.
- **Fixture C — Customer 360 SRS Markdown (P1)**: Customer 360; customer/order/complaint/
  return; bảng `customers`, `orders`, `returns`.
- **Fixture D — OpenAPI từ F003 (P2)**: `GET /customers/{id}`, `GET /orders/{id}`,
  `GET /returns/{id}`, `POST /returns` và schemas.
- **Fixture E — variants**: password-protected PDF; document prompt-injection; restricted
  document. Scanned/OCR low-confidence là P2.

Gold queries:

1. Target `ERP_DB.public.tbl_24`, term `ma_nv` → Data Dictionary trong top results.
2. Target `public.returns`, “điều kiện đổi trả” → SOP trong top 8.
3. Target `POST /returns` → OpenAPI chunk (P2).
4. Target `public.customers` → SRS/Data Dictionary được ưu tiên.
5. `warehouse_temperature_quantum_code` → `NO_RESULT`.
6. Relevant restricted document + unauthorized principal → không trả chunk, thể hiện access
   filtering, không rò nội dung.

## In Scope / Out of Scope

### In scope (slice đầu — sản phẩm)

- Index Document cho P1 formats và Retrieve Context cho canonical assets.
- Structure-aware chunking, lexical index, semantic index nếu sẵn có hoặc lexical fallback.
- ContextPackage, EvidenceReference, no-result, citation theo định dạng.
- Idempotent same-checksum indexing và atomic publish tối thiểu.
- ACL/tenant filter trước khi trả evidence, tái sử dụng contract hiện có.
- Gold fixtures A–C, queries 1–2 và 4–6; traceability L1-M06.

### Explicitly deferred (không blocking F004)

- Environment bootstrap, CI matrix mới, runbook vận hành production, support tooling.
- Timeout/retry/circuit-breaker hardening mới; dùng shared run as-is.
- Security hardening ngoài ACL filter, tenant isolation và untrusted-content-as-data.
- OCR production, handwriting, scanned PDF như P1.
- Platform admin UI cho parser budget, embedding provider, residency, retention.
- Live ACL propagation engine, data minimization program mới.
- P2 formats (CSV/JSON/YAML/OpenAPI) cho đến khi P1 ổn định.

### Out of scope

- File/source discovery (F002), REST/MCP discovery (F003).
- Semantic classification, PII classification, LLM answer/summary, chatbot/RAG generation.
- Human review, metadata enrichment, OpenMetadata publication.
- ProcessingPlan Layer 2, entity resolution, record extraction/cleaning, knowledge graph.
- MCP tool invocation; đọc MCP resource nếu chưa ingest thành Document Asset.
- Web crawling, general-purpose search engine.
- UI riêng.
- Quyết định parser/vector store/embedding SDK (thuộc `/plan`).

## Assumptions

- F002 đã tạo FILE/DOCUMENT asset với content reference, checksum, MIME.
- F001/F003 đã tạo canonical target assets dùng trong gold retrieval.
- Content được đọc qua authorized content reference; F004 không copy file vào message.
- Async run, idempotency, audit, tenant/principal đã tồn tại và đủ dùng cho slice đầu.
- Glossary có thể chưa có; expansion vẫn chạy bằng normalized identifiers.
- OCR optional, không chặn P1.
- Embedding provider/model được pin ở `/plan`, không chọn trong `/specify`; không dùng “latest”.
- Parser/chunker/index/retrieval policy đều có version.
- F004A/F004B có thể tách task nhưng không tách contract.
- NFR security/reliability/performance/observability đầy đủ của chương trình được **kế thừa**,
  không biến thành backlog harden riêng của F004.

### Dependencies

Document/File Asset repository, Canonical Asset repository, content access abstraction, task
dispatcher/worker, run repository, authorization policy, audit/logging, parser port, index
writer/reader port, context retriever port.

## Traceability

| L1-M06 | Ý nghĩa | Bao phủ F004 |
|--------|---------|--------------|
| BR01 | Ingest định dạng trong phạm vi | FR-DOC-004, US1, AC-001–AC-003; P2 formats ghi nhận không overclaim |
| BR02 | Version và checksum | FR-DOC-001, FR-CHUNK-003, FR-INDEX-004/005, US5 |
| BR03 | Structure-aware chunking | FR-PARSE-001–005, FR-CHUNK-001, AC-001–AC-004 |
| BR04 | Hybrid retrieval | FR-RETRIEVE-004, AC-012, AC-017 |
| BR05 | Controlled query expansion | FR-RETRIEVE-003, AC-014 |
| BR06 | Top-k và diversity | FR-RETRIEVE-005, AC-015 |
| BR07 | ACL/access inheritance | FR-ACCESS-001–003, US6 |
| BR08 | Citation chính xác | FR-CITE-001–004, US3 |
| BR09 | No-context behavior | FR-RETRIEVE-006, US4 |
| AC01–AC07 | Acceptance module | Ánh xạ US1–US4, US6 và gold queries; AC module đầy đủ được đóng bởi AC-001–AC-036 theo từng story |

## Definition of Done

F004 slice đầu hoàn thành khi:

- P1 formats có parser/contract tests (PDF text, DOCX, Markdown/TXT).
- Fixture A index thành công với heading/table; Fixture B citation đúng page.
- Exact field retrieval `ma_nv` hoạt động với citation.
- Hybrid hoặc lexical fallback được kiểm thử.
- ContextPackage có schema version, target asset version và citations.
- Same-checksum rerun không duplicate.
- Failed reindex giữ last-known-good; snapshot mới publish nguyên vẹn khi thành công.
- `NO_RESULT`/`CONTEXT_NOT_FOUND` đúng; superseded chunks không vào default retrieval.
- Prompt-injection không điều khiển hệ thống.
- Tenant/ACL filter tests tối thiểu đạt (tái sử dụng platform, không harden mới).
- Unit/contract/integration cần cho P1 xanh; gold Hit@3/Precision@k cho query P1.
- F004 tạo 0 classification proposal.
- Spec-Kit analyze không còn inconsistency nghiêm trọng cho phạm vi P1.

Không đưa vào DoD slice đầu: OCR production, P2 formats, UI, environment/support tasks,
timeout/security hardening programs, OpenMetadata, F005.

## Constitution Check

- F004 ở Layer 1, module M06; không tách service mới.
- Producer của ContextPackage/Evidence; consumer (F005) dùng public contract có version.
- Không ghi implementation stack vào spec; parser/index adapter thuộc plan.
- Provenance, version, checksum, no silent overwrite tuân Constitution VII.
- Human-governed AI: F004 không tự classify; untrusted document content không thành instruction.
