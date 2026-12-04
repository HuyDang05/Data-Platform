# KẾ HOẠCH KIỂM THỬ HỆ THỐNG DATA PLATFORM

| Mục | Nội dung |
|---|---|
| Mã tài liệu | KHKT-DP-01, phiên bản 1.1 (thay đổi so với 1.0: Phụ lục C) |
| Hệ thống | Hệ thống tích hợp, xử lý và làm giàu dữ liệu doanh nghiệp đa nguồn có kiểm định và truy vết nguồn gốc |
| Kho mã | `HuyDang05/Data-Platform`, nhánh `main` |
| Phiên bản mã được kiểm thử | Commit được ghi tự động vào báo cáo khi chạy. Kế hoạch được đối chiếu lại trên commit `16cee10` (01/12/2026) |
| Khuôn mẫu tài liệu | Cấu trúc kế hoạch kiểm thử và báo cáo hoàn thành kiểm thử theo ISO/IEC/IEEE 29119-3:2021; đặc tính chất lượng theo ISO/IEC 25010 |
| Người thực hiện | Claude Code, theo chỉ dẫn của tài liệu này |

---

## 0. Chỉ dẫn bắt buộc cho người thực hiện (Claude Code)

Đọc toàn bộ mục này trước khi viết bất kỳ dòng mã kiểm thử nào.

1. **Nguồn sự thật.** Kết quả mong đợi của mọi ca kiểm thử phải suy ra từ mã nguồn (`src/data_platform/`, `migrations/`, `src/frontend/management-web-app/src/`), hợp đồng (`specs/<lN-mNN-tên>/contracts/`), và tài liệu hiện trạng (`README.md`, `docs/architecture/system-overview.md`, `docs/architecture/boundaries.md`, `docs/module-status.md`, `docs/runbooks/`). Khi mã và tài liệu mâu thuẫn, mã được ưu tiên và mâu thuẫn được ghi vào nhật ký lỗi ở mức Thấp.
2. **Không bịa kết quả mong đợi.** Khi mã và tài liệu không đủ để xác định hành vi đúng, ghi ca kiểm thử với trạng thái `NEEDS_CONFIRMATION` và mô tả câu hỏi. Không tự đặt kỳ vọng rồi ép mã khớp.
3. **Không sửa mã sản phẩm để làm test xanh.** Một ca thất bại do lỗi sản phẩm phải được ghi vào nhật ký lỗi (mục 12). Chỉ sửa `src/` khi chủ dự án đồng ý; mỗi bản sửa là một commit riêng, có mã lỗi trong thông điệp commit, và ca kiểm thử liên quan được chạy lại.
4. **Không làm yếu ca kiểm thử.** Không xóa assertion, không nới ngưỡng, không thêm `skip`/`xfail` để che lỗi. `xfail` chỉ dùng cho lỗi đã ghi trong nhật ký lỗi, kèm `reason="DEF-xxx"` và `strict=True`.
5. **An toàn dữ liệu và bí mật.** Không đọc, in hoặc ghi lại nội dung `.env` và `.secrets/`. Mọi kiểm thử tích hợp chạy trên cơ sở dữ liệu dùng một lần (disposable) do bộ kiểm thử tự tạo. Tuyệt đối không trỏ bộ kiểm thử vào Supabase, MongoDB Atlas, Neo4j AuraDB, Redis hay Google Drive mà hệ thống phát triển đang dùng, trừ làn L3 (mục 6) và chỉ khi chủ dự án cho phép.
6. **Quy tắc Git của chủ dự án:** làm trên `main`, không tạo nhánh tính năng, chỉ commit hoặc push khi chủ dự án yêu cầu.
9. **Môi trường tham chiếu là Windows 11** (theo `README.md`). Mọi lệnh, đường dẫn và thao tác tiến trình trong bộ kiểm thử phải chạy được trên Windows; không dùng tín hiệu POSIX như `SIGKILL` trực tiếp mà dùng `psutil.Process.kill()`.
7. **Tất định.** Mọi dữ liệu sinh ngẫu nhiên dùng hạt giống cố định (`DP_TEST_SEED`, mặc định `20261201`). Mọi đồng hồ trong kiểm thử đơn vị dùng đồng hồ giả lập, không `sleep` thật. Một ca chạy hai lần liên tiếp phải cho cùng kết quả.
8. **Trung thực trong báo cáo.** Báo cáo ghi đúng số liệu đo được, kể cả khi thấp hơn kỳ vọng. Các làn không chạy được phải ghi `BLOCKED` kèm lý do, không ghi `PASS`.

---

## 1. Giới thiệu

### 1.1. Mục đích

Tài liệu xác định phạm vi, cách tiếp cận, môi trường, dữ liệu, các bộ kiểm thử, tiêu chí đánh giá và cấu trúc báo cáo cho đợt kiểm thử tổng thể trước khi đóng gói hệ thống. Kết quả của đợt kiểm thử là nguồn số liệu cho Chương 4 của khóa luận.

### 1.2. Mục tiêu kiểm thử

| Mã | Mục tiêu |
|---|---|
| MT-1 | Xác nhận các yêu cầu chức năng FR-01 đến FR-15 (Chương 3) được đáp ứng, mỗi yêu cầu có ít nhất một ca kiểm thử truy vết được. |
| MT-2 | Đo lường các yêu cầu phi chức năng NFR-01 đến NFR-07 bằng chỉ số định lượng. |
| MT-3 | Chứng minh tính đúng của các cơ chế cốt lõi: máy trạng thái, khóa idempotency, lease và fencing token, outbox và inbox, cổng chất lượng, con trỏ hiện hành của Tầng 3, kiểm soát quyền của Tầng 4. |
| MT-4 | Chứng minh khả năng chịu lỗi khi tiến trình, broker hoặc cơ sở dữ liệu gặp sự cố. |
| MT-5 | Đo chất lượng dữ liệu đầu ra: liên kết thực thể, làm giàu ngữ nghĩa, truy xuất. |
| MT-6 | Gom toàn bộ mã kiểm thử về một thư mục duy nhất và sinh báo cáo chuẩn, tái lập được. |

### 1.3. Thuật ngữ

| Thuật ngữ | Định nghĩa dùng trong tài liệu |
|---|---|
| Ca kiểm thử (test case) | Một tập điều kiện đầu vào, bước thực hiện và kết quả mong đợi, có mã định danh duy nhất. |
| Bộ kiểm thử (test suite) | Tập ca kiểm thử cùng mục tiêu, cùng mức hoặc cùng loại. |
| Làn (lane) | Cấu hình môi trường chạy một nhóm bộ kiểm thử (mục 6). |
| Dữ liệu vàng (gold set) | Tập dữ liệu có nhãn đúng được cố định và lấy checksum, dùng để đo chất lượng. |
| Tiên tri kiểm thử (test oracle) | Cơ chế quyết định kết quả đúng hay sai của một ca. |
| `BLOCKED` | Ca không thể chạy vì thiếu môi trường hoặc phụ thuộc, khác với `FAIL`. |

---

## 2. Đối tượng kiểm thử

| Nhóm | Thành phần | Vị trí mã |
|---|---|---|
| Nền tảng chung | Cấu hình, broker Celery/Redis, mã hóa, health, observability; điểm lắp ghép `bootstrap.py`, `bootstrap_layer2.py` | `src/data_platform/foundation`, `shared`, `bootstrap*.py` |
| Tầng 1 | L1-M01 Đăng ký nguồn, L1-M02 Bộ kết nối, L1-M03 Kiểm tra và khám phá | `src/data_platform/layer1_integration/m01..m03_*` |
| Tầng 2 | L2-M01 đến L2-M08 (điều phối, thu nhận CSDL, trích xuất tài liệu, chuẩn hóa, liên kết thực thể, làm giàu ngữ nghĩa, chia đoạn và nhúng, chất lượng và phát hành) | `src/data_platform/layer2_processing/m01..m08_*`, `artifact_store/`, `wiring/` |
| Tầng 3 | L3-M01 Kho dữ liệu sạch, L3-M02 Chỉ mục vector, L3-M03 Đồ thị tri thức, L3-M04 Metadata và lineage | `src/data_platform/layer3_storage/m01..m04_*` |
| Tầng 4 | L4-M01 đến L4-M08 (truy cập hợp nhất, lập kế hoạch, các bộ truy xuất, bộ ghép ngữ cảnh, chính sách truy cập) | `src/data_platform/layer4_access/m01..m08_*`, `wiring/`; REST `/api/knowledge/v1` |
| Tầng 5 | L5-M01 Cổng quản trị (`/api/management/v1`), ứng dụng web quản trị React (30 màn hình trong `src/modules/<nhóm>/<màn hình>/`) | `src/data_platform/layer5_management/m01_management_gateway`, `src/frontend/management-web-app` |
| Lưu trữ | Lược đồ PostgreSQL và migration Alembic, pgvector, migration đồ thị Neo4j, kho đối tượng mã hóa (`.runtime/layer2`) | `migrations/` |
| Tiến trình | API (Uvicorn), 14 worker Celery theo hàng đợi (8 Tầng 2, 6 Tầng 3, `pool=solo` trên Windows), scheduler (Celery beat) | `src/scripts/dev_management.py` |

---

## 3. Phạm vi

### 3.1. Trong phạm vi

Toàn bộ thành phần ở mục 2 với các tuyến đang được hiện thực: nguồn MongoDB của L2-M02; định dạng PDF, DOCX, TXT của L2-M03; hồ sơ nhúng từ khóa (A) và vector dày bge-m3 (B) của L2-M07; bộ 18 luật chất lượng `QR-001` đến `QR-018` của L2-M08; Tầng 4 qua REST.

### 3.2. Ngoài phạm vi

Các mục sau không được kiểm thử và phải ghi rõ trong báo cáo, kèm lý do:

| Hạng mục | Lý do |
|---|---|
| Tuyến PostgreSQL, REST, MCP của L2-M02; OCR và định dạng khác của L2-M03 | Ở trạng thái `PLANNED_NOT_IMPLEMENTED` |
| Liên kết tự động theo điểm của L2-M05 | Tắt theo thiết kế (`auto_link_enabled = false`) |
| Hành động duyệt EDIT/REWORK, thu hồi, legal hold, lưu giữ của L2-M08 | Ngoài phạm vi theo `system-overview.md` mục 8 |
| Xác thực OIDC | Hệ thống dùng header định danh phát triển |
| Kiểm thử tải ở quy mô sản xuất, kiểm thử xâm nhập bởi bên thứ ba | Vượt quá tài nguyên của khóa luận |
| Nghiệm thu trực tiếp trên môi trường sản xuất | Chưa có môi trường sản xuất |
| Đóng gói container | Kho mã hiện không có `Dockerfile` hay tệp compose; hệ thống chạy trực tiếp bằng `src/scripts/dev_management.py` |
| Kiểm thử đầu-cuối bằng trình duyệt | Kho mã không còn Playwright; luồng đầu-cuối được kiểm thử ở mức API (bộ SYS). Chỉ thực hiện TC-UI-003, TC-UI-004 nếu chủ dự án đồng ý thêm Playwright |
| Giao diện API `/api/management/v2` | Đã gỡ khỏi mã (`api_v2.py`) |

