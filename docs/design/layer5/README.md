# Thiết kế giao diện Layer 5 — Control Plane

> Cập nhật 2026-12-03. Bản đặc tả ban đầu (24/11/2026) được viết lại thành tài liệu mô tả thiết kế;
> bản gốc còn trong lịch sử git (commit `c6f84476`). Giá trị token, route và API dưới đây đã đối chiếu
> với mã nguồn trong `src/frontend/management-web-app/src/`; khi khác nhau, mã nguồn là chuẩn.

## 1. Tài liệu trong thư mục này

| Tệp | Nội dung |
| --- | --- |
| `README.md` | Mục tiêu, nguyên tắc, design system, danh mục màn hình |
| [`INTEGRATION.md`](INTEGRATION.md) | Nhật ký tích hợp: màn hình ↔ API, sai lệch so với thiết kế, các lỗi đã sửa |
| `<mã màn>/*.dc.html` | Mockup của từng màn hình, dựng bằng công cụ thiết kế trước khi lập trình |

**Về mockup:** đây là tệp mẫu theo cú pháp của công cụ thiết kế (`<x-dc>`, `{{ biến }}`). Chúng cần
`support.js` và `tokens.css` đi kèm, hai tệp này không có trong repo, nên **mở trực tiếp bằng trình
duyệt sẽ không hiển thị đúng**. Dùng chúng để đối chiếu bố cục và số đo trong mã; muốn trình chiếu
giao diện thì chạy hệ thống thật và chụp màn hình. Chữ trên mockup là tiếng Việt, giao diện hiện thực
dùng nhãn tiếng Anh, và số liệu trên mockup chỉ là dữ liệu mẫu.

## 2. Mục tiêu và người dùng

Layer 5 là **Control Plane**: nơi cấu hình, quan sát, vận hành, review và audit cả pipeline bốn layer.
Người dùng mục tiêu: Platform Admin, Data Engineer, Data Steward, Domain Reviewer, Security
Administrator — làm việc lâu trên màn hình nhiều dữ liệu.

Nguyên tắc ràng buộc từ kiến trúc:

1. Không hiển thị credential, bản ghi thô, nội dung file hay vector; chỉ định danh, phiên bản,
   checksum, mã lỗi an toàn.
2. Mọi số liệu lấy từ projection của gateway; trình duyệt không đọc database hay Layer 3.
3. `NOT_CONFIGURED` nghĩa là “tiến trình hiện tại chưa cấu hình”, không phải “thiếu chức năng” — hiển
   thị bằng trạng thái riêng, không dùng màu lỗi.
4. Mọi lệnh ghi đều có xác nhận (và lý do khi backend yêu cầu); tải lại trang không khởi động công việc.
5. Trạng thái không chỉ dựa vào màu: luôn có nhãn chữ và hình dạng chấm.

Tham chiếu phong cách: AWS Cloudscape (mật độ, chỉ báo trạng thái), Supabase (gọn, hiện đại),
OpenMetadata (trang chi tiết dạng tab), Airflow/Dagster (run grid, DAG).

## 3. Design system

Token là CSS variables trong
[`shared/theme/tokens.css`](../../../src/frontend/management-web-app/src/shared/theme/tokens.css),
đồng bộ sang theme Ant Design ở `ThemeProvider`.

| Hạng mục | Lựa chọn |
| --- | --- |
| Theme | Light mặc định, có Dark (`data-theme`) |
| Màu chính | Indigo `#4F46E5` (hover `#4338CA`) |
| Màu nhận diện layer | L1 `#0284C7` · L2 `#4F46E5` · L3 `#9333EA` · L4 `#DB2777` · L5 `#475569` (chỉ dùng cho vạch, icon) |
| Font | Inter (giao diện), JetBrains Mono (ID, checksum, mã lỗi) |
| Khoảng cách | Bước 4 px (4 → 48) |
| Bo góc | Control 6 px, card 10 px, overlay 12 px, chip 999 px |
| Kích thước | Sidebar 248 px (thu gọn 64), topbar 56, hàng bảng 36 px (compact) / 44 px |
| Độ nổi | Card dùng viền 1 px; shadow chỉ cho lớp phủ |
| Thư viện | Ant Design 6, Recharts, icon bộ Lucide qua `@iconify/react` |
| Màn hình chuẩn | 1440 × 900, hỗ trợ xuống 1280 và 1024 |

**Ánh xạ trạng thái** (một nơi duy nhất: `shared/status/statusMap.ts`):

| Biến thể | Ví dụ mã |
| --- | --- |
| success | `SUCCEEDED`, `PASS`, `CURRENT`, `VERIFIED`, `ANSWERED` |
| running | `RUNNING`, `DISPATCHED`, `READY`, `BUILDING` |
| pending | `QUEUED`, `PLANNED`, `PENDING`, `NOT_STARTED` |
| warning | `PARTIAL`, `DEGRADED`, `RETRY_WAIT`, `BETA`, `WAITING_FOR_*` |
| danger | `FAILED`, `QUARANTINED`, `BLOCKED`, `DENIED` |
| review | `REVIEW_REQUIRED`, `NEEDS_REVIEW`, `MODEL_ONLY`, `CONFLICT` |
| neutral | `NOT_CONFIGURED` (viền đứt), `DISABLED`, `SKIPPED`, `SUPERSEDED` |