Hành vi của tuyến chưa hiện thực vẫn được kiểm thử ở mức "từ chối có kiểm soát": hệ thống phải trả về trạng thái `PLANNED_NOT_IMPLEMENTED` hoặc lỗi rõ ràng, không được sụp đổ.

---

## 4. Đặc tính chất lượng và chỉ số đo

| Yêu cầu (Chương 3) | Đặc tính ISO/IEC 25010 | Chỉ số được báo cáo |
|---|---|---|
| FR-01 đến FR-15 | Tính phù hợp chức năng | Tỷ lệ ca đạt theo yêu cầu; tỷ lệ yêu cầu được phủ |
| NFR-01 Truy vết và tái lập | Bảo mật (trách nhiệm giải trình) | Tỷ lệ kết quả truy ngược được tới nguồn; tỷ lệ lần chạy lại cho checksum trùng khớp |
| NFR-02 Bảo mật và riêng tư | Bảo mật | Số ca vượt quyền thành công (mục tiêu 0); số bí mật bị lộ trong log và phản hồi (mục tiêu 0); số lỗ hổng phụ thuộc mức cao |
| NFR-03 Khả năng phục hồi | Độ tin cậy | Tỷ lệ kịch bản sự cố được phục hồi; số tác vụ bị mất (mục tiêu 0); thời gian phục hồi |
| NFR-04 Toàn vẹn và nhất quán | Độ tin cậy | Số lần ghi trùng hoặc ghi cũ được chấp nhận (mục tiêu 0); số bất biến bị vi phạm |
| NFR-05 Khả năng tiến hóa | Khả năng bảo trì | Số vi phạm ranh giới module (mục tiêu 0); độ phủ mã dòng và nhánh |
| NFR-06 Khả năng mở rộng | Hiệu năng, tính linh hoạt | Thông lượng theo số worker; độ trễ p50/p95/p99 theo mức đồng thời |
| NFR-07 Khả năng quan sát | Khả năng bảo trì | Tỷ lệ thao tác có bản ghi kiểm toán và mã tương quan |
| Chất lượng dữ liệu (MT-5) | Tính đúng chức năng | Precision, Recall, F1 của liên kết thực thể và làm giàu; R@1, R@5, MRR của truy xuất |

---

## 5. Chiến lược kiểm thử

### 5.1. Các mức kiểm thử

Phân bổ theo mô hình kim tự tháp: nhiều kiểm thử nhanh ở mức thấp, ít kiểm thử chậm ở mức cao.

| Mức | Mục đích | Phụ thuộc ngoài | Tỷ trọng dự kiến |
|---|---|---|---|
| Kiểm thử tĩnh | Lint, kiểu, ranh giới kiến trúc, quét bí mật và lỗ hổng | Không | 1 lần chạy |
| Đơn vị (unit) | Logic miền: máy trạng thái, luật, tính toán, kiểm tra đầu vào | Không, dùng đồng hồ và kho giả lập | Khoảng 65% số ca |
| Hợp đồng (contract) | Thông điệp giữa các tầng, OpenAPI, lược đồ JSON | Không | Khoảng 10% |
| Tích hợp (integration) | Kho dữ liệu, migration, broker, adapter Neo4j, pgvector | PostgreSQL, Redis, Neo4j dùng một lần | Khoảng 15% |
| Hệ thống đầu-cuối (system, E2E) | Luồng nghiệp vụ trọn vẹn qua cổng quản trị và trình duyệt | Toàn bộ ngăn xếp dùng một lần | Khoảng 5% |
| Phi chức năng | Hiệu năng, chịu lỗi, bảo mật, chất lượng dữ liệu, khả năng tiếp cận | Tùy bộ | Khoảng 5% |
| Nghiệm thu trên dữ liệu thật | Chạy lại luồng trên dữ liệu khóa luận | Ngăn xếp phát triển | Một lần chạy có kiểm soát |

### 5.2. Kỹ thuật thiết kế ca kiểm thử

| Kỹ thuật | Áp dụng cho |
|---|---|
| Phân vùng tương đương | Loại nguồn, loại thay đổi bản kê, vai trò người dùng, định dạng tài liệu |
| Phân tích giá trị biên | Mọi giới hạn số trong mã (bảng 5.3): kiểm thử tại `min-1`, `min`, `max`, `max+1` |
| Chuyển trạng thái | Máy trạng thái của nguồn, cấu hình, lần chạy, bước, ứng viên, tham chiếu đọc, nhiệm vụ duyệt, bản kê. Phủ mọi chuyển hợp lệ (0-switch) và thử mọi chuyển không hợp lệ |
| Bảng quyết định | Cổng M05 (số nguồn, trạng thái M04), cổng chất lượng M08, ma trận vai trò và quyền |
| Kiểm thử theo cặp (pairwise) | Tổ hợp cấu hình: vai trò × endpoint × trạng thái tài nguyên khi số tổ hợp đầy đủ quá lớn |
| Kiểm thử theo thuộc tính (property-based) | Bất biến: chuẩn hóa là lũy đẳng; checksum ổn định; chạy lại cho kết quả trùng; hợp nhất RRF không phụ thuộc thứ tự đầu vào khi điểm bằng nhau |
| Tiêm lỗi (fault injection) | Tắt worker, mất Redis, mất PostgreSQL, giao thông điệp trùng, sai thứ tự, hết hạn lease |
| Kiểm thử biến hình (metamorphic) | Truy xuất: thêm tài liệu không liên quan không làm mất kết quả đúng; hoán vị câu hỏi đồng nghĩa giữ kết quả trong top-k |
| Đoán lỗi | Đầu vào rỗng, Unicode tiếng Việt tổ hợp và dựng sẵn, ký tự điều khiển, tệp hỏng, tệp 0 byte, JSON lồng sâu, chuỗi rất dài |
| Đối chiếu dữ liệu vàng | Liên kết thực thể, làm giàu ngữ nghĩa, truy xuất |

### 5.3. Các giới hạn đã xác định trong mã (dùng cho phân tích giá trị biên)

Người thực hiện phải đọc lại giá trị trong mã tại thời điểm chạy và dùng giá trị đó; bảng dưới đây là giá trị tại commit `16cee10`; đường dẫn tính từ `src/data_platform/`.

| Thành phần | Giới hạn | Giá trị | Vị trí |
|---|---|---|---|
| L1-M03 | Số trang tối đa mỗi lần chạy | 10 000 | `layer1_integration/m03_validation_discovery/domain/values.py` |
| L1-M03 | Số mục tối đa | 1 000 000 | như trên |
| L1-M03 | Hạn chót lần chạy | 900 s | như trên |
| L1-M03 | Tuổi tối đa của ứng viên khi phát hành | 900 s | `.../domain/publication.py` |
| L1-M03 | Thời hạn tham chiếu đọc | 24 giờ | `.../domain/references.py` |
| L4-M01 | Kích thước yêu cầu / câu truy vấn | 64 KiB / 8 KiB | `layer4_access/m01_unified_access/domain/limits.py` |
| L4-M01 | Số phạm vi / `top_k` / kích thước trang | 1–16 / 1–20 / 1–100 | như trên |
| L4-M01 | Hạn chót / kích thước phản hồi | 30 s / 1 MiB | như trên |
| L4-M01 | Độ dài con trỏ phân trang / thời hạn | 4 096 ký tự / 15 phút | như trên |
| Nền tảng | Ràng buộc thời gian | giới hạn mềm < giới hạn cứng < visibility timeout của broker | `foundation/infrastructure/configuration/settings.py`; mặc định visibility timeout 14 400 s |
| L2-M01 | Số lần thử mỗi bước, tổng số lần thử, lease | Theo chính sách `thesis-m01-m08-v1` | `layer2_processing/m01_processing_workflow/domain/policy.py` |
| L2-M05 | Cận dưới precision / recall ứng viên / recall tự động cộng duyệt | ≥ 9 900 bp / ≥ 9 500 bp / ≥ 9 900 bp | `layer2_processing/m05_entity_resolution/public/v1/policies.py` |
| L2-M05 | Liên kết theo điểm | tắt (`auto_link_enabled = false`), ngưỡng 9 000 / 7 000 | `layer2_processing/m05_entity_resolution/composition.py` |

### 5.4. Nguyên tắc tối ưu thời gian chạy

1. Kiểm thử đơn vị và hợp đồng không được mở kết nối mạng; một ca vượt 2 giây bị coi là lỗi thiết kế ca.
2. Chạy song song bằng `pytest-xdist` cho làn L1; làn tích hợp dùng một bộ container chung cho cả phiên và cô lập bằng lược đồ hoặc giao dịch riêng cho từng ca.
3. Mô hình bge-m3 chỉ được nạp ở bộ chất lượng truy xuất và làn L3; các bộ khác dùng bộ nhúng giả lập tất định.
4. Gemini không bao giờ được gọi thật trong làn L1 và L2; dùng bộ giả lập trả lời theo kịch bản.
5. Thời gian mục tiêu: làn L0 dưới 5 phút; L1 dưới 10 phút; L2 dưới 30 phút; L3 dưới 3 giờ.

---

## 6. Môi trường kiểm thử

| Làn | Tên | Nội dung | Điều kiện chạy |
|---|---|---|---|
| L0 | Tĩnh | `uv run python src/scripts/dev.py quality` (ruff, format, mypy), `src/scripts/check_architecture.py`, `src/scripts/verify_contracts.py`, `detect-secrets`, `pip-audit`, `bandit`, `npm run typecheck`, `npm run lint`, `npm run build`, `npm audit --omit=dev` | Luôn chạy |
| L1 | Không dịch vụ | Đơn vị, hợp đồng, kiến trúc, bảo mật mức đơn vị, kiểm thử giao diện (`npm run test`, `npm run test:a11y`) | Luôn chạy |
| L2 | Tích hợp | Tích hợp, hệ thống đầu-cuối qua API, chịu lỗi, hiệu năng | Cần PostgreSQL + pgvector, Redis, Neo4j, MongoDB dùng một lần (mục 6.1) |
| L3 | Dữ liệu thật | Nghiệm thu trên dữ liệu khóa luận, chất lượng truy xuất thật | Chủ dự án bật bằng `DP_TEST_ENABLE_REAL_LANE=1` |

### 6.1. Hạ tầng cho làn L2

Kho mã không còn tệp container. Làn L2 cần bốn dịch vụ dùng một lần; chọn một trong hai cách, ghi cách đã dùng vào báo cáo:

| Cách | Mô tả | Điều kiện |
|---|---|---|
| A (khuyến nghị) | Tạo `tests/infra/compose.test.yml` chỉ dành cho kiểm thử, chạy bằng Docker Desktop | Máy có Docker Desktop |
| B | Dùng bản cài cục bộ của PostgreSQL 17 + pgvector, Redis 7, Neo4j 5, MongoDB 7, với cơ sở dữ liệu và người dùng riêng tên `dp_test_*` do bộ kiểm thử tạo và xóa | Không có Docker |

| Dịch vụ | Ảnh (cách A) | Ghi chú |
|---|---|---|
| PostgreSQL | `pgvector/pgvector:pg17` | Cùng phiên bản chính với Supabase (PostgreSQL 17 + pgvector) |
| Redis | `redis:7` | Broker |
| Neo4j | `neo4j:5-community` | Thay cho AuraDB khi kiểm thử L3-M03 |
| MongoDB | `mongo:7` | Nguồn dữ liệu giả lập cho L1-M02 và L2-M02 |

Chuỗi kết nối của làn L2 chỉ đọc từ biến `DP_TEST_*`, không bao giờ từ `.env`. Trước khi chạy, bộ kiểm thử kiểm tra máy chủ đích là `127.0.0.1` hoặc `localhost`, nếu không thì dừng. Cổng chỉ gắn vào `127.0.0.1`, mật khẩu sinh ngẫu nhiên mỗi phiên, dữ liệu bị xóa sau phiên. Ghi phiên bản (và digest ảnh với cách A) vào báo cáo.

### 6.2. Làn L3

- Chạy trên ngăn xếp phát triển (khởi động bằng `src/scripts/dev_management.py`) theo `docs/runbooks/fresh-run.md`, gồm `src/scripts/reset_operational_data.py` và `src/scripts/sync_layer4_policy_scopes.py --apply`.
- Việc đặt lại dữ liệu là thao tác không hoàn tác được; người thực hiện phải hỏi chủ dự án trước khi chạy.
- Nguồn dữ liệu chỉ được đọc, không ghi.

### 6.3. Thông tin môi trường phải ghi vào báo cáo

Commit, thời điểm, hệ điều hành, CPU, RAM, phiên bản Python (3.12.11 theo `.python-version`), uv, Node, PostgreSQL, Redis, Neo4j, phiên bản các thư viện chính (FastAPI, Celery, SQLAlchemy, sentence-transformers), hạt giống ngẫu nhiên, checksum của các tập dữ liệu vàng.

---

## 7. Dữ liệu kiểm thử

| Mã | Tập dữ liệu | Nguồn gốc | Dùng cho |
|---|---|---|---|
| DS-01 | Bản ghi thương mại tổng hợp | Bộ sinh tất định trong `tests/support/datagen/`, gồm các collection mô phỏng khách hàng, đơn hàng, sản phẩm, có lỗi cố ý: trùng, thiếu trường, sai kiểu, sai định dạng ngày, Unicode tổ hợp | L2-M02, M04, M05 |
| DS-02 | Tài liệu tổng hợp | PDF, DOCX, TXT sinh bằng mã, gồm tài liệu bình thường, rỗng, 0 byte, hỏng, có mật khẩu, nhiều trang, có dữ liệu cá nhân giả | L2-M03, M06, M07 |
| DS-03 | Dữ liệu vàng liên kết thực thể | Có sẵn: `tests/layer2_processing/fixtures/gold/entity-resolution-gold-v1.json` (mỗi phân vùng calibration, held-out chỉ có 4 cụm và 4 cặp âm). **Cần mở rộng:** chủ dự án gán nhãn thêm tối thiểu 200 cặp lấy mẫu ngẫu nhiên phân tầng từ ứng viên M05 trên dữ liệu thật (khoảng một nửa khớp, một nửa không khớp), lưu thành `entity-resolution-gold-v2.json` | Chất lượng M05 |
| DS-04 | Dữ liệu vàng làm giàu ngữ nghĩa | **Chưa có trong kho.** Chủ dự án gán nhãn tối thiểu 30 tài liệu và 30 bản ghi lấy mẫu từ dữ liệu thật (thực thể, thuộc tính, quan hệ đúng kèm đoạn bằng chứng) | Chất lượng M06 |
| DS-05 | Bộ 26 câu hỏi truy xuất | **Chưa có trong kho:** `m07_chunking_embedding/README.md` chỉ ghi kết quả. Chủ dự án cung cấp tệp câu hỏi và danh sách đoạn hoặc tài liệu đúng của từng câu; khuyến nghị mở rộng lên 50 câu để giảm độ rộng khoảng tin cậy | Chất lượng truy xuất |
| DS-06 | Dữ liệu thật của khóa luận | 10 collection MongoDB (57 360 bản ghi), 120 tệp PDF | Chỉ làn L3 |

Khi DS-03 (bản mở rộng), DS-04 hoặc DS-05 chưa có, các ca TC-QUAL tương ứng ghi `BLOCKED` với lý do "thiếu dữ liệu vàng", không được thay bằng dữ liệu tự sinh rồi báo cáo như số liệu chất lượng. Hướng dẫn gán nhãn (định nghĩa "khớp", cách xử lý trường hợp mơ hồ) được ghi trong `tests/data/README.md` và nêu trong báo cáo.

Quy định: dữ liệu cá nhân trong DS-01, DS-02 là dữ liệu giả; mọi tập dữ liệu vàng được tính SHA-256 và lưu trong `tests/data/MANIFEST.json`; báo cáo từ chối chạy nếu checksum lệch.

---

## 8. Tổ chức mã kiểm thử

### 8.1. Hiện trạng và cách gom về một nguồn

Sau lần tái cấu trúc ngày 01/12/2026, kiểm thử backend đã nằm trong một cây duy nhất `tests/<tầng>/<module>/<loại>` (884 tệp được Git theo dõi, khoảng 1 660 hàm kiểm thử), trùng cấu trúc với `src/`. Kiểm thử giao diện gồm 35 tệp `*.test.ts(x)` nằm cạnh màn hình trong `src/frontend/management-web-app/src/`; không còn thư mục `e2e/` hay Playwright.

Vì vậy đợt này **không di chuyển hàng loạt**. Quy trình bắt buộc:

1. **Chạy mốc (baseline).** Chạy toàn bộ kiểm thử hiện có, lưu JUnit XML, độ phủ và bảng tổng hợp vào `tests/reports/baseline/`.
2. **Gắn thẻ Git** `test-baseline-<ngày>` trên commit hiện tại (chỉ tạo thẻ cục bộ; đẩy lên khi chủ dự án yêu cầu).
3. **Kiểm kê và gắn mã ca.** Lập `tests/reports/inventory.csv` (tệp, hàm, mức, module, mã ca, yêu cầu). Gắn `tc`/`req` cho các ca hiện có tương ứng với mục 9; không đổi logic của ca.
4. **Loại bỏ phần thừa,** ghi từng quyết định vào `tests/reports/cleanup_log.csv`:
   - 17 tệp trong các thư mục `performance/` hiện chỉ báo `BLOCKED` khi thiếu môi trường thật: chuyển phần đo còn giá trị sang bộ PERF/QUAL mới, xóa phần chỉ giữ chỗ;
   - ca trùng nội dung với ca khác: giữ một bản;
   - ca kiểm thử mã đã gỡ (ví dụ cổng `/api/management/v2`, cổng phát hành V3 của Tầng 2): xóa.
5. **Bổ sung các thư mục liên tầng** ở mục 8.2 cho những bộ không thuộc riêng module nào.
6. Dọn `.tmp/pytest`, `.tmp/pytest-cache` và các thư mục không được Git theo dõi còn sót lại sau đổi tên (kiểm tra bằng `git status --ignored`).

**Kiểm thử giao diện giữ nguyên vị trí** cạnh màn hình. Lý do: Vitest, `tsconfig` và bí danh đường dẫn của ứng dụng chỉ bao phủ `src/frontend/management-web-app/src`; di chuyển ra ngoài làm hỏng kiểm tra kiểu và đường dẫn nhập mà không đem lại giá trị kiểm thử. Tính "một nguồn" được bảo đảm bằng một điểm chạy duy nhất (`tests/run_all.py`) và một báo cáo duy nhất gom cả backend và frontend.

### 8.2. Cấu trúc đích

```
tests/
  TEST_PLAN.md                  # bản sao tài liệu này
  run_all.py                    # điểm chạy duy nhất (mục 13.1)
  conftest.py                   # hạt giống, đồng hồ giả, marker tc/req, thu thập metadata
  support/                      # tiện ích liên tầng
    datagen/                    # bộ sinh DS-01, DS-02
    fakes/                      # đồng hồ, bộ nhúng, Gemini giả lập
    services.py                 # kết nối và kiểm tra an toàn hạ tầng làn L2
    metrics.py                  # precision, recall, F1, R@k, MRR, nDCG, phân vị, bootstrap
  data/                         # dữ liệu vàng + MANIFEST.json + README.md (hướng dẫn gán nhãn)
  infra/compose.test.yml        # chỉ khi dùng cách A ở mục 6.1
  static/                       # làn L0
  architecture/                 # đã có
  foundation/                   # đã có
  layer1_integration/<mNN>/<loại>/   # đã có (unit, contract, integration, security, ...)
  layer2_processing/<mNN>/<loại>/    # đã có
  layer3_storage/<mNN>/<loại>/       # đã có
  layer4_access/<mNN>/<loại>/        # đã có
  layer5_management/<loại>/          # đã có
  system/                       # mới: luồng đầu-cuối qua API (bộ SYS)
  reliability/                  # mới: tiêm lỗi (bộ REL)
  security/                     # mới: bảo mật liên tầng (bộ SEC)
  performance/                  # mới: hiệu năng (bộ PERF)
  quality/                      # mới: chất lượng dữ liệu và truy xuất (bộ QUAL)
  acceptance/                   # mới: làn L3
  reporting/                    # mã sinh báo cáo
  reports/                      # đầu ra (không commit trừ bản cuối cùng)
```

Ca kiểm thử của mục 9.2 đến 9.6 được viết vào đúng thư mục module tương ứng; các bộ liên tầng (SYS, REL, SEC liên tầng, PERF, QUAL, L3) nằm ở thư mục mới. `testpaths` của pytest giữ là `tests`.

### 8.3. Quy ước

- Tên tệp `test_<chủ_đề>.py`; tên hàm mô tả hành vi: `test_publish_rejects_candidate_older_than_900_seconds`.
- Mỗi ca gắn mã bằng `@pytest.mark.tc("TC-L1-012")` và yêu cầu bằng `@pytest.mark.req("FR-03")`. Phía frontend dùng tiền tố trong tên: `"[TC-UI-004][FR-15] ..."`.
- Đánh dấu mức và làn: giữ các marker đã khai báo trong `pyproject.toml` (`unit`, `contract`, `integration`, `security`, `architecture`, `e2e`, `performance`) và thêm `system`, `reliability`, `quality`, `acceptance`, `tc`, `req`. Marker `e2e` hiện có (luồng smoke trong một module) được giữ nguyên nghĩa và không thay cho `system`.
- Cấu trúc thân ca theo Arrange, Act, Assert; một hành vi mỗi ca.
- Thư viện bổ sung tối thiểu (nhóm `dev`): `hypothesis`, `pytest-xdist`, `pytest-timeout`, `psutil`, `detect-secrets` (đã bị gỡ khỏi nhóm `dev`), `pip-audit`, `bandit`. Biểu đồ dùng `matplotlib` trong một nhóm phụ thuộc riêng `report`. Không thêm khung kiểm thử tải nặng; bộ hiệu năng dùng `httpx` với `asyncio` và phép đo `time.perf_counter_ns`.