`review` được tách khỏi `warning` để “cần người duyệt” không bị hiểu là lỗi.

**Component dùng chung** (`shared/ui/`): StatusBadge, IdChip, PageHeader, Pager, NotConfiguredState,
ConnectorLogo, Icon.

## 4. Khung ứng dụng và điều hướng

Sidebar trái chia nhóm theo công việc của người vận hành:

| Nhóm | Mục |
| --- | --- |
| Overview | Overview |
| Sources | Sources · Connectors · Asset Explorer · Approvals & Publishing · Validation & Discovery |
| Processing | Processing Overview · Processing Runs · Stage Orchestration |
| Outputs | Entities · Semantics · Chunks & Search |
| Quality | Quality Dashboard · Review Workspace |
| Catalog & Query | Data Catalog · Lineage · Knowledge Store Sync · Knowledge Query |
| Monitoring | System Health · Alerts & Errors |
| Administration | Policies · Audit Log · Access Control (chỉ quản trị viên) · Settings |

Topbar có ngữ cảnh tổ chức/vai, bảng lệnh (command palette), trung tâm thông báo và menu tài khoản
(Settings, Access Control cho quản trị viên, Sign out). Mục menu mà vai không được cấp hiển thị ổ khóa
và không mở được. Module L5-M01 (gateway) không có màn riêng mà thể hiện qua khung này.

## 5. Danh mục màn hình

Đường dẫn API tính từ `/api/management/v1`.

### Khung và tổng quan

| Mã | Màn hình | Route | Dùng để | API chính | Mockup |
| --- | --- | --- | --- | --- | --- |
| G-01 | App shell | (khung) | Điều hướng, bảng lệnh, thông báo | `/health`, `/layer2/capabilities`, `/layer3/status` | `G-01-shell` |
| G-02 | Overview | `/` | Sơ đồ dòng dữ liệu, KPI, việc cần chú ý | `/dashboard`, `/layer2/overview` | `G-02-command-center` |
| G-03 | Settings | `/settings` | Tài khoản và quyền của mình (hoặc danh tính header khi không đăng nhập), tùy chọn hiển thị | `/health` | `G-03-settings` |
| G-04 | Sign-in | `/login` (ngoài khung) | Đăng nhập tài khoản nội bộ; không có đăng ký | `/auth/config`, `POST /auth/login` | — |
| G-05 | Access Control | `/administration/access-control` | Ma trận tính năng × vai, quản lý tài khoản (chỉ quản trị viên) | `/access-control`, `/auth/me` | — |

### Nguồn và connector

| Mã | Màn hình | Route | Dùng để | API chính | Mockup |
| --- | --- | --- | --- | --- | --- |
| M02-01 | Connectors | `/sources/connectors` | Catalog và khả năng của connector | `/connectors` | `M02-01-connector-catalog` |
| M02-02 | Sources | `/sources` | Danh sách nguồn | `/sources` | `M02-02-sources` |
| M02-03 | Create Data Source | `/sources/new` | Wizard tạo nguồn | `POST /sources` | `M02-03-source-wizard` |
| M02-04 | Source details | `/sources/:sourceId` | Validate, Discover, manifest | `/sources/{id}/actions/{validate,discover}` | `M02-04-source-detail` |
| M02-05 | Validation & Discovery | `/sources/runs` | Theo dõi, hủy, chạy lại | `/runs` | `M02-05-validation-discovery-runs` |
| M02-06 | Asset Explorer | `/sources/assets` | Tài sản đã khám phá | `/assets` | `M02-06-asset-explorer` |
| M02-07 | Approvals & Publishing | `/sources/approvals` | Duyệt phạm vi, publish manifest | `/candidates` | `M02-07-approvals-publish` |

### Pipeline và kết quả