---

## 9. Đặc tả các bộ kiểm thử chức năng

Ký hiệu cột: **KT** là kỹ thuật (EP phân vùng tương đương, BVA giá trị biên, ST chuyển trạng thái, DT bảng quyết định, PB theo thuộc tính, FI tiêm lỗi, EG đoán lỗi); **ƯT** là độ ưu tiên (C cao, T trung bình). Mỗi dòng là một điều kiện kiểm thử; người thực hiện tách thành một hoặc nhiều ca tham số hóa.

### 9.1. Bộ ARC: kiến trúc và hợp đồng

| Mã | Điều kiện kiểm thử | Kết quả mong đợi | KT | ƯT | Yêu cầu |
|---|---|---|---|---|---|
| TC-ARC-001 | Hướng phụ thuộc giữa các tầng và module theo `docs/architecture/boundaries.md` | Không module nào nhập trực tiếp phần nội bộ của module khác; chỉ qua `public/`; `src/scripts/check_architecture.py` và `tests/architecture/` đạt | Tĩnh | C | NFR-05 |
| TC-ARC-002 | Adapter hạ tầng chỉ được khởi tạo tại điểm lắp ghép: `bootstrap.py`, `bootstrap_layer2.py`, thư mục `wiring/` của mỗi tầng và một `composition.py` cho mỗi module | Không nơi nào khác khởi tạo adapter hạ tầng; mã `domain/` và `application/` không import điểm lắp ghép | Tĩnh | T | NFR-05 |
| TC-ARC-003 | Thông điệp giữa các tầng khớp lược đồ JSON trong `specs/<module>/contracts/` (`src/scripts/verify_contracts.py`) | Mọi ví dụ hợp lệ được chấp nhận; mọi ví dụ sai bị từ chối | EP | C | NFR-04 |
| TC-ARC-004 | OpenAPI sinh từ ứng dụng FastAPI (`app.openapi()`) so với `specs/l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml` và `specs/l4-m01-unified-access/contracts/openapi-knowledge-v1.yaml` | Liệt kê route thừa, thiếu, lệch tham số; mỗi chênh lệch được ghi là lỗi hoặc được giải thích | Tĩnh | C | NFR-05 |
| TC-ARC-005 | Tương thích phiên bản thông điệp | Thông điệp phiên bản cũ vẫn đọc được nếu hợp đồng cam kết; phiên bản không hỗ trợ bị từ chối có mã lỗi | EP | T | NFR-05 |
| TC-ARC-006 | Migration từ rỗng tới đầu (head): `bootstrap migrate`, `migrate-layer3`, `migration-status` | Áp dụng thành công trên CSDL rỗng; chỉ có các head được khai báo; chạy lại lần hai không thay đổi gì | Tích hợp | C | NFR-04 |

### 9.2. Bộ L1: Tầng 1

| Mã | Điều kiện kiểm thử | Kết quả mong đợi | KT | ƯT | Yêu cầu |
|---|---|---|---|---|---|
| TC-L1-001 | Đăng ký nguồn cho từng loại nguồn được hỗ trợ | Tạo nguồn ở `DRAFT`; cấu hình lưu tham chiếu tới thông tin xác thực, không lưu bí mật | EP | C | FR-01, NFR-02 |
| TC-L1-002 | Đăng ký với loại nguồn không hỗ trợ, trường bắt buộc thiếu, khóa nguồn trùng trong cùng tổ chức | Từ chối với mã lỗi xác định; không tạo bản ghi | EP, EG | C | FR-01 |
| TC-L1-003 | Chuyển trạng thái nguồn `DRAFT → ACTIVE → DISABLED → ARCHIVED` và mọi chuyển không hợp lệ | Chuyển hợp lệ thành công, có bản ghi kiểm toán; chuyển không hợp lệ bị từ chối, trạng thái không đổi | ST | C | FR-01, NFR-07 |
| TC-L1-004 | Cập nhật đồng thời cùng nguồn với `row_version` cũ | Lần ghi thứ hai bị từ chối do xung đột phiên bản | EG | C | NFR-04 |
| TC-L1-005 | Phiên bản cấu hình `DRAFT → VALIDATED → PUBLISHED → SUPERSEDED`, nhánh `REJECTED` | Phiên bản bất biến sau khi phát hành; phát hành bản mới đẩy bản cũ sang `SUPERSEDED` | ST | C | FR-01 |
| TC-L1-006 | Gửi lại lệnh tạo nguồn, kiểm tra, khám phá, phát hành với cùng `Idempotency-Key` và cùng thân | Trả về cùng kết quả, không tạo bản ghi thứ hai | EP | C | NFR-04 |
| TC-L1-007 | Cùng `Idempotency-Key`, khác thân yêu cầu | Từ chối với mã xung đột idempotency | EG | C | NFR-04 |
| TC-L1-008 | Kiểm tra kết nối thành công, sai thông tin xác thực, máy chủ không tới được, hết thời gian | Kết quả kiểm tra phân biệt đúng từng nguyên nhân; không lộ bí mật trong thông báo | EP, FI | C | FR-02, NFR-02 |
| TC-L1-009 | Khám phá cấu trúc MongoDB giả lập | Trả về cấu trúc kỹ thuật; không đọc giá trị bản ghi nghiệp vụ | EP | C | FR-02 |
| TC-L1-010 | Ngân sách lần chạy tại biên: số trang 10 000 và 10 001, số mục 1 000 000 và 1 000 001, hạn chót 900 s | Tại giới hạn: chạy; vượt giới hạn: dừng với trạng thái và lý do xác định; lần khám phá có thể ở `PARTIAL` và tiếp tục được | BVA | C | FR-02 |
| TC-L1-011 | Trạng thái lần chạy `QUEUED → RUNNING → SUCCEEDED / FAILED / CANCELLED / EXPIRED` | Chỉ các chuyển hợp lệ xảy ra | ST | C | FR-02 |
| TC-L1-012 | Phát hành ứng viên ở tuổi 900 s và 901 s | 900 s: chấp nhận; 901 s: từ chối | BVA | C | FR-03 |
| TC-L1-013 | Loại thay đổi bản kê `INITIAL`, `NO_CHANGE`, `CONFIG_ONLY`, `NON_BREAKING`, `BREAKING` | Phân loại đúng theo cặp dấu vân tay cũ và mới; phiên bản bản kê tăng đơn điệu; `BREAKING` chỉ phát hành được khi đã xác nhận (acknowledge) | EP, DT | C | FR-03 |
| TC-L1-014 | Tham chiếu đọc: cấp, dùng tại 24 giờ trừ 1 giây, đúng 24 giờ, sau khi thu hồi | Trước hạn: hợp lệ; đúng thời điểm hết hạn (`now >= expires_at`): `EXPIRED`, lý do `TTL_EXPIRED`; `REVOKED`: bị từ chối | BVA, ST | C | FR-03, NFR-02 |
| TC-L1-015 | Tham chiếu đọc chỉ cấp tập năng lực cố định | Thao tác ngoài năng lực bị từ chối | EP | C | NFR-02 |
| TC-L1-016 | Outbox của L1-M01 gửi sự kiện sau khi giao dịch hoàn tất | Sự kiện chỉ xuất hiện khi giao dịch commit; rollback thì không có sự kiện | FI | C | NFR-04 |

### 9.3. Bộ L2: Tầng 2

| Mã | Điều kiện kiểm thử | Kết quả mong đợi | KT | ƯT | Yêu cầu |
|---|---|---|---|---|---|
| TC-L2-001 | Khởi tạo lần chạy từ bản kê đã phát hành; từ bản kê chưa phát hành; từ tham chiếu đọc hết hạn | Chỉ trường hợp đầu thành công; trường hợp hết hạn trả lỗi; thao tác "Send to processing" ở màn hình chi tiết nguồn cấp tham chiếu mới (`publication_event`) và cho phép tạo lần chạy | EP | C | FR-04 |
| TC-L2-002 | Ảnh chụp đồ thị công việc được niêm phong khi tạo lần chạy | Thay đổi chính sách sau đó không ảnh hưởng lần chạy đã tạo; checksum ảnh chụp ổn định | PB | C | FR-04, NFR-01 |
| TC-L2-003 | Thứ tự thực thi theo đồ thị phụ thuộc | Không bước nào chạy trước khi bước phụ thuộc thành công | ST | C | FR-04 |
| TC-L2-004 | Trạng thái bước và lần chạy, gồm tạm dừng, tiếp tục, hủy, chạy lại (REPLAY) | Chuyển đúng; bước đã xong không chạy lại trong tiếp tục; REPLAY tạo lần chạy mới liên kết `replay_of_run_id` | ST | C | FR-04 |
| TC-L2-005 | Giành quyền bước (claim) với lease; hai worker giành cùng bước | Chỉ một worker giành được; `fencing_token` tăng mỗi lần giành | EG | C | NFR-04 |
| TC-L2-006 | Worker có `fencing_token` cũ cố ghi kết quả sau khi lease đã chuyển | Lần ghi bị từ chối; kết quả của worker mới được giữ | FI | C | NFR-04 |
| TC-L2-007 | Số lần thử mỗi bước tại giới hạn và vượt giới hạn (giá trị đọc từ chính sách `thesis-m01-m08-v1`) | Tại giới hạn: thử lại; vượt: bước `FAILED` với lý do xác định | BVA | C | NFR-03 |
| TC-L2-008 | Cổng thủ công M05: số nguồn 1 và 2; M04 có bước chưa thành công | Mở cổng chỉ khi ≥ 2 nguồn và mọi bước M04 thành công | DT, BVA | C | FR-04, FR-07 |
| TC-L2-009 | Cổng thủ công M06, M07, M08 | Không tự chạy; chạy sau khi người có quyền mở cổng | DT | C | FR-04 |
| TC-L2-010 | L2-M02 (`m02_ingestion`) đọc MongoDB theo lô, gồm collection rỗng, collection lớn, tài liệu lồng sâu, kiểu BSON đặc biệt | Số bản ghi đọc bằng số bản ghi nguồn; không mất, không trùng | EP, EG | C | FR-05 |
| TC-L2-011 | L2-M03 trích xuất PDF, DOCX, TXT bình thường | Văn bản trích ra khớp nội dung; có vị trí trích dẫn | EP | C | FR-05 |
| TC-L2-012 | Tài liệu 0 byte, hỏng, có mật khẩu, sai phần mở rộng, định dạng chưa hỗ trợ | Bước thất bại có kiểm soát hoặc bỏ qua có ghi lý do; không làm hỏng các tài liệu khác trong lần chạy | EG | C | FR-05, NFR-03 |
| TC-L2-013 | L2-M04 chuẩn hóa theo chính sách có phiên bản | Mỗi biến đổi có nhật ký theo trường; chuẩn hóa hai lần cho kết quả như một lần | PB | C | FR-06, NFR-01 |
| TC-L2-014 | Chuẩn hóa Unicode tiếng Việt (dựng sẵn và tổ hợp), khoảng trắng, định dạng ngày, số | Hai dạng Unicode của cùng chuỗi cho cùng kết quả | EP, PB | C | FR-06 |
| TC-L2-015 | Phát hiện nhóm trùng lặp | Bản ghi trùng được gom đúng nhóm; bản ghi khác biệt không bị gom | EP | T | FR-06 |
| TC-L2-016 | L2-M05 tầng liên kết tất định | Cặp khớp khóa tất định được liên kết tự động | EP | C | FR-07 |
| TC-L2-017 | L2-M05 cặp không chắc chắn | Đưa vào hàng duyệt, không liên kết tự động (liên kết theo điểm đang tắt) | DT | C | FR-07 |
| TC-L2-018 | L2-M05 tách biệt calibration và held-out | Chính sách được đóng băng trước khi chạy held-out; held-out chỉ chạy một lần mỗi chính sách | ST | C | FR-07 |
| TC-L2-019 | L2-M06 làm giàu bằng luật; có và không có mô hình ngôn ngữ giả lập | Mọi kết quả gắn bằng chứng trỏ tới đoạn nguồn; kết quả không có bằng chứng không được chấp nhận | DT | C | FR-08, NFR-01 |
| TC-L2-020 | L2-M06 khi mô hình ngôn ngữ lỗi, hết thời gian, trả JSON sai lược đồ | Xử lý có kiểm soát theo hành vi thiết kế trong mã; không phát hành kết quả không hợp lệ | FI, EG | C | FR-08, NFR-03 |
| TC-L2-021 | L2-M07 chia đoạn: tài liệu ngắn hơn một đoạn, đúng một đoạn, rất dài | Không mất văn bản; ranh giới đoạn tất định | BVA, PB | C | FR-09 |
| TC-L2-022 | L2-M07 che dữ liệu cá nhân trước khi lập chỉ mục | Dữ liệu cá nhân giả trong DS-02 không xuất hiện ở đoạn đã che và ở chỉ mục | EP | C | FR-09, NFR-02 |
| TC-L2-023 | L2-M07 nhúng tất định | Cùng đầu vào, cùng hồ sơ mô hình cho cùng vector và checksum tập | PB | C | FR-09, NFR-01 |
| TC-L2-024 | L2-M08 từng luật `QR-001` đến `QR-018` (`m08_quality_review`): trường hợp đạt và vi phạm, trên lần chạy tài liệu và lần chạy bản ghi | Mỗi luật phát hiện đúng vi phạm, không báo nhầm trên dữ liệu đạt | DT | C | FR-10 |
| TC-L2-025 | Cổng chất lượng và mức đầy đủ của bản kê | `COMPLETE` khi mọi nhóm bắt buộc đạt; `PARTIAL` kèm danh sách loại trừ có lý do | DT | C | FR-10 |
| TC-L2-026 | Bản kê kết quả chỉ chứa tham chiếu chính xác (định danh, phiên bản, checksum) | Không chứa dữ liệu thô; checksum khớp nội dung | EP | C | FR-10, NFR-01 |
| TC-L2-027 | Nhiệm vụ duyệt: giữ chỗ, hết hạn giữ chỗ, hai người duyệt cùng lúc | Chỉ người giữ chỗ được quyết định; hết hạn thì nhiệm vụ trở lại hàng | ST | C | FR-11 |
| TC-L2-028 | Quyết định duyệt bắt buộc có mã lý do; người duyệt không có vai trò phù hợp | Thiếu lý do bị từ chối; sai vai trò bị từ chối | DT | C | FR-11, NFR-02 |
| TC-L2-029 | Chạy lại M08 sau duyệt tạo bản kê phiên bản mới | Bản kê v2 tham chiếu kết quả đã duyệt; v1 không bị sửa | ST | C | FR-11 |
| TC-L2-030 | Tuyến chưa hiện thực của M02 (PostgreSQL, REST, MCP) và định dạng ngoài PDF/DOCX/TXT của M03 | Trả trạng thái `PLANNED_NOT_IMPLEMENTED` hoặc lỗi có kiểm soát; không làm hỏng lần chạy | EP | T | FR-05 |

### 9.4. Bộ L3: Tầng 3

| Mã | Điều kiện kiểm thử | Kết quả mong đợi | KT | ƯT | Yêu cầu |
|---|---|---|---|---|---|
| TC-L3-001 | L3-M04 kéo bản kê đã phát hành và đọc lại chính xác theo (tổ chức, bản kê, phiên bản, checksum) | Checksum lệch thì từ chối vật chất hóa | EP | C | FR-12, NFR-04 |
| TC-L3-002 | Định tuyến nhóm tham chiếu tới module sở hữu | `NORMALIZED_RECORDS`, `NORMALIZED_TEXT`, `ENTITY_RESOLUTION`, `SEMANTIC_ARTIFACTS` tới L3-M01; `CHUNK_SETS`, `EMBEDDING_SETS` tới L3-M02; đồ thị dựng từ kết quả L2-M05, L2-M06 tới L3-M03 | DT | C | FR-12 |
| TC-L3-003 | Con trỏ hiện hành chỉ tiến khi mọi biên nhận hoàn tất | Một module thất bại thì con trỏ không tiến; Tầng 4 vẫn đọc tập cũ | FI | C | FR-12, NFR-04 |
| TC-L3-004 | Vật chất hóa lặp lại cùng bản kê | Không tạo bản ghi trùng; biên nhận không đổi | PB | C | NFR-04 |
| TC-L3-005 | Vật chất hóa dở dang rồi tiếp tục | Hoàn tất đúng; số mục đã xác minh bằng số mục yêu cầu | FI | C | NFR-03 |
| TC-L3-006 | Lineage: mỗi kết quả trong kho có cạnh tới bản kê, lần chạy, nguồn | Truy ngược được tới nguồn Tầng 1; tác vụ định kỳ `layer3.m04.resolve-sources.v1` (5 phút) chuyển nguồn từ `UNRESOLVED` sang `VERIFIED`. Ghi nhận hạn chế đã biết: con trỏ bằng chứng của đoạn tài liệu chưa có vị trí trang | EP | C | FR-14, NFR-01 |
| TC-L3-007 | L3-M02 tìm kiếm từ khóa (A) và vector (B) khớp kết quả tìm kiếm đánh giá của L2-M07 | Định danh và điểm trùng khớp trong sai số 1e-5 | Đối chiếu | C | FR-12 |
| TC-L3-008 | L3-M02 HNSW so với tìm kiếm chính xác | Báo cáo Recall@10 của HNSW (mục 10.4) | Đo | T | NFR-06 |
| TC-L3-009 | L3-M03 dựng đồ thị: nút và cạnh khớp kết quả nguồn, không trùng nút khi chạy lại | Số nút, cạnh bằng giá trị kỳ vọng tính từ dữ liệu đầu vào | PB | C | FR-12 |
| TC-L3-010 | Đồng bộ lại (resync) sau khi mất dữ liệu đồ thị | Đồ thị được dựng lại khớp với bản kê hiện hành | FI | T | NFR-03 |
| TC-L3-011 | Tầng 3 không lưu dữ liệu thô | Không bảng nào trong lược đồ L3 chứa nội dung nguồn chưa qua M08 | Tĩnh | C | NFR-02 |

### 9.5. Bộ L4: Tầng 4

| Mã | Điều kiện kiểm thử | Kết quả mong đợi | KT | ƯT | Yêu cầu |
|---|---|---|---|---|---|
| TC-L4-001 | Thứ tự xử lý truy vấn: định danh, hạn mức, kiểm tra quyền trước, đọc con trỏ, lập kế hoạch, truy xuất, ghép, kiểm tra quyền sau, xác thực lại, ghi kiểm toán, phát hành | Thứ tự đúng; một bước thất bại thì không phát hành câu trả lời | ST | C | FR-13 |
| TC-L4-002 | Giới hạn biên của yêu cầu (bảng 5.3) | Tại giới hạn chấp nhận; vượt giới hạn bị từ chối với mã lỗi xác định | BVA | C | FR-13, NFR-02 |
| TC-L4-003 | Phạm vi không được cấp quyền | Không kết quả nào ngoài phạm vi được cấp xuất hiện trong câu trả lời, kể cả trong trích dẫn | DT | C | NFR-02 |
| TC-L4-004 | Chính sách truy cập thay đổi giữa lúc kiểm tra trước và sau | Kiểm tra sau phát hiện và loại bỏ kết quả không còn được phép | FI | C | NFR-02 |
| TC-L4-005 | Ảnh chụp `CURRENT` và `PINNED` | `PINNED` trả kết quả theo phiên bản được ghim kể cả khi con trỏ đã tiến | ST | C | FR-13, NFR-01 |
| TC-L4-006 | Hợp nhất RRF k = 60 | Kết quả khớp công thức; thứ tự ổn định khi điểm bằng nhau | PB | C | FR-13 |
| TC-L4-007 | Mọi mục trong câu trả lời có bằng chứng trỏ về phiên bản kết quả | Không có mục không bằng chứng | EP | C | FR-13, NFR-01 |
| TC-L4-008 | Con trỏ phân trang: hợp lệ, bị sửa, hết hạn 15 phút, dài hơn 4 096 ký tự | Chỉ con trỏ hợp lệ còn hạn được chấp nhận | BVA, EG | C | FR-13 |
| TC-L4-009 | Hạn chót 30 s và một lần thử lại | Vượt hạn chót trả lỗi hết thời gian, không trả câu trả lời dở dang | FI | T | NFR-03 |
| TC-L4-010 | Tầng 3 và Tầng 4 bật bằng cờ `DATA_PLATFORM_ENABLE_*` | Khi chưa bật cờ, `/api/knowledge/v1` và các màn hình liên quan trả trạng thái không khả dụng có kiểm soát | EP | T | FR-13 |
| TC-L4-011 | Tra cứu metadata và lineage qua L4-M06 | Trả đúng chuỗi nguồn gốc của một kết quả | EP | C | FR-14 |
| TC-L4-012 | Nhật ký kiểm toán truy cập | Mỗi truy vấn có một bản ghi chiếu an toàn (không chứa nội dung nhạy cảm) trong journal `DATA_PLATFORM_LAYER4_AUDIT_JOURNAL_FILE`; sau khởi động lại, trình xem kiểm toán nạp lại được | EP | C | NFR-07 |

### 9.6. Bộ L5: cổng quản trị và ứng dụng web