| Mã | Màn hình | Route | Dùng để | API chính | Mockup |
| --- | --- | --- | --- | --- | --- |
| M03-01 | Processing Overview | `/pipeline` | Tình trạng tám module | `/layer2/overview` | `M03-01-pipeline-overview` |
| M03-02 | Processing Runs | `/pipeline/runs` | Danh sách run, cancel/retry/restart | `/layer2/runs` | `M03-02-processing-runs` |
| M03-03 | Run details | `/pipeline/runs/:runId` | Lưới bước, DAG, đầu ra | `/layer2/runs/{id}/{steps,assets,outputs}` | `M03-03-run-detail` |
| M03-04 | Stage Orchestration | `/pipeline/stages` | Mở cổng M05 → M08, tiến độ | `/layer2/*/{readiness,progress,actions/start}` | `M03-04-stages` |
| M03-05 | System Health | `/monitoring/health` | Dịch vụ, module, store | `/health`, `/layer2/platform-health`, `/layer3/status` | `G-04-health` |
| M03-06 | Alerts & Errors | `/monitoring/alerts` | Tổng hợp vấn đề cần xử lý | tổng hợp ở trình duyệt | `M03-06-alerts` |
| M03-07 | Entities | `/outputs/entities` | Thực thể và liên kết | `/layer2/entity-resolution/explorer/*` | `M03-07-entities` |
| M03-08 | 360° Profile | `/outputs/entities/:entityId`, `/outputs/documents/:assetId` | Hồ sơ thực thể / tài liệu | `/layer2/semantic-enrichment/profiles/*` | `M03-08-profile360` |
| M03-09 | Semantics | `/outputs/semantics` | Kết quả M06 | `/layer2/semantic-enrichment/{summary,artifacts}` | `M03-09-semantics` |
| M03-10 | Chunks & Search | `/outputs/chunks` | Chunk, chỉ mục, tìm thử A/B/C | `/layer2/chunking-embedding/*` | `M03-10-chunks` |

### Chất lượng, catalog, quản trị

| Mã | Màn hình | Route | Dùng để | API chính | Mockup |
| --- | --- | --- | --- | --- | --- |
| M05-01 | Quality Dashboard | `/quality` | Cổng chất lượng theo run | `/layer2/quality-review/reports` | `M05-01-quality` |
| M05-02 | Quality report | `/quality/reports/:reportId` | Ma trận luật, từng đơn vị | `/layer2/quality-review/reports/{id}` | `M05-02-quality-report` |
| M05-03 | Review Workspace | `/quality/review` | Duyệt cặp M05 và kết quả M08, phím J/K/A/R/E | `…/review-items`, `…/explorer/reviews` | `M05-03-review` |
| M04-01 | Data Catalog | `/catalog` | Phạm vi, phiên bản đã phát hành | `/catalog/manifests` | `M04-01-catalog` |
| M04-02 | Manifest | `/catalog/manifests/:manifestId` | Tham chiếu, omission, định tuyến | `/layer2/quality-review/manifests/{id}` | `M04-02-manifest` |
| M04-03 | Lineage | `/catalog/lineage` | Truy vết có giới hạn | `POST /layer3/lineage` | `M04-03-lineage` |
| M04-04 | Knowledge Store Sync | `/catalog/storage` | Sức khỏe bốn store, resync | `/layer3/status`, `POST /layer3/resync` | `M04-04-storage` |
| M04-05 | Knowledge Query | `/catalog/query` | Truy vấn có kiểm soát, bằng chứng | `POST /knowledge/query` | `M04-05-query` |
| M06-01 | Policies | `/governance/policies` | Chính sách chỉ đọc | `/governance/access-policies`, `/layer2/*/policies` | `M06-01-policies` |
| M07-01 | Audit Log | `/audit` | Sự kiện và correlation | `/audit` | `M07-01-audit` |

## 6. Quyết định thiết kế chính

| Quyết định | Lý do |
| --- | --- |
| Tách “điều phối giai đoạn” khỏi “xem kết quả” | Trước đó mỗi trang vừa chạy vừa xem, khó theo đúng thứ tự M05 → M08 |
| Gộp hai hàng đợi duyệt (M05 và M08) vào Review Workspace | Người duyệt làm việc ở một nơi, thao tác bằng bàn phím |
| Gộp hồ sơ thực thể (M05) và hồ sơ ngữ nghĩa (M06) | Cùng một đối tượng nghiệp vụ |
| Bỏ trang debug (soạn JSON policy M04, bảng giá trị từng bản ghi) | Dữ liệu trung gian, không phục vụ vận hành; chỉ cần thống kê và policy chỉ đọc |
| Tiến độ trực tiếp bằng polling theo loại trang | Tác vụ dài (M08 vài phút); backend chưa có kênh push |
| Knowledge Query đi qua gateway | Token Layer 4 không đến trình duyệt |
| Khóa mục menu thay vì ẩn (trừ Access Control) | Người dùng biết tính năng tồn tại nhưng vai của mình chưa được cấp; quyết định cuối cùng vẫn ở gateway |

## 7. Khác biệt giữa thiết kế và hiện thực

- Nhãn giao diện chuyển sang tiếng Anh (mockup tiếng Việt).
- Bố cục DAG và lineage được vẽ trong mã của ứng dụng; không dùng thư viện đồ thị như dự tính ban đầu.
- Cảnh báo và thông báo tổng hợp ở trình duyệt vì chưa có kho cảnh báo.
- Số liệu độ trễ Layer 3 hiển thị “—” vì chưa được tính.
- Đăng nhập, khóa theo vai và Access Control (G-04, G-05) được thêm sau bản thiết kế, không có mockup.
- Chi tiết từng sai lệch và lỗi đã sửa: [`INTEGRATION.md`](INTEGRATION.md).