| Mã | Điều kiện kiểm thử | Kết quả mong đợi | KT | ƯT | Yêu cầu |
|---|---|---|---|---|---|
| TC-L5-001 | Ma trận vai trò × endpoint cho mọi route của `/api/management/v1` và `/api/knowledge/v1`. Danh sách vai trò lấy từ mã: `layer5_management/m01_management_gateway/api/dependencies.py` (`_LAYER3_READ_ROLES`, `_KNOWLEDGE_ROLES`), `common/identity.py` (`ADMIN_ROLES`), `layer1_integration/m01_source_registry/application/authorization.py` | Mỗi cặp trả 2xx hoặc 403 đúng như khai báo trong mã; sinh bảng ma trận vào báo cáo | DT, pairwise | C | NFR-02 |
| TC-L5-002 | Thiếu header định danh, header sai định dạng, tổ chức khác | 401 hoặc 403; không lộ dữ liệu tổ chức khác | EP, EG | C | NFR-02 |
| TC-L5-003 | Phản hồi lỗi theo một định dạng thống nhất, không chứa stack trace hay bí mật | Đạt cho mọi mã lỗi 4xx, 5xx | EG | C | NFR-02 |
| TC-L5-004 | Phân trang và lọc ở các endpoint danh sách | Biên trang đầu, trang cuối, trang rỗng đúng | BVA | T | FR-15 |
| TC-L5-005 | Màn hình đọc không gọi tầng khác khi đang giữ unit of work | Không xảy ra cạn kết nối khi gọi đồng thời (`docs/design/layer5/INTEGRATION.md`) | FI | C | NFR-03 |
| TC-L5-006 | `/health` và trạng thái từng tầng khi Redis, PostgreSQL, Neo4j ngừng | Báo đúng thành phần `UNAVAILABLE`, không treo | FI | C | NFR-07 |
| TC-UI-001 | Kiểm thử thành phần giao diện (Vitest) cho các màn hình trong `src/modules/` (8 nhóm: overview, sources, processing, outputs, quality, catalog, monitoring, administration) | Hiển thị đúng ở trạng thái tải, rỗng, lỗi, có dữ liệu | EP | C | FR-15 |
| TC-UI-002 | Biểu mẫu: kiểm tra đầu vào bằng zod | Thông báo lỗi đúng trường; không gửi yêu cầu khi đầu vào sai | EP, BVA | C | FR-01, FR-11 |
| TC-UI-003 | *(Tùy chọn, cần thêm Playwright)* E2E trình duyệt: đăng ký nguồn → kiểm tra → khám phá → phát hành → tạo lần chạy → theo dõi bước | Hoàn thành luồng trên ngăn xếp làn L2 | Hệ thống | T | FR-01..04, FR-15 |
| TC-UI-004 | *(Tùy chọn, cần thêm Playwright)* E2E trình duyệt: duyệt một nhiệm vụ và xem bản kê mới | Hoàn thành luồng | Hệ thống | T | FR-11 |
| TC-UI-005 | Khả năng tiếp cận bằng axe-core (`npm run test:a11y`) trên các màn hình chính | Không có vi phạm mức `critical` và `serious` theo WCAG 2.1 AA | Công cụ | T | Khả dụng |

### 9.7. Bộ SYS: luồng hệ thống đầu-cuối

Chạy trên làn L2 bằng DS-01 và DS-02 qua `/api/management/v1`, không gọi trực tiếp vào hàm nội bộ.

| Mã | Luồng | Tiên tri |
|---|---|---|
| TC-SYS-001 | Nguồn MongoDB giả lập → L1 phát hành → L2 M02, M03, M04 tự chạy → mở cổng M05–M08 → bản kê `COMPLETE` | Số bản ghi qua từng bước bảo toàn theo công thức: đầu vào = đầu ra + loại bỏ có lý do |
| TC-SYS-002 | Thư mục tài liệu giả lập → M03 → M06 → M07 → M08 → Tầng 3 → truy vấn Tầng 4 | Câu trả lời có trích dẫn trỏ tới đúng tài liệu nguồn |
| TC-SYS-003 | Hai nguồn → M05 liên kết giữa nguồn → đồ thị có cạnh giữa thực thể của hai nguồn | Số cạnh liên nguồn bằng số cặp khớp tất định trong DS-01 |
| TC-SYS-004 | Duyệt nhiệm vụ → chạy lại M08 → bản kê v2 → Tầng 3 tiến con trỏ → Tầng 4 trả kết quả mới; ảnh chụp `PINNED` vẫn trả kết quả cũ | Đây là luồng `system-overview.md` mục 8 ghi chưa được thực hiện trên hệ thống thật; kết quả của ca này là bằng chứng đầu tiên |
| TC-SYS-005 | Truy vết ngược: từ một câu trả lời của Tầng 4 tới bản kê, lần chạy, bước, bản kê nguồn và nguồn Tầng 1 | Chuỗi truy vết đầy đủ, không có mắt xích `UNRESOLVED` sau khi tác vụ phân giải chạy |
| TC-SYS-006 | Tái lập: chạy hai lần luồng TC-SYS-001 trên cùng dữ liệu và cấu hình | Checksum ảnh chụp, bản kê và tập kết quả trùng khớp |

---

## 10. Đặc tả kiểm thử phi chức năng

### 10.1. Bộ REL: khả năng chịu lỗi (tiêm lỗi)

Mỗi kịch bản ghi: trạng thái trước sự cố, cách tiêm lỗi, quan sát, thời gian phục hồi, số tác vụ mất, số kết quả trùng. Visibility timeout, lease và chu kỳ beat được rút ngắn qua cấu hình kiểm thử (vẫn giữ ràng buộc ở bảng 5.3) để bộ chạy nhanh.

| Mã | Kịch bản | Kết quả mong đợi | Yêu cầu |
|---|---|---|---|
| TC-REL-001 | Buộc dừng tiến trình worker (`psutil.Process.kill()`) giữa lúc xử lý bước | Thông điệp được giao lại sau visibility timeout; lease hết hạn; bước hoàn tất đúng một lần về mặt hiệu ứng | NFR-03, NFR-04 |
| TC-REL-002 | Dừng Redis 60 giây khi có tác vụ trong hàng | Worker và API không thoát (cấu hình nối lại broker không giới hạn); `/health` báo Redis `UNAVAILABLE`; sau khi Redis trở lại, mọi tác vụ hoàn tất; outbox gửi lại thông điệp chưa giao | NFR-03 |
| TC-REL-003 | Dừng PostgreSQL giữa giao dịch | Giao dịch rollback; không có trạng thái nửa vời; hệ thống tiếp tục sau khi CSDL trở lại | NFR-03, NFR-04 |
| TC-REL-004 | Giao cùng thông điệp hai lần (mô phỏng at-least-once) | Inbox loại thông điệp lặp; hiệu ứng xảy ra một lần | NFR-04 |
| TC-REL-005 | Sự kiện trạng thái đến sai thứ tự | Trạng thái cuối đúng; sự kiện cũ không ghi đè sự kiện mới (dựa trên `revision`) | NFR-04 |
| TC-REL-006 | Mất thông điệp kích hoạt (kick) của Tầng 3 | Lịch beat phát hiện và vật chất hóa phần còn thiếu | NFR-03 |
| TC-REL-007 | Dừng Neo4j khi vật chất hóa | L3-M03 thất bại có thử lại; con trỏ hiện hành không tiến; tiếp tục sau khi Neo4j trở lại | NFR-03 |
| TC-REL-008 | Khởi động lại toàn bộ API và worker giữa lần chạy | Tác vụ phục hồi định kỳ của Tầng 2 đưa lần chạy về đúng tiến độ | NFR-03 |

### 10.2. Bộ SEC: bảo mật

| Mã | Điều kiện | Kết quả mong đợi | Yêu cầu |
|---|---|---|---|
| TC-SEC-001 | Quét bí mật bằng `detect-secrets` trên toàn kho | Không phát hiện mới ngoài baseline đã duyệt | NFR-02 |
| TC-SEC-002 | Quét lỗ hổng phụ thuộc (`pip-audit`, `npm audit`) | Liệt kê theo mức; mục tiêu không có lỗ hổng mức cao chưa giải thích | NFR-02 |
| TC-SEC-003 | Phân tích tĩnh `bandit` | Không có phát hiện mức cao chưa giải thích | NFR-02 |
| TC-SEC-004 | Mã hóa phong bì AES-256-GCM: mã hóa rồi giải mã; sửa một bit bản mã, nonce hoặc thẻ xác thực; dùng sai khóa | Giải mã thành công chỉ ở trường hợp đầu; các trường hợp còn lại bị từ chối | NFR-02 |
| TC-SEC-005 | Bí mật không xuất hiện trong log, phản hồi API, thông điệp broker, bản kê | Quét toàn bộ đầu ra thu được trong các bộ L2 và SYS bằng các chuỗi bí mật đã biết; số lần xuất hiện bằng 0 | NFR-02 |
| TC-SEC-006 | Cô lập tổ chức: người dùng tổ chức A đọc, sửa tài nguyên tổ chức B qua mọi endpoint có định danh | 403 hoặc 404; không lộ sự tồn tại | NFR-02 |
| TC-SEC-007 | Chèn mã: SQL injection, Cypher injection, chèn vào tham số tìm kiếm, path traversal trong tên tệp | Bị từ chối hoặc xử lý như dữ liệu thường; không thực thi | NFR-02 |
| TC-SEC-008 | Prompt injection trong tài liệu nguồn gửi tới mô hình ngôn ngữ (giả lập) | Kết quả không có bằng chứng hợp lệ bị loại; không thay đổi chính sách hay quyền | NFR-02 |
| TC-SEC-009 | Kho thông tin xác thực và kho đối tượng mã hóa trên đĩa (`.runtime/`) | Tệp trên đĩa không chứa bản rõ của bí mật hay nội dung nguồn | NFR-02 |

### 10.3. Bộ PERF: hiệu năng

Phương pháp chung: khởi động nóng (warm-up) 20 yêu cầu bị loại khỏi số liệu; mỗi phép đo lặp tối thiểu 100 mẫu; báo cáo trung bình, độ lệch chuẩn, p50, p95, p99, giá trị lớn nhất; chạy 3 lần độc lập và báo cáo trung vị của 3 lần. Ghi cấu hình máy. Các ngưỡng dưới đây là **ngưỡng tham chiếu do kế hoạch đặt ra**, không phải yêu cầu đã cam kết; báo cáo ghi số đo thực tế và so sánh với ngưỡng.

| Mã | Phép đo | Cách đo | Ngưỡng tham chiếu |
|---|---|---|---|
| TC-PERF-001 | Độ trễ các endpoint đọc chính của cổng quản trị | 1 kết nối, 100 mẫu mỗi endpoint | p95 < 500 ms |
| TC-PERF-002 | Khả năng chịu tải đọc | Mức đồng thời 1, 5, 10, 20, 50; mỗi mức 60 s | Báo cáo thông lượng (yêu cầu/s), p95, tỷ lệ lỗi; xác định điểm bão hòa |
| TC-PERF-003 | Độ trễ truy vấn Tầng 4 theo loại kế hoạch | 26 câu hỏi DS-05, mỗi câu 5 lần | p95 < 3 s; không vượt hạn chót 30 s |
| TC-PERF-004 | Thông lượng Tầng 2 theo bước | Thời gian xử lý mỗi bước trên DS-01 và DS-02 cố định | Báo cáo bản ghi/s, tài liệu/phút |
| TC-PERF-005 | Khả năng mở rộng ngang | Lặp TC-PERF-004 cho hàng đợi trích xuất tài liệu với 1, 2, 4 worker `solo` (đặt số tiến trình qua biến cấu hình của `src/scripts/dev_management.py`); không áp dụng cho M05 vì M05 chạy một worker theo thiết kế | Báo cáo hệ số tăng tốc so với 1 worker; ghi RAM tiêu thụ |
| TC-PERF-006 | Độ trễ hàng đợi | Thời gian từ lúc gửi tác vụ đến lúc worker bắt đầu, khi hàng rỗng và khi hàng có 100 tác vụ | Báo cáo p50, p95 |
| TC-PERF-007 | Thời gian vật chất hóa Tầng 3 một bản kê | Từ lúc bản kê phát hành đến lúc con trỏ tiến | Báo cáo theo từng module |

### 10.4. Bộ QUAL: chất lượng dữ liệu và truy xuất

| Mã | Chỉ số | Công thức và cách tính |
|---|---|---|
| TC-QUAL-001 | Liên kết thực thể trên DS-03 (bản mở rộng) | TP, FP, TN, FN; Precision = TP/(TP+FP); Recall = TP/(TP+FN); F1 = 2PR/(P+R); tỷ lệ gộp sai, tách sai; recall ứng viên; khoảng tin cậy Wilson 95%; so với các ngưỡng trong `policies.py` (bảng 5.3). Báo cáo riêng kết quả trên gold-v1 (8 cụm) và chú thích rõ cỡ mẫu |
| TC-QUAL-002 | Làm giàu ngữ nghĩa trên DS-04 | Precision, Recall, F1; tỷ lệ kết quả có bằng chứng hợp lệ; số trích dẫn không hợp lệ; đo riêng chế độ chỉ luật và chế độ có mô hình (nếu có cấu hình Gemini ở làn L3) |
| TC-QUAL-003 | Truy xuất trên DS-05 (khi chủ dự án cung cấp) cho A (từ khóa), B (vector), C (lai RRF k=60) | R@1, R@5, R@10, MRR, nDCG@10. **Định nghĩa phải ghi rõ trong báo cáo:** R@k ở đây là tỷ lệ câu hỏi có ít nhất một đoạn đúng trong top-k (success@k), đúng với cách tính hiện có trong mã. Báo cáo thêm khoảng tin cậy 95% bằng bootstrap 10 000 lần vì cỡ mẫu chỉ 26 câu |
| TC-QUAL-004 | Recall@10 của HNSW so với tìm kiếm chính xác | Với mỗi câu hỏi: |HNSW top-10 ∩ chính xác top-10| / 10; báo cáo theo `hnsw.ef_search` ∈ {40, 100, 200} cùng độ trễ |
| TC-QUAL-005 | Bảo toàn dữ liệu qua đường ống | Đối soát số lượng: đầu vào, đầu ra, loại bỏ có lý do ở mỗi bước; chênh lệch không giải thích được phải bằng 0 |
| TC-QUAL-006 | Hiệu quả luật chất lượng M08 trên dữ liệu có lỗi cố ý của DS-01 | Tỷ lệ lỗi cố ý được phát hiện theo từng luật; số báo nhầm |
| TC-QUAL-007 | Kiểm thử biến hình truy xuất | Thêm 100 đoạn nhiễu không liên quan: R@5 của C không giảm quá 0,05 (ngưỡng tham chiếu) |

---

## 11. Tiêu chí

### 11.1. Tiêu chí bắt đầu

- Mã ở commit được chỉ định, cài đặt phụ thuộc thành công (`uv sync`, `npm ci`).
- Kết quả mốc (mục 8.1, bước 1) đã được lưu.
- Dữ liệu vàng có checksum khớp `MANIFEST.json`.

### 11.2. Tiêu chí kết thúc (hoàn thành kiểm thử)

| Tiêu chí | Mục tiêu |
|---|---|
| Ca ưu tiên C đạt | 100%, hoặc ca không đạt có lỗi ghi nhận và được chủ dự án chấp nhận |
| Ca ưu tiên T đạt | ≥ 95% |
| Phủ yêu cầu | 100% yêu cầu FR-01..FR-15, NFR-01..NFR-07 có ít nhất một ca đã chạy |
| Lỗi mức Nghiêm trọng và Cao còn mở | 0 |
| Độ phủ mã Python | Dòng ≥ 85% (cổng hiện có trong `pyproject.toml`); nhánh: báo cáo giá trị thực, mục tiêu ≥ 70%. Không viết ca chỉ để tăng độ phủ mà không có assertion có nghĩa |
| Độ phủ mã frontend | Báo cáo giá trị thực từ Vitest |
| Kiểm thử tĩnh | Không lỗi |
| Tính ổn định | Chạy lại toàn bộ làn L1 3 lần liên tiếp, không ca nào đổi kết quả (không có ca chập chờn) |

### 11.3. Đình chỉ và tiếp tục

Đình chỉ khi: migration thất bại, hạ tầng làn L2 không khởi động, hoặc hơn 20% ca của một bộ thất bại do cùng một nguyên nhân. Tiếp tục sau khi nguyên nhân được khắc phục và bộ đó được chạy lại toàn bộ.

### 11.4. Trạng thái kết quả

| Trạng thái | Ý nghĩa |
|---|---|
| `PASS` | Kết quả thực tế khớp kết quả mong đợi |
| `FAIL` | Không khớp; phải có mã lỗi DEF |
| `BLOCKED` | Không chạy được do môi trường hoặc phụ thuộc; ghi lý do |
| `SKIPPED` | Bỏ qua có chủ đích do ngoài phạm vi (mục 3.2) |
| `XFAIL` | Lỗi đã biết, gắn mã DEF, chưa sửa |
| `NEEDS_CONFIRMATION` | Kết quả mong đợi chưa xác định được từ mã và tài liệu |

---

## 12. Quản lý lỗi

Ghi vào `tests/reports/defects.csv` với các trường: mã (`DEF-001`…), ca phát hiện, tóm tắt, bước tái hiện, kết quả mong đợi, kết quả thực tế, mức độ, tầng/module, trạng thái (`OPEN`, `FIXED`, `VERIFIED`, `WONT_FIX`), commit sửa.

| Mức độ | Định nghĩa |
|---|---|
| Nghiêm trọng | Mất hoặc hỏng dữ liệu, lộ bí mật, vượt quyền, hệ thống không khởi động |
| Cao | Chức năng chính không dùng được, không có cách khắc phục tạm |
| Trung bình | Chức năng sai nhưng có cách khắc phục tạm |
| Thấp | Hiển thị, thông báo, tài liệu |

---

## 13. Báo cáo kết quả kiểm thử

### 13.1. Lệnh chạy

Tạo một điểm vào duy nhất `tests/run_all.py` (gọi qua `uv run python tests/run_all.py --lanes L0,L1,L2 [--with-l3]`). Lệnh thực hiện theo thứ tự: kiểm tra tiêu chí bắt đầu, chạy từng làn, thu thập kết quả, sinh báo cáo. Mỗi làn có thể chạy riêng.

### 13.2. Đầu ra

Thư mục `tests/reports/<YYYYMMDD-HHMM>_<commit7>/`:

| Tệp | Nội dung |
|---|---|
| `junit/*.xml` | Kết quả thô JUnit cho pytest và Vitest (reporter `junit`) |
| `coverage/` | `coverage.xml`, HTML độ phủ Python và frontend |
| `results.json` | Toàn bộ kết quả đã chuẩn hóa: mã ca, yêu cầu, bộ, làn, trạng thái, thời gian, thông điệp lỗi |
| `metrics/*.csv` | Số liệu hiệu năng, chất lượng, chịu lỗi (dữ liệu gốc của mọi bảng và biểu đồ) |
| `environment.json` | Thông tin mục 6.3 |
| `TEST_REPORT.md` | Báo cáo hoàn thành kiểm thử, đọc được trực tiếp |
| `TEST_REPORT.html` | Cùng nội dung, một tệp tự chứa để mở bằng trình duyệt |
| `latex/*.tex` | Các bảng dùng trực tiếp cho Chương 4 |
| `figures/*.pdf` | Biểu đồ đen trắng |
| `defects.csv`, `inventory.csv`, `cleanup_log.csv` | Mục 12 và mục 8.1 |

### 13.3. Cấu trúc `TEST_REPORT.md` (báo cáo hoàn thành kiểm thử)

1. **Thông tin chung:** mã báo cáo, commit, thời điểm, người thực hiện, tham chiếu tới KHKT-DP-01.
2. **Tóm tắt:** một đoạn nêu phạm vi đã kiểm thử, kết quả tổng quát và kết luận có đạt tiêu chí kết thúc hay không.
3. **Môi trường kiểm thử:** bảng phần cứng, phần mềm, phiên bản, hạt giống, checksum dữ liệu.
4. **Sai khác so với kế hoạch:** mọi ca hoặc bộ không chạy, thay đổi ngưỡng, thay đổi môi trường, kèm lý do.
5. **Tổng hợp kết quả:**
   - Bảng theo bộ: tổng số ca, PASS, FAIL, BLOCKED, SKIPPED, XFAIL, tỷ lệ đạt, thời gian chạy.
   - Bảng theo mức kiểm thử và theo làn.
   - Bảng độ phủ mã theo tầng (dòng, nhánh).
6. **Ma trận truy vết yêu cầu:** mỗi dòng là một yêu cầu FR/NFR; các cột: số ca, số ca đạt, danh sách mã ca, kết luận (Đạt, Đạt một phần, Không đạt).
7. **Kết quả kiểm thử phi chức năng:** bảng và biểu đồ hiệu năng; bảng kịch bản chịu lỗi; bảng bảo mật; bảng chất lượng dữ liệu và truy xuất kèm khoảng tin cậy.
8. **Lỗi:** thống kê theo mức độ và trạng thái; danh sách lỗi còn mở.
9. **Đánh giá:** phân tích kết quả theo từng đặc tính chất lượng ở mục 4; điểm mạnh; hạn chế đo được.
10. **Hạn chế của đợt kiểm thử:** cỡ mẫu của các tập dữ liệu vàng, hạ tầng thử khác hạ tầng thật (Neo4j cộng đồng thay AuraDB, PostgreSQL cục bộ thay Supabase), máy phát triển Windows đơn lẻ, các mục ngoài phạm vi.
11. **Kết luận và khuyến nghị.**
12. **Phụ lục:** danh sách đầy đủ ca kiểm thử và kết quả.

Văn phong báo cáo: tiếng Việt, trang trọng, câu đầy đủ, không dùng biểu tượng cảm xúc, số thập phân dùng dấu phẩy, đơn vị theo SI, thuật ngữ tiếng Anh để trong ngoặc ở lần xuất hiện đầu tiên.

### 13.4. Bảng LaTeX cho Chương 4

Sinh bằng mã, khớp mẫu khóa luận của chủ dự án:

- Chỉ dùng gói `array` và `longtable`; cột chữ dùng `>{\raggedright\arraybackslash}p{<rộng>}`, tổng bề rộng không quá 15 cm.
- Chú thích đặt trên bảng (`\caption` trước nội dung), có `\label{tab:c4-<tên>}`.
- Bảng dài hơn 20 dòng dùng `longtable` với `\endfirsthead` và tiêu đề "Bảng \thetable\ (tiếp theo)" ở `\endhead`.
- Thoát đúng ký tự đặc biệt của LaTeX (`_`, `%`, `&`, `#`); tên kỹ thuật bọc trong `\texttt{}`.
- Số thập phân dùng dấu phẩy trong bảng (ví dụ `0{,}85`).

Danh sách bảng tối thiểu: tổng hợp theo bộ; theo mức; độ phủ theo tầng; ma trận truy vết yêu cầu; ma trận vai trò và quyền; kịch bản chịu lỗi; hiệu năng endpoint; khả năng chịu tải; chất lượng liên kết thực thể; chất lượng truy xuất A/B/C; Recall@10 của HNSW; thống kê lỗi.

### 13.5. Biểu đồ

Đen trắng, phân biệt chuỗi bằng kiểu đường và ký hiệu điểm, không dùng màu; xuất PDF vector; phông chữ có dấu tiếng Việt; trục có tên và đơn vị. Tối thiểu: độ trễ p95 theo mức đồng thời; thông lượng theo mức đồng thời; hệ số tăng tốc theo số worker; R@k của A, B, C; Recall@10 và độ trễ theo `ef_search`. Mỗi biểu đồ đi kèm tệp CSV dữ liệu gốc.

---

## 14. Lộ trình thực hiện

| Giai đoạn | Công việc | Sản phẩm |
|---|---|---|
| G0 | Chạy mốc, gắn thẻ Git | `reports/baseline/`, thẻ Git |
| G1 | Dựng khung `tests/`: `conftest.py`, `support/`, đánh dấu, `run_all.py`, khung báo cáo với dữ liệu giả | Báo cáo rỗng sinh được đủ mọi tệp |
| G2 | Kiểm kê, gắn mã ca, dọn phần thừa (mục 8.1) | `inventory.csv`, `cleanup_log.csv`; làn L1 xanh |
| G3 | Bổ sung ca còn thiếu của mục 9 (đơn vị, hợp đồng, kiến trúc) | Ma trận truy vết phủ đủ yêu cầu |
| G4 | Hạ tầng làn L2; bộ tích hợp, SYS, UI E2E | Làn L2 chạy được |
| G5 | Bộ REL, SEC, PERF, QUAL | `metrics/*.csv` |
| G6 | Nhận DS-03 mở rộng, DS-04, DS-05 từ chủ dự án; chạy làn L3 khi được cho phép | Số liệu trên dữ liệu thật |
| G7 | Chạy chính thức toàn bộ trên một commit cố định, sinh báo cáo cuối | Báo cáo cuối cùng |

Sau mỗi giai đoạn, báo cho chủ dự án: số ca, số lỗi phát hiện, vấn đề cần quyết định.

---

## 15. Rủi ro và lưu ý

| Rủi ro | Biện pháp |
|---|---|
| Ca chập chờn do thời gian và thứ tự | Đồng hồ giả lập; chờ theo điều kiện có thời hạn thay cho `sleep`; chạy lại 3 lần để phát hiện |
| Lẫn trạng thái giữa các ca | Mỗi ca tích hợp dùng giao dịch rollback hoặc lược đồ riêng; không phụ thuộc thứ tự chạy (kiểm tra bằng `-p random` hoặc đảo thứ tự) |
| Kiểm thử chạy lâu | Tuân thủ mục 5.4; đánh dấu và tách bộ chậm |
| Mô hình bge-m3 tải lâu, tốn RAM | Chỉ nạp ở bộ QUAL và làn L3; lưu đệm mô hình |
| Độ phủ nhánh thấp hơn mục tiêu | Ưu tiên phủ nhánh xử lý lỗi của mã miền; báo cáo trung thực nếu chưa đạt |
| Làm hỏng dữ liệu thật | Làn L3 chỉ chạy khi được cho phép; tách biệt chuỗi kết nối kiểm thử và thật |
| Số liệu hiệu năng phụ thuộc máy | Ghi cấu hình máy; chạy 3 lần; không so sánh với hệ thống khác |
| Kết quả chất lượng trên mẫu nhỏ | Báo cáo khoảng tin cậy; không khái quát quá mức |
| Thiếu dữ liệu vàng (DS-03 mở rộng, DS-04, DS-05) | Yêu cầu chủ dự án cung cấp ở G6; ca tương ứng ghi `BLOCKED` nếu chưa có |
| Không có Docker trên máy Windows | Dùng cách B ở mục 6.1; kiểm tra an toàn máy chủ đích trước khi chạy |
| Bộ nhớ khi chạy nhiều worker `solo` (khoảng 230 MB mỗi tiến trình) | Giới hạn số worker trong làn L2; đo RAM ở TC-PERF-005 |

**Lưu ý để có một bộ kiểm thử tốt:**

1. Mỗi assertion phải kiểm tra một hành vi có ý nghĩa nghiệp vụ, không chỉ kiểm tra "không ném ngoại lệ".
2. Ca kiểm thử lỗi kiểm tra cả mã lỗi, thông điệp an toàn, và việc trạng thái không bị thay đổi.
3. Ưu tiên kiểm thử qua giao diện công khai (`public/v1`, API) thay vì chi tiết nội bộ để bộ kiểm thử bền khi mã tái cấu trúc.
4. Dùng giả lập ở ranh giới hệ thống (mạng, mô hình, đồng hồ), không giả lập chính đối tượng đang được kiểm thử.
5. Ca tích hợp với PostgreSQL thật thay vì SQLite khi hành vi phụ thuộc vào CSDL (khóa, giao dịch, pgvector).
6. Tên ca và thông điệp thất bại phải đủ rõ để hiểu lỗi mà không cần đọc mã.
7. Không commit thư mục `tests/reports/` trung gian; chỉ lưu bản báo cáo chính thức cuối cùng.

---

## Phụ lục A. Mẫu đặc tả ca kiểm thử

```
Mã ca:            TC-L1-012
Tên:              Phát hành ứng viên tại biên tuổi 900 giây
Yêu cầu:          FR-03
Bộ / Mức / Làn:   L1 / Đơn vị / L1
Kỹ thuật:         Phân tích giá trị biên
Ưu tiên:          Cao
Tiền điều kiện:   Ứng viên ở trạng thái READY; đồng hồ giả lập
Dữ liệu:          tuổi ứng viên ∈ {899 s, 900 s, 901 s}
Các bước:         1. Đặt đồng hồ bằng thời điểm tạo + tuổi
                  2. Gọi lệnh phát hành
Kết quả mong đợi: 899 s, 900 s: phát hành thành công, ứng viên PUBLISHED
                  901 s: PublicationRejected, ứng viên giữ nguyên trạng thái
Tiên tri:         Điều kiện `now - candidate_created_at > MAX_CANDIDATE_AGE` trong
                  layer1_integration/m03_validation_discovery/domain/publication.py
```

## Phụ lục B. Mẫu dòng ma trận truy vết

| Yêu cầu | Mô tả ngắn | Ca kiểm thử | Số ca | Đạt | Kết luận |
|---|---|---|---|---|---|
| FR-03 | Phát hành bản kê, cấp tham chiếu đọc | TC-L1-012..015, TC-SYS-001 | … | … | … |

## Phụ lục C. Thay đổi của phiên bản 1.1 so với 1.0

Đối chiếu với mã nguồn tại commit `16cee10` (sau các commit `c6f8447`, `393970c`, `4f4f854`, `16cee10`):

| Mục | Thay đổi | Lý do |
|---|---|---|
| Toàn bộ | Cập nhật đường dẫn theo cấu trúc `layerN_<vai trò>/mNN_<tên>/` | Thư mục mã và kiểm thử đã được đổi tên |
| 0 | Bỏ tham chiếu `AGENTS.md`; thêm quy tắc 9 về Windows | `AGENTS.md` không còn; môi trường tham chiếu là Windows 11 |
| 2 | Thêm `bootstrap_layer2.py`, REST `/api/knowledge/v1`, 14 tiến trình worker | Hiện trạng mã và `README.md` |
| 3.2 | Thêm: đóng gói container, E2E trình duyệt, `/api/management/v2` vào ngoài phạm vi | `Dockerfile`, tệp compose, Playwright và `api_v2.py` đã bị gỡ |
| 5.3 | Thêm cận dưới precision 9 900 bp và ngưỡng liên kết theo điểm của M05; giá trị mặc định visibility timeout | Đọc trực tiếp từ mã |
| 6.1 | Hạ tầng làn L2 có hai cách (Docker hoặc cài cục bộ), kèm kiểm tra an toàn máy chủ đích | Kho mã không còn tệp container |
| 7 | DS-03 chỉ có 8 cụm và 8 cặp âm; DS-04, DS-05 không có trong kho; yêu cầu chủ dự án bổ sung | Kiểm tra trực tiếp các tệp fixture |
| 8 | Bỏ di chuyển hàng loạt; giữ cây `tests/<tầng>/<module>/<loại>`; thêm thư mục liên tầng; giữ kiểm thử giao diện cạnh màn hình | Cây kiểm thử đã được chuẩn hóa trong lần tái cấu trúc |
| 9.1 | TC-ARC-004 đối chiếu OpenAPI sinh từ ứng dụng với hai tệp hợp đồng thay cho `npm run check:api` | Script `check:api` và `schema.ts` sinh tự động đã bị gỡ |
| 9.3 | Thay TC-L2-030 (thu hồi bản kê, vốn ngoài phạm vi) bằng ca từ chối có kiểm soát của tuyến chưa hiện thực; đổi "Process manifest" thành "Send to processing" | Tránh mâu thuẫn với mục 3.2; tên thao tác trên giao diện đã đổi |
| 9.6 | TC-UI-003, TC-UI-004 thành tùy chọn; TC-UI-005 dùng `npm run test:a11y` | Không còn Playwright |
| 10 | Bỏ TC-REL-009 và TC-SEC-009 cũ (phụ thuộc container); thêm TC-SEC-009 về dữ liệu mã hóa trên đĩa; TC-REL-001 dùng `psutil` | Không còn container; chạy trên Windows |
