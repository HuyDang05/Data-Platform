# Layer 5 — Đặc tả màn hình & prompt thiết kế UI/UX

> **Bản đặc tả gốc ngày 24/11/2026, giữ nguyên để đối chiếu — KHÔNG phải trạng thái hiện tại.** Phần "hiện trạng",
> "UI cũ", "khoảng trống backend" và prompt tích hợp bên dưới đã được thực hiện hoặc thay đổi. Trạng thái và ánh xạ
> màn ↔ API đúng nhất: [INTEGRATION.md](INTEGRATION.md) (mục đánh số lớn hơn thay thế mục cũ) và
> [management-user-guide](../../runbooks/management-user-guide.md).

Nov 24, 2026 · @Huy

## 1. Tóm tắt và căn cứ

Layer 5 mới gồm **30 màn hình** chia theo 7 module L5-M01…M07 của khóa luận, thay toàn bộ 32 route của UI cũ; 25 màn đã có đủ API, 4 màn mới có một phần dữ liệu, 1 màn (Lineage Explorer) cần API mới (mục 11).

**Căn cứ đã đọc (commit `aaefcdb`, 24/11/2026):**

- Gateway `src/data_platform/layer5/management_gateway/` (api.py 1.377 dòng, 106 khai báo route `/api/management/v1`, 13 route `/api/management/v2/layer2`), `layer2_runtime.py`, `layer2_capabilities.py` (REASON\_MESSAGES\_VI), `application.py`.
- Read model Layer 1 `layer1/management_runtime.py` (dashboard\_summary, source, run, candidate projections).
- Layer 3: `GET /layer3/status`, `POST /layer3/resync` (L3-M04 StatusResultV1, store\_health). Layer 4: `GET /api/knowledge/v1/capabilities`, `POST /api/knowledge/v1/query` (KnowledgeQueryV1 → GovernedKnowledgeResponseV1).
- Frontend cũ `frontend/management-web-app` (React 19.3, Ant Design 6.6, TanStack Query 5, React Router 7, Zod 4), `docs/runbooks/management-user-guide.md`, `docs/architecture/system-overview.md`.
- Tài liệu khóa luận: mục "Layer 5 — Management & Monitoring Web App (Control Plane)" (bảng 7 module), mục V "Layer 5 trong use case", Phụ lục F (giao diện quản trị Layer 1), Layer 3 mục 3 và 11 (L5 chỉ nhận status/resync).

**Hiện trạng hệ thống mà UI phải phản ánh đúng:**

| Layer | Trạng thái trong code | Hệ quả cho UI |
| --- | --- | --- |
| L1 | M01–M03 chạy; MongoDB Atlas và Google Drive AVAILABLE, các connector khác BETA/NOT\_IMPLEMENTED (chỉ VIEW) | Nút "Tạo nguồn" chỉ hiện khi `allowed_actions` có `CREATE_SOURCE` |
| L2 | M01–M08 chạy end-to-end; M05 cohort ≥ 2 nguồn, M06/M07/M08 là cổng MANUAL | Cần màn điều phối 4 cổng + tiến độ trực tiếp |
| L3 | M01–M04 có code; checkpoint CP02–CP06 còn BLOCKED | Chỉ hiển thị trạng thái đồng bộ, không đọc DB L3 |
| L4 | `/api/knowledge/v1` có; CP02–CP04 real lane PASS, REST còn PENDING | Bảng điều khiển truy vấn có kiểm soát, hiển thị evidence/citation |
| L5 | Gateway có header `X-Organization-ID`, `X-Principal-ID`, `X-Roles`; chưa có OIDC | UI giữ ngữ cảnh org/role ở topbar |

**Nguyên tắc thiết kế (ràng buộc từ kiến trúc):** UI là Control Plane — không hiển thị credential, raw record, nội dung file hay vector; mọi số liệu lấy từ projection của gateway; trạng thái `NOT_CONFIGURED` nghĩa là "tiến trình hiện tại chưa cấu hình", không phải "thiếu code"; mọi thao tác ghi đều có lý do, xác nhận và correlation ID.

## 2. Danh sách màn hình

Navigation chia theo module của khóa luận; L5-M01 (Gateway) không có màn riêng mà thể hiện qua App Shell (ngữ cảnh org/role, correlation ID, trạng thái hệ thống). Cột API: **Có** = endpoint đã có đủ dữ liệu; **Một phần** = hiển thị được, phần còn lại để trạng thái "chưa kết nối"; **Cần bổ sung** = phải thêm route gateway.

| Mã | Màn hình | Route mới | API nguồn chính | API |
| --- | --- | --- | --- | --- |
| P00 | Design System (nền tảng, không phải trang) | — | — | — |
| G-01 | App Shell, Command Palette, Notification Center | (khung) | `/health`, `/layer2/capabilities`, `/layer3/status`, `/api/knowledge/v1/capabilities` | Có |
| G-02 | Command Center (Tổng quan hệ thống) | `/` | `/dashboard`, `/layer2/overview`, `/layer2/capabilities`, `/layer3/status`, `/health` | Có |
| G-03 | Thiết lập & Thông tin hệ thống | `/settings` | `/health` (application, migration) | Có |
| M02-01 | Connector Catalog (+ drawer chi tiết) | `/sources/connectors` | `/connectors`, `/connectors/{key}` | Có |
| M02-02 | Nguồn dữ liệu | `/sources` | `/sources` | Có |
| M02-03 | Wizard tạo nguồn | `/sources/new` | `POST /sources` | Có |
| M02-04 | Chi tiết nguồn (tabs) | `/sources/:sourceId` | `/sources/{id}`, `/sources/{id}/manifests`, `/manifests/{id}/handoff`, `POST /sources/{id}/actions/{validate\|discover}` | Có |
| M02-05 | Validation & Discovery Runs | `/sources/runs` | `/runs`, `/runs/{id}`, cancel, retry | Có |
| M02-06 | Asset Explorer (data model) | `/sources/assets` | `/assets`, `/assets/{id}` | Có |
| M02-07 | Duyệt phạm vi & Publish manifest | `/sources/approvals` | `/candidates`, review asset, approve/reject/request-changes/publish | Có |
| M03-01 | Pipeline Overview | `/pipeline` | `/layer2/overview`, `/layer2/capabilities` | Có |
| M03-02 | Processing Runs | `/pipeline/runs` | `/layer2/runs` | Có |
| M03-03 | Chi tiết Run (DAG, steps, outputs) | `/pipeline/runs/:runId` | `/layer2/runs/{id}`, `/steps`, `/assets`, `/outputs`, `/normalized-summary`, actions, DELETE | Có |
| M03-04 | Điều phối cổng M05→M08 (Stage Gates) | `/pipeline/stages` | readiness/progress/start của entity-resolution, semantic-enrichment, chunking-embedding (+ build-index), quality-review | Có |
| M03-05 | Sức khỏe hệ thống & Worker | `/monitoring/health` | `/health`, `/layer2/capabilities`, `/layer2/platform-health`, `/layer3/status`, L4 capabilities | Có |
| M03-06 | Cảnh báo & Lỗi | `/monitoring/alerts` | tổng hợp từ runs/steps/progress/status | Một phần |
| M03-07 | Entity Explorer (kết quả M05) | `/outputs/entities` | `/entity-resolution/explorer/summary`, `/entities` | Có |
| M03-08 | Hồ sơ 360 (thực thể / tài liệu) | `/outputs/entities/:id`, `/outputs/documents/:assetId` | explorer entity, `semantic-enrichment/profiles/*` | Có |
| M03-09 | Kết quả ngữ nghĩa (M06) | `/outputs/semantics` | `semantic-enrichment/summary`, `/artifacts` | Có |
| M03-10 | Chunks & Chỉ mục tìm kiếm (M07) | `/outputs/chunks` | `chunking-embedding/summary`, `/documents`, `/chunk-sets/{id}`, `/chunks/{id}`, `/search` | Có |
| M05-01 | Quality Dashboard | `/quality` | `quality-review/reports`, `/readiness` (bundle) | Có |
| M05-02 | Báo cáo chất lượng chi tiết | `/quality/reports/:reportId` | `/reports/{id}`, `/reports/{id}/documents/{asset}` | Có |
| M05-03 | Review Workspace (2 hàng đợi) | `/quality/review` | M05 `explorer/reviews` + decision; M08 `review-items` + decision | Có |
| M04-01 | Data Catalog (manifest đã phát hành) | `/catalog` | `quality-review/reports` (manifest\_id), `/manifests/{id}` | Một phần |
| M04-02 | Chi tiết Manifest | `/catalog/manifests/:manifestId` | `quality-review/manifests/{id}` | Có |
| M04-03 | Lineage Explorer | `/catalog/lineage` | L3-M04 `LineageReadRequestV1` (chưa có route) | Cần bổ sung |
| M04-04 | Đồng bộ lưu trữ (Layer 3) | `/catalog/storage` | `/layer3/status`, `POST /layer3/resync` | Có |
| M04-05 | Knowledge Query Console (Layer 4) | `/catalog/query` | `/api/knowledge/v1/capabilities`, `POST /api/knowledge/v1/query` | Có |
| M06-01 | Policy Center | `/governance/policies` | M04/M05 policies, M06 bindings, M07 policy, M08 bundle (đã có); access policy L4-M08 (chưa có) | Một phần |
| M07-01 | Audit & Activity Explorer | `/audit` | `/audit` (Layer 1); L2 decisions qua review items | Một phần |

Nhóm navigation trên sidebar: **Tổng quan** (G-02) · **Nguồn & Connector** (M02) · **Pipeline** (M03-01…M03-04) · **Kết quả xử lý** (M03-07…M03-10) · **Chất lượng & Review** (M05) · **Catalog & Truy xuất** (M04) · **Giám sát** (M03-05, M03-06) · **Quản trị** (M06, M07, G-03).

## 3. UI cũ: giữ / gộp / bỏ

Bỏ 7 route debug/legacy, gộp các trang trùng chức năng; không tái sử dụng layout cũ, chỉ giữ lớp API client và model (Zod schema, type) làm nền.

| Route cũ | Quyết định | Lý do (đối chiếu code) | Thay bằng |
| --- | --- | --- | --- |
| `/layer2/semantics`, `/layer2/chunks` (SemanticChunkPage) | **Bỏ** | `semantic_artifacts()` và `chunk_artifacts()` trong `layer2_runtime.py` luôn trả `[]` | M03-09, M03-10 |
| `/layer2/reviews`, `/layer2/reviews/:taskId` (v2 lease/claim) | **Bỏ** | User guide ghi "earlier generic views over the v2 quality backend"; luồng khóa luận dùng `quality-review/review-items` | M05-03 |
| `/layer2/publication` | **Bỏ** | Đọc catalog `w4_*` của cổng V3 — system-overview ghi "V3 push port stays unused (legacy)" | M04-01, M04-02 |
| `/layer2/normalization` (JSON editor policy M04) | **Bỏ khỏi nav** | Công cụ nhập JSON thô để debug; mapping thật là checksum-pinned | Tab chỉ đọc trong M06-01 |
| `/layer2/m04-outputs` (bảng giá trị chuẩn hóa từng record) | **Bỏ trang riêng** | Dữ liệu trung gian; chỉ cần thống kê trạng thái field | Drawer "Tóm tắt chuẩn hóa" trong M03-03 (`normalized-summary`) |
| `/layer2/platform-health` (backup, restore drill, reconciliation `w4_*`) | **Gộp, bỏ phần V3** | Readiness, mã hóa, worker vẫn có giá trị; backup/restore/catalog thuộc cổng V3 legacy | M03-05 |
| `/dashboard` + `/layer2` | **Gộp** | Hai trang tổng quan tách L1/L2 | G-02 (toàn hệ thống) + M03-01 (pipeline) |
| `/layer2/entity-resolution` + phần start/progress của `/layer2/m06`, `/m07`, `/m08` | **Gộp** | 4 trang mỗi trang vừa "chạy" vừa "xem kết quả" | M03-04 (chỉ điều phối + tiến độ) |
| `/layer2/entities`, `/layer2/entities/:id` + hồ sơ M06 | **Gộp** | Entity detail (M05) và Profile (M06) cùng một đối tượng | M03-07, M03-08 |
| Phần review trong `/layer2/entities` và `/layer2/m08` | **Gộp** | Hai hàng đợi duyệt nằm rải rác | M05-03 |
| `/connectors`, `/connectors/:key` | **Giữ, làm lại** | Detail chuyển thành drawer | M02-01 |
| `/sources`, `/sources/new`, `/sources/:id` | **Giữ, làm lại** | Bắt buộc theo Phụ lục F | M02-02…M02-04 |
| `/assets`, `/operations/runs`, `/approvals` (+ detail) | **Giữ, làm lại** | Bắt buộc theo Phụ lục F | M02-05…M02-07 |
| `/layer2/runs`, `/layer2/runs/:id` | **Giữ, làm lại** | Lõi của L5-M03 | M03-02, M03-03 |
| `/layer2/m06`, `/m07`, `/m08` (phần kết quả) | **Giữ, làm lại** | Kết quả cuối của pipeline, cần cho demo | M03-09, M03-10, M05-01, M05-02, M04-02 |
| `/audit` | **Giữ, mở rộng** | Thêm correlation trace | M07-01 |

Redirect: giữ các route cũ dạng `<Navigate>` sang route mới trong 1 phiên bản để link trong evidence/ảnh chụp cũ không chết.

## 4. Quyết định thiết kế và Prompt P00 — Design System

Bạn đã chọn: Light mặc định + Dark, primary Indigo #4F46E5, Inter + JetBrains Mono, tiếng Việt giữ thuật ngữ EN. Các quyết định còn lại dưới đây là đề xuất của mình; báo lại nếu muốn đổi.

| Hạng mục | Chốt | Ghi chú |
| --- | --- | --- |
| Theme | Light mặc định, có Dark | Bạn chọn |
| Primary | Indigo #4F46E5 (hover #4338CA) | Bạn chọn |
| Font | Inter / JetBrains Mono | Bạn chọn |
| Ngôn ngữ | Tiếng Việt + thuật ngữ EN | Bạn chọn |
| Màu nhận diện Layer | L1 #0284C7 · L2 #4F46E5 · L3 #9333EA · L4 #DB2777 · L5 #475569 | Đề xuất; chỉ dùng cho vạch 3px, icon tile |
| Màu "cần người duyệt" | Teal #0F766E | Đề xuất; tách khỏi warning để REVIEW\_REQUIRED không bị hiểu là lỗi |
| Mật độ | Compact mặc định (hàng 36px), có Comfortable (44px) | Đề xuất; theo Cloudscape density settings |
| Thư viện nền | Giữ Ant Design 6 + theme token | Đề xuất; đã có test, a11y |
| Biểu đồ | Recharts | Bạn chọn; thêm 1 dependency |
| Đồ thị DAG/lineage | @xyflow/react + elkjs | Bạn chọn; thêm 2 dependency |
| Icon | Lucide qua @iconify/react (đã có) | Không thêm dependency |
| Màn hình thiết kế chuẩn | 1440 × 900, hỗ trợ tới 1280 và 1024 | Mobile chỉ cần đọc được |

**Cách dùng:** dán P00 vào Claude Design trước tiên, trong cùng một project; các prompt sau đều mở đầu bằng "Dùng design system P00". Nếu mở cuộc trò chuyện mới, dán lại P00 trước.

```text
P00 — DESIGN SYSTEM: "Data Platform Control Plane"

Bối cảnh sản phẩm
Bạn thiết kế design system và bộ component cho web console quản trị của một nền tảng dữ liệu doanh nghiệp 5 lớp (khóa luận tốt nghiệp). Layer 1 Integration (đăng ký nguồn MongoDB Atlas, Google Drive; validate, discover, duyệt phạm vi, publish manifest). Layer 2 Processing (8 module M01–M08: orchestrator, ingestion, trích xuất tài liệu, chuẩn hóa, entity resolution, làm giàu ngữ nghĩa, chunking/embedding, quality gate + manifest). Layer 3 Storage (curated, vector, knowledge graph, metadata/lineage). Layer 4 Knowledge Access (truy vấn có kiểm soát, evidence, citation). Layer 5 là Control Plane: cấu hình, quan sát, vận hành, review, audit — KHÔNG hiển thị credential, raw record, nội dung file hay vector.
Người dùng: Platform Admin, Data Engineer, Data Steward, Domain Reviewer, Security Administrator — chuyên gia IT, dùng nhiều giờ/ngày. Tham chiếu thẩm mỹ: AWS Cloudscape (mật độ thông tin, status indicator), Supabase dashboard (sạch, hiện đại), OpenMetadata (lineage, asset detail dạng tab), Airflow 3 / Dagster (run grid, DAG), Linear/Vercel (typography, khoảng trắng). Phong cách: phẳng, chính xác, nhiều dữ liệu nhưng không rối; shadow chỉ dùng cho lớp phủ (dropdown, drawer, modal); card dùng border 1px, không shadow.

Ngôn ngữ giao diện
Tiếng Việt, viết hoa đầu câu (sentence case). Giữ nguyên thuật ngữ: Run, Step, Manifest, Asset, Source, Connector, Chunk, Embedding, Lineage, Gate, Review, Policy, Checksum, Snapshot, Replay. Mã trạng thái và mã lỗi (SUCCEEDED, L2-M05-MULTI-SOURCE-REQUIRED) hiển thị nguyên văn bằng font mono, kèm nhãn tiếng Việt. Ngày giờ: dd/MM/yyyy HH:mm:ss (GMT+7) và thời gian tương đối "3 phút trước" (tooltip hiện tuyệt đối). Số: kiểu vi-VN "57.360", phần trăm "80,0%". Điểm basis point (bp) hiển thị % (8000 bp = 80,00%).

1. Màu — Light
- Primary indigo: 50 #EEF2FF, 100 #E0E7FF, 200 #C7D2FE, 300 #A5B4FC, 400 #818CF8, 500 #6366F1, 600 #4F46E5 (primary), 700 #4338CA (hover/pressed), 800 #3730A3, 900 #312E81.
- Nền: canvas #F7F8FA, surface #FFFFFF, surface-subtle #F1F3F6, surface-hover #F5F6F9, selected-row #EEF2FF.
- Viền: border #E3E6EB, border-strong #CDD2DA, focus ring 2px #A5B4FC + offset 1px.
- Chữ: primary #0F172A, secondary #475569, tertiary #64748B, disabled #94A3B8, on-primary #FFFFFF, link #4F46E5.
- Trạng thái (foreground / background / border): success #12805C / #E7F6EF / #A7DDC4; running #4F46E5 / #EEF2FF / #C7D2FE; warning #B45309 / #FEF3E2 / #F7CE8B; danger #C8323D / #FDECEE / #F3B4BA; review #0F766E / #E6F4F2 / #99D3CB; neutral #64748B / #F1F5F9 / #D5DBE3.
- Màu Layer (chỉ dùng cho vạch trái 3px, icon tile 24px, đường nối trong sơ đồ): L1 #0284C7, L2 #4F46E5, L3 #9333EA, L4 #DB2777, L5 #475569.
- Data viz categorical (theo thứ tự): #4F46E5, #0EA5E9, #14B8A6, #F59E0B, #EC4899, #8B5CF6, #84CC16, #64748B. Sequential (heatmap): #EEF2FF → #C7D2FE → #818CF8 → #4F46E5 → #312E81. Diverging cho điểm chất lượng: #C8323D (<80%) → #F1F5F9 → #12805C (≥95%), vạch ngưỡng tại 80% và 95%.

2. Màu — Dark (bản đối xứng, cùng tên token)
canvas #0B0D12, surface #12151C, surface-raised #181C25, surface-hover #1E2330, border #262B36, border-strong #343B49, text primary #E6E8EE, secondary #A1A8B8, tertiary #7D8597; primary button #6366F1, link/active #818CF8; status foreground sáng hơn 1 bậc (success #34D399, warning #FBBF24, danger #F87171, review #2DD4BF, running #A5B4FC), background = foreground ở 14% opacity.

3. Typography (Inter cho UI, JetBrains Mono cho ID/checksum/mã/log; mọi con số dùng tabular-nums)
Display 28/36 600 · H1 (tiêu đề trang) 22/30 600 · H2 (tiêu đề section/card) 16/24 600 · H3 14/20 600 · Body 14/20 400 · Body-sm 13/18 400 · Caption 12/16 500 · Overline 11/16 600 viết hoa, letter-spacing 0.06em, màu tertiary · KPI 28/32 600 tabular · Mono 12.5/18 400.

4. Khoảng cách, lưới, bo góc
Bước 4px: 4, 8, 12, 16, 20, 24, 32, 40, 48. Sidebar 248px (thu gọn 64px). Topbar 56px. Page padding 24px (compact 16px). Content max-width 1600px, lưới 12 cột, gutter 16px. Bo góc: input/button 6px, card 10px, modal/drawer 12px, chip/badge 999px. Shadow lớp phủ: 0 8px 24px rgba(15,23,42,0.12), 0 2px 6px rgba(15,23,42,0.06). Chiều cao: button 32px (sm 28px), input 32px, hàng bảng 36px compact / 44px comfortable, header bảng 36px sticky nền surface-subtle.

5. Component cần vẽ (mỗi cái đủ trạng thái default/hover/focus/disabled/loading, Light và Dark)
- StatusBadge: chấm 6px + nhãn tiếng Việt + (tuỳ chọn) mã gốc mono khi hover. 6 biến thể theo bảng ánh xạ ở mục 6. Biến thể running có chấm nhấp nháy 1.6s. NOT_CONFIGURED dùng viền đứt nét (nghĩa: chưa cấu hình, không phải lỗi).
- ModuleChip: "L2-M05 · Entity Resolution", vạch trái 3px màu Layer, nền surface-subtle.
- IdChip: mono, rút gọn giữa "3f2a9c1e…8b90", nút copy hiện khi hover, tooltip giá trị đầy đủ; ChecksumChip: "sha256 · 9f4c1a2b" + copy.
- KPI Tile: overline nhãn, số KPI, dòng phụ (đơn vị, so sánh), sparkline 64×24 tuỳ chọn, viền trên 2px theo màu trạng thái khi có cảnh báo; click được (cursor pointer, hover surface-hover).
- Tiến độ (bắt buộc, dùng cho mọi tác vụ lâu):
  a) LinearProgress: thanh 6px, % bên phải, dòng dưới "Pha: Đọc kết quả M06 · 214/360 đơn vị · đã chạy 02:41 · còn ~01:10 · 1.240 record/phút".
  b) SegmentedProgress: thanh xếp chồng thành công/đang chạy/xếp hàng/lỗi + chú giải số lượng.
  c) PhaseStepper ngang: các pha đã xong (check), đang chạy (spinner), chưa tới (xám).
  d) LiveIndicator: "Trực tiếp · cập nhật 3 giây trước" chấm xanh nhấp nháy; khi tạm dừng polling: "Đã dừng cập nhật" xám + nút làm mới.
  e) Skeleton cho bảng (5 hàng), card KPI, biểu đồ; spinner chỉ dùng trong nút.
- DataTable: header sticky, sắp xếp, chọn cột, chọn nhiều hàng + thanh bulk action, hành động hàng hiện khi hover, phân trang cursor ("Tải thêm") hoặc số trang, hàng trống có empty state.
- FilterBar: ô tìm (phím tắt /), chip bộ lọc (facet có đếm số), nút xóa lọc, segmented control.
- Drawer phải 560px / 720px / 960px, header có tiêu đề + IdChip + nút đóng; SplitView danh sách–chi tiết.
- Tabs (gạch chân 2px primary), Breadcrumb, Segmented control, Tooltip, Popover.
- ConfirmDialog cho lệnh ghi: tóm tắt tác động, ô "Lý do" bắt buộc (≥ 10 ký tự), lệnh xóa/không đảo ngược yêu cầu gõ lại mã để xác nhận, nút danger.
- Toast: thành công/lỗi/đã gửi lệnh ("Đã gửi lệnh · mã tương quan 7c1e…") tự ẩn 6s.
- EmptyState (icon 40px, tiêu đề, 1 câu, 1 nút chính); ErrorState (mã lỗi mono, thông điệp tiếng Việt, correlation ID copy được, nút Thử lại); NotConfiguredState (viền đứt, icon ổ cắm, "Chưa cấu hình trong tiến trình hiện tại" + hành động cần làm); ForbiddenState (thiếu role, nêu role cần có).
- Biểu đồ mẫu: donut, stacked bar ngang, bar dọc, line/area theo thời gian, heatmap ô vuông 16px, sparkline, bullet chart có vạch ngưỡng. Trục và lưới mảnh #E3E6EB, tooltip nền surface có shadow lớp phủ.
- Node đồ thị (DAG/lineage): card 200×56, vạch trái màu Layer, tiêu đề + StatusBadge nhỏ + dòng phụ mono; cạnh 1.5px xám, cạnh lỗi đỏ nét đứt, cạnh đang chạy có animation dash.
- CodeViewer read-only (mono, số dòng, thu gọn, copy) cho JSON projection.

6. Bảng ánh xạ trạng thái → biến thể (dùng thống nhất mọi màn)
- success: SUCCEEDED, AVAILABLE, UP, PASS, VERIFIED, ACTIVE, CURRENT, ELIGIBLE, APPROVED, COMPLETE, healthy, APPLIED, ANSWERED.
- running: RUNNING, DISPATCHED, READY (bước sẵn sàng chạy), BUILDING, ACCEPTED (lệnh), IN_PROGRESS.
- neutral-pending (chấm rỗng): QUEUED, PLANNED, PENDING, WAITING_FOR_START, NOT_STARTED.
- warning: RETRY_WAIT, PARTIAL, DEGRADED, BETA, WAITING_FOR_*, NOT_MIGRATED, WARN, PAUSED, EXPIRED, STALE, degraded.
- danger: FAILED, DOWN, FAIL, ERROR, QUARANTINED, BLOCKED, REJECTED (khi là kết quả lỗi), BROKEN, REVOKED, unhealthy, DENIED.
- review: REVIEW_REQUIRED, NEEDS_REVIEW, PENDING_APPROVAL, OPEN, MODEL_ONLY, CONFLICT.
- neutral: NOT_CONFIGURED (viền đứt), DISABLED, NOT_IMPLEMENTED, NOT_RUN, SKIPPED, CANCELLED, OUT_OF_SCOPE, NOT_APPLICABLE, ARCHIVED, SUPERSEDED, DRAFT.

7. Chuyển động và trạng thái tải
Hover 120ms ease-out; drawer/modal 200ms; số KPI đếm lên 400ms khi đổi; tôn trọng prefers-reduced-motion. Chờ > 300ms hiện skeleton; lệnh trả 202 hiện toast "Đã gửi lệnh" rồi chuyển sang tiến độ trực tiếp; không bao giờ để màn trắng hoặc chỉ spinner không chữ.

8. A11y
Tương phản chữ ≥ 4.5:1; trạng thái không chỉ dựa vào màu (luôn có nhãn + hình dạng chấm); focus ring rõ; vùng live-region cho tiến độ.

Sản phẩm cần tạo: một trang "Design System" gồm bảng màu Light/Dark, thang chữ, spacing, toàn bộ component ở trên với dữ liệu mẫu của hệ thống (ví dụ Run 3f2a9c1e…8b90, module L2-M06, mã lỗi L2-M07-SEMANTICS-INCOMPLETE). Xuất token dưới dạng CSS variables (--color-*, --space-*, --radius-*, --font-*) để lập trình viên dùng lại.
```

## 5. Prompt: Shell và màn toàn cục

Ba prompt này dựng khung chung; làm G-01 ngay sau P00 và trước mọi màn khác vì mọi trang nằm trong shell này. Số liệu mẫu trong prompt lấy từ lần chạy thật ngày 20/11/2026 (MongoDB 10 collection / 57.360 record; Google Drive 120 PDF).

### G-01 · App Shell, Command Palette, Notification Center

```text
Dùng design system P00. Thiết kế KHUNG ỨNG DỤNG (app shell) cho console "Data Platform · Control Plane", 1440×900, Light và Dark, có 3 trạng thái: sidebar mở rộng, sidebar thu gọn, màn 1024px (sidebar thành drawer).

1) Sidebar trái 248px, nền surface, viền phải 1px border.
- Đầu: logo vuông 28px nền indigo-600 (biểu tượng 3 lớp xếp chồng), chữ "Data Platform" 14/600 và dòng phụ "Control Plane" 12 tertiary. Bên dưới: pill chọn tổ chức "thesis-org" (icon building, chevron).
- Nhóm menu (overline 11px, khoảng cách nhóm 16px), mỗi mục cao 32px, icon Lucide 16px, mục đang chọn nền indigo-50, chữ indigo-700, vạch trái 2px indigo-600:
  TỔNG QUAN: Tổng quan hệ thống.
  NGUỒN & CONNECTOR (L5-M02): Nguồn dữ liệu · Connector · Asset · Duyệt & Publish [badge số chờ duyệt] · Validation & Discovery.
  PIPELINE (L5-M03): Tổng quan pipeline · Processing Runs · Điều phối giai đoạn [badge "2 đang chạy" màu running].
  KẾT QUẢ XỬ LÝ: Thực thể (M05) · Ngữ nghĩa (M06) · Chunks & Tìm kiếm (M07).
  CHẤT LƯỢNG & REVIEW (L5-M05): Quality Dashboard · Review Workspace [badge teal 773].
  CATALOG & TRUY XUẤT (L5-M04): Data Catalog · Lineage · Đồng bộ Layer 3 · Knowledge Query.
  GIÁM SÁT: Sức khỏe hệ thống · Cảnh báo & Lỗi [badge đỏ 3].
  QUẢN TRỊ: Policy Center (L5-M06) · Audit & Activity (L5-M07) · Thiết lập.
- Chân sidebar: badge môi trường "development" (warning nhạt), dòng mono "v0.1.0 · aaefcdb", nút thu gọn (chevrons-left).
- Bản thu gọn 64px: chỉ icon, tooltip tên mục bên phải, badge thành chấm 6px.

2) Topbar 56px, nền surface, viền dưới 1px.
- Trái: breadcrumb (ví dụ "Pipeline / Processing Runs / 3f2a9c1e…8b90").
- Giữa: ô tìm kiếm rộng 420px "Tìm trang, run, manifest, correlation ID…" + phím tắt ⌘K.
- Phải: (a) pill "Trạng thái hệ thống" có chấm màu tổng hợp: "Ổn định" (healthy) / "Suy giảm" (degraded) / "Sự cố" (unhealthy); (b) chuông thông báo có số đỏ; (c) nút Light/Dark; (d) avatar "OP" + tên "operator" + chip role "PLATFORM_ADMIN".
- Popover của pill trạng thái (360px): tiêu đề "Quan sát lúc 10:32:05", danh sách có icon + StatusBadge + thời gian phản hồi: API (healthy), PostgreSQL vận hành (up · 42 ms), Migration (compatible · 18 ms), Broker Redis (up · 9 ms), Layer 2 — 7/8 module sẵn sàng, Layer 3 — DEGRADED (L3-M01 UP, L3-M02 UP, L3-M03 NOT_CONFIGURED), Layer 4 — 4/5 năng lực AVAILABLE. Ghi chú nhỏ: "Health API không kiểm tra worker (worker_execution_checked = false)". Link "Mở trang Sức khỏe hệ thống".

3) Mẫu header trang (áp dụng cho mọi trang): overline mã module (ví dụ "L5-M03 · PIPELINE OPERATIONS"), H1, 1 câu mô tả secondary, bên phải nút hành động (tối đa 1 primary + 2 secondary), dòng meta dưới: LiveIndicator "Trực tiếp · cập nhật 3 giây trước" + nút làm mới.

4) Command Palette (modal 640px, giữa trên, overlay mờ): ô nhập lớn; nhóm kết quả "Trang", "Hành động" (Tạo nguồn mới, Bắt đầu Entity Resolution, Chạy M08 cho run…, Mở Review Workspace), "Đi tới theo ID" (khi dán UUID: gợi ý "Mở Run 3f2a…", "Mở Manifest…", "Tra correlation ID trong Audit"). Mỗi dòng có icon, tên, mô tả nhỏ, phím tắt bên phải; chân modal hướng dẫn ↑↓ Enter Esc.

5) Notification Center (drawer phải 400px từ chuông): tabs "Tất cả · Cần xử lý · Hệ thống"; nhóm "Hôm nay / Trước đó"; mỗi thông báo: icon trạng thái, tiêu đề đậm, 1 dòng chi tiết, thời gian tương đối, link. Ví dụ: "Run thất bại — Google Drive (120 PDF)" danger; "Entity Resolution hoàn tất — 2 nguồn, 100%" success; "332 kết quả M06 chờ duyệt" review; "Layer 3: integrity_failures = 2" danger; "Gemini còn 37/200 lượt gọi hôm nay" warning. Nút "Đánh dấu đã đọc tất cả". Ghi chú chân: "Thông báo được tổng hợp từ trạng thái hệ thống mỗi 10 giây".

Hãy vẽ vùng nội dung bằng một trang mẫu trống có header trang để thấy tỉ lệ.
```

### G-02 · Command Center (Tổng quan hệ thống)

```text
Dùng design system P00 và shell G-01. Thiết kế trang "Tổng quan hệ thống" (route /), 1440×900, cuộn dọc được. Mục tiêu: trong 5 giây người vận hành biết (1) dữ liệu đang ở đâu trong 5 lớp, (2) có gì hỏng, (3) việc gì đang chờ con người.

Header: overline "L5 · CONTROL PLANE", H1 "Tổng quan hệ thống", mô tả "Trạng thái hợp nhất của Layer 1–4 do Control Plane quan sát". Phải: nút secondary "Mở điều phối giai đoạn", primary "Tạo nguồn". LiveIndicator "cập nhật mỗi 5 giây".

Hàng 1 — "Bản đồ luồng dữ liệu" (card full width, cao 168px): 6 node nối bằng mũi tên ngang, mỗi node là card 200×120 có vạch trái màu Layer:
  [L1 Nguồn] 2 nguồn · 2 ACTIVE · connector khả dụng 2/15
  [L1 Manifest] 2 manifest đã publish · 0 chờ duyệt
  [L2 Xử lý] 2 run hiện hành · 1 đang chạy · 0 lỗi
  [L2 Quality gate] MongoDB PASS · Drive REVIEW_REQUIRED
  [L3 Lưu trữ] DEGRADED · store 2/3 UP · lag 4,2 s
  [L4 Truy xuất] 4/5 năng lực AVAILABLE
  Mũi tên giữa node có animation dash khi có việc đang chạy; node có lỗi viền danger. Click node → mở trang tương ứng. Góc phải card: chú giải "Nét liền = dữ liệu · nét đứt = lệnh quản trị".

Hàng 2 — 6 KPI tile bằng nhau:
  Nguồn dữ liệu 2 (ACTIVE 2 · DRAFT 0) | Asset đủ điều kiện 130/134 (ELIGIBLE / tổng) | Chờ phê duyệt phạm vi 0 | Run Layer 2: 1 đang chạy · 0 lỗi (sparkline trạng thái) | Chờ người duyệt 773 (M05 441 · M08 332, viền trên teal) | Độ trễ L3 publish→current 4,2 s.

Hàng 3 — trái 8 cột "Cần chú ý" (danh sách ưu tiên, mỗi dòng 56px: icon mức độ, tiêu đề, mô tả 1 dòng, mã lỗi mono, nút hành động bên phải):
  - danger "Run Google Drive kết thúc do lỗi" · L2-M03-DEADLINE-EXCEEDED · [Xem run]
  - warning "Có 3 asset được cách ly an toàn" · QUARANTINED_ASSET · [Xem]
  - review "332 kết quả M06 cần duyệt trước khi manifest COMPLETE" · [Mở Review]
  - neutral "L3-M03 Knowledge Graph chưa cấu hình" · NOT_CONFIGURED · [Chi tiết]
  - warning "M07 dense profile chưa sẵn sàng (thiếu model BAAI/bge-m3)" · [Hướng dẫn]
  Nếu trống: empty state "Không có việc cần xử lý" icon check.
  Phải 4 cột "Sức khỏe nền tảng": 3 dòng kiểm tra từ Health API (PostgreSQL, Migration, Broker) có StatusBadge + ms; lưới 8 ô nhỏ M01…M08 (ô xanh = worker_ready, xám viền đứt = NOT_CONFIGURED); 3 ô L3-M01/M02/M03; 5 ô L4 (CURATED, VECTOR, GRAPH, LINEAGE, POLICY). Link "Chi tiết sức khỏe".

Hàng 4 — trái 7 cột "Kết quả đầu ra (run thành công hiện hành)": 5 số nằm ngang có icon: Asset đã xử lý 130 · Output chuẩn hóa 130 · Output thực thể 130 · Chờ review 0 · Cách ly 0; bên dưới biểu đồ stacked bar ngang "Tiến độ theo module" cho M02, M03, M04, M05 (succeeded/total). Phải 5 cột "Hoạt động gần đây": timeline 10 mục (giờ, hành động như SOURCE_CREATED / MANIFEST_PUBLISHED, tài nguyên IdChip, kết quả, correlation ID), link "Mở Audit".

Trạng thái cần vẽ thêm: (a) tải lần đầu: skeleton mọi card; (b) Layer 2 runtime tắt (503 LAYER2_RUNTIME_UNAVAILABLE): node L2 và các card L2 hiện NotConfiguredState; (c) mất kết nối API: banner danger đầu trang "Không kết nối được Management API — đang thử lại (lần 2/3)" + correlation ID.
```

### G-03 · Thiết lập & Thông tin hệ thống

```text
Dùng design system P00 và shell G-01. Thiết kế trang "Thiết lập" (route /settings). Bố cục 2 cột: trái menu dọc 220px (Giao diện · Ngữ cảnh phiên · Cập nhật dữ liệu · Thông tin hệ thống · Phím tắt), phải nội dung tối đa 760px, mỗi nhóm là card có tiêu đề + mô tả.

- Giao diện: 3 tile chọn theme (Sáng / Tối / Theo hệ điều hành) có hình thu nhỏ; segmented "Mật độ: Gọn (36px) / Thoáng (44px)"; ngôn ngữ cố định "Tiếng Việt" (disabled, ghi chú).
- Ngữ cảnh phiên: Alert warning "Môi trường development: danh tính được gửi bằng header X-Organization-ID, X-Principal-ID, X-Roles; chưa có OIDC". Trường chỉ đọc/chỉnh được: Organization ID "thesis-org", Principal "operator", Roles dạng tag (PLATFORM_ADMIN, OPERATOR, DATA_STEWARD, REVIEWER, AUDITOR) có checkbox; bảng nhỏ "Quyền cần cho từng lệnh" (Resync Layer 3 → OPERATOR; Xem trạng thái Layer 3 → OPERATOR/AUDITOR/DATA_STEWARD; Duyệt asset, publish → DATA_STEWARD; Quyết định review M08 → REVIEWER).
- Cập nhật dữ liệu: 3 select "Trang đang chạy: 5 giây", "Tiến độ giai đoạn: 3 giây", "Trang tĩnh: 30 giây"; switch "Tạm dừng khi tab bị ẩn" (bật).
- Thông tin hệ thống (từ Health API): bảng 2 cột mono: application data-platform · version 0.1.0 · source_revision aaefcdbae399… (copy) · schema 1.0 · observed_at · correlation_id; danh sách "Migration heads được hỗ trợ" dạng chip (f000_0001, l1m01_0001, l1m03_0002, l2w5_0001, l3m01_0004, l3m04_0002); 3 dòng kiểm tra phụ thuộc có StatusBadge.
- Phím tắt: bảng (⌘K mở tìm kiếm, / tập trung bộ lọc, G rồi P đi tới Pipeline, G rồi R đi tới Review, ? mở bảng phím tắt).
Nút "Lưu thiết lập" dính đáy phải khi có thay đổi chưa lưu (thanh nền surface, bóng lớp phủ).
```

## 6. Prompt: L5-M02 Source & Connector Administration

Bảy màn này hiện thực Phụ lục F của khóa luận (Source Registry Dashboard, Configuration Wizard, Source Detail, Validation/Discovery Runs, Data Model Explorer, Scope Review/Publish, Activity). Luồng chuẩn: Tạo nguồn → Validate → Discover → Duyệt candidate → Publish manifest → Layer 2 tự chạy M02/M03 + M04.

### M02-01 · Connector Catalog

```text
Dùng design system P00 và shell G-01. Trang "Connector" (route /sources/connectors), overline "L5-M02 · SOURCE & CONNECTOR". Mục tiêu: cho biết connector nào chạy được thật, connector nào chỉ để tham khảo — không để người dùng hiểu nhầm "hiển thị = dùng được".

Thanh trên: FilterBar gồm ô tìm; segmented "Tất cả 15 · Khả dụng 2 · Beta · Chưa triển khai"; chip lọc theo native_category (NOSQL_DATABASE, OBJECT_STORAGE, COLLABORATIVE_FILE_STORAGE, ENTERPRISE_DOCUMENT_STORAGE, RELATIONAL_DATABASE, CLOUD_DATA_WAREHOUSE, STREAMING_MESSAGING, SAAS_CRM, API, BI_DASHBOARD) hiển thị tiếng Việt.
Khối "Trong phạm vi khóa luận" (project_scope = THESIS_CORE) ở trên, khối "Chỉ hiển thị catalog" (CATALOG_ONLY) ở dưới, ngăn bằng tiêu đề overline.
Lưới card 4 cột, card 300×168: logo connector 32px (MongoDB, Google Drive, PostgreSQL, Amazon S3/S3-compatible, Amazon DynamoDB, Apache Cassandra, Microsoft SharePoint…), tên + nhà cung cấp, StatusBadge runtime_status (AVAILABLE xanh / BETA vàng / NOT_IMPLEMENTED xám), chip accepted_data_kinds (NOSQL → "NoSQL records", UNSTRUCTURED_FILE → "Tệp phi cấu trúc"), 3 chip native_capabilities đầu (ví dụ DATABASE, COLLECTION, VALIDATOR) + "+1", chân card: "Schema cấu hình v1.0" và nút "Tạo nguồn" chỉ hiện khi allowed_actions có CREATE_SOURCE; card không khả dụng hiển thị disabled_reason 1 dòng màu tertiary ("Catalog visibility only; connection is outside the current thesis scope.").
Click card → Drawer phải 560px "Chi tiết connector": header logo + tên + key mono "mongodb"; mục "Trạng thái" (runtime_status, adapter_available, config_schema_version); "Năng lực gốc" (toàn bộ native_capabilities dạng chip); "Loại dữ liệu chấp nhận"; "Hành động được phép" (VIEW, CREATE_SOURCE, VALIDATE, DISCOVER, PUBLISH — cái nào không có thì gạch xám); "Mô tả" documentation_summary; "Nguồn đang dùng connector này" (danh sách nhỏ link sang nguồn). Chân drawer: primary "Tạo nguồn với connector này" hoặc Alert neutral "Connector chưa có bằng chứng conformance — chỉ xem".
Trạng thái: skeleton 8 card; lỗi tải catalog.
```

### M02-02 · Nguồn dữ liệu

```text
Dùng design system P00 và shell G-01. Trang "Nguồn dữ liệu" (route /sources). Header: H1 "Nguồn dữ liệu", mô tả "Logical source đã đăng ký tại Layer 1 (L1-M01 Source Registry)", primary "Tạo nguồn".
Hàng KPI 4 ô nhỏ (cao 72px): Tổng nguồn · ACTIVE · Validation lỗi gần nhất · Đã publish manifest.
FilterBar: tìm theo source_key / tên; lọc connector, lifecycle (DRAFT, ACTIVE, DISABLED, ARCHIVED), validation_state, discovery_state (QUEUED, RUNNING, SUCCEEDED, PARTIAL, FAILED, CANCELLED, EXPIRED, NOT_RUN), owner.
Bảng (compact 36px): cột [logo connector + display_name đậm + source_key mono bên dưới] · Lifecycle (StatusBadge) · Validation (StatusBadge) · Discovery (StatusBadge) · Publication (NOT_PUBLISHED / PUBLISHED v{n}) · Technical owner · Business owner · Lần chạy gần nhất (relative time) · Cập nhật (relative) · hành động hàng khi hover: Validate, Discover (chỉ khi allowed_actions cho phép), "…" (Xem chi tiết, Copy source_id).
Dữ liệu mẫu: "Quang Huy Commerce — MongoDB Atlas" (qh-commerce-mongo, ACTIVE, validation SUCCEEDED, discovery SUCCEEDED, PUBLISHED v3); "Tài liệu chăm sóc khách hàng — Google Drive" (qh-cs-drive, ACTIVE, SUCCEEDED, SUCCEEDED, PUBLISHED v2).
Empty state khi chưa có nguồn: minh họa 3 bước "Chọn connector → Khai báo & xác thực → Validate & Discover" + primary "Tạo nguồn đầu tiên".
Ghi chú chân bảng: "Credential không bao giờ được hiển thị; chỉ có credential reference."
```

### M02-03 · Wizard tạo nguồn

```text
Dùng design system P00 và shell G-01. Trang "Tạo nguồn dữ liệu" (route /sources/new). Bố cục: stepper dọc bên trái 240px (6 bước: Chọn connector · Thông tin nhận diện · Xác thực · Phạm vi discovery · Kiểm tra lại · Hoàn tất), form giữa tối đa 640px, cột phải 320px "Tóm tắt cấu hình" dính (sticky) cập nhật theo từng bước. Thanh hành động dính đáy: "Quay lại" / "Tiếp tục" (primary).

Bước 1: 2 tile lớn chọn MongoDB Atlas hoặc Google Drive (chỉ connector có CREATE_SOURCE), connector khác nằm dưới dạng tile mờ "Chưa khả dụng".
Bước 2: "Mã nguồn" source_key (mono, gợi ý qh-commerce-mongo, kiểm tra trùng), "Tên hiển thị", "Technical owner", "Business owner" (bắt buộc; ghi chú "Thiếu business owner sẽ chặn publish manifest").
Bước 3 (MongoDB): Atlas SRV host, Database, Username, Password (ô mật khẩu, nút hiện/ẩn), Authentication database (mặc định admin). (Google Drive): vùng kéo-thả "Service Account JSON" + xem trước chỉ client_email đã che một phần. Banner info cố định: "Secret được mã hóa và lưu trong credential vault; hệ thống chỉ giữ credential_ref. Giá trị bạn nhập sẽ không hiển thị lại."
Bước 4 (MongoDB): Include collections / Exclude collections (tag input), "Kiểu MongoDB _id" select (Tự động phát hiện — khuyến nghị; ghi chú "discovery lấy mẫu tối đa 32 giá trị _id mỗi collection"). (Google Drive): Root folder IDs, Shared Drive ID, switch Recursive, Độ sâu tối đa (mặc định 20), MIME types (chip: application/pdf, DOCX, text/plain), switch Include shortcuts.
Bước 5: bảng tóm tắt toàn bộ giá trị (secret hiển thị "•••••• sẽ được lưu vào vault"), cảnh báo nếu thiếu owner.
Bước 6 (sau POST /sources thành công): icon check lớn, "Đã tạo nguồn — cấu hình v1 ở trạng thái DRAFT", thẻ "Credential receipt" (reference_id IdChip, credential_type, masked_identifier "op***@cluster0", created_at), 2 nút: primary "Chạy Validate ngay", secondary "Mở chi tiết nguồn".
Trạng thái lỗi bước 6: MANAGEMENT_CREDENTIAL_INVALID, MANAGEMENT_SOURCE_OWNER_REQUIRED, MANAGEMENT_CREDENTIAL_STORE_FAILED — hiển thị ErrorState với thông điệp tiếng Việt và nút quay về đúng bước lỗi. Trạng thái gửi: nút loading "Đang lưu credential và đăng ký nguồn…".
```

### M02-04 · Chi tiết nguồn

```text
Dùng design system P00 và shell G-01. Trang chi tiết nguồn (route /sources/:sourceId), kiểu "details page as a hub".
Header: logo connector 40px, H1 "Quang Huy Commerce — MongoDB Atlas", dòng phụ mono "qh-commerce-mongo · source_id 0193f2c1…", các badge Lifecycle ACTIVE / Validation SUCCEEDED / Discovery SUCCEEDED / Publication PUBLISHED. Nút bên phải: secondary "Validate", primary "Discover" (theo allowed_actions; khi đang có run thì disable kèm tooltip "Đang có run chạy").
Khi vừa bấm Validate/Discover: panel tiến độ nổi ngay dưới header (card có viền running): tên run "Discovery", run_id IdChip, LinearProgress theo progress, current_step, thời gian đã chạy, nút "Hủy" (cancel); khi xong chuyển thành banner success/danger có nút "Xem kết quả".

Tabs:
1) Tổng quan: lưới 2 cột — card "Nhận diện" (source_key, display_name, connector, technical/business owner, updated_at); card "Sức khỏe kết nối" (validation_state, lần validate gần nhất); card "Discovery gần nhất" (số asset theo eligibility: ELIGIBLE / NEEDS_REVIEW / OUT_OF_SCOPE bằng donut nhỏ); card "Bàn giao Layer 2" (manifest hiện hành v3, delivery_state, link sang Processing Run tương ứng).
2) Cấu hình & phiên bản: timeline dọc các configuration_versions (version, status DRAFT/VALIDATED/PUBLISHED/SUPERSEDED/REJECTED, created_at, canonical hash mono); bên phải CodeViewer JSON cấu hình đã sanitize (endpoint, scope), credential_ref hiển thị IdChip. Nút "So sánh 2 phiên bản" mở diff 2 cột.
3) Runs: bảng validation + discovery của nguồn (kind, state, progress, current_step/terminal code, created_at, completed_at, thời lượng) — cùng component với M02-05.
4) Asset: cây DATABASE → COLLECTION (MongoDB) hoặc DRIVE → ROOT → FOLDER → FILE (Drive), mỗi nút có badge eligibility; click mở drawer giống M02-06.
5) Manifest & bàn giao: bảng manifest (manifest_version, status CURRENT/SUPERSEDED, published_at, số eligible_assets, integrity_checksum ChecksumChip, adapter_pin key@version); hàng mở rộng hiển thị handoff (read_reference audience "layer2-ingestion", delivery_state, provenance run/config).
6) Hoạt động: timeline audit của nguồn (SOURCE_CREATED, CREATE_CONFIG_VERSION, VALIDATION_COMPLETED, DISCOVERY_COMPLETED, MANIFEST_PUBLISHED…) với actor, kết quả, correlation ID.
```

### M02-05 · Validation & Discovery Runs

```text
Dùng design system P00 và shell G-01. Trang "Validation & Discovery" (route /sources/runs). Mô tả: "Run của Layer 1 (L1-M03) — khác với Processing Run của Layer 2". Banner info nhỏ một lần với link sang Pipeline.
Hàng trên: SegmentedProgress tổng theo state (QUEUED, RUNNING, SUCCEEDED, PARTIAL, FAILED, CANCELLED, EXPIRED) + 3 số: đang chạy, thất bại 24h, thời lượng trung vị.
FilterBar: kind (validate / discover), state, nguồn.
Bảng: Loại (icon + "Validation"/"Discovery") · Nguồn · run_id IdChip · Trạng thái · Tiến độ (thanh mini 80px + %) · Bước hiện tại / mã kết thúc (mono) · Bắt đầu · Kết thúc · Thời lượng · hành động (Hủy nếu QUEUED/RUNNING; Thử lại nếu FAILED/PARTIAL theo allowed_actions). Hàng đang chạy có nền running nhạt và chấm nhấp nháy.
Click hàng → Drawer 560px: header "Discovery · qh-commerce-mongo", PhaseStepper (QUEUED → RUNNING → kết quả), timeline bước (step + at), correlation_id copy được, khi SUCCEEDED (discover) hiển thị "Đã tạo candidate — chờ duyệt" + nút sang M02-07; khi FAILED hiển thị mã lỗi + gợi ý hành động.
Live: polling 5 giây khi còn run chưa kết thúc; LiveIndicator trên header.
```

### M02-06 · Asset Explorer (Data Model)

```text
Dùng design system P00 và shell G-01. Trang "Asset" (route /sources/assets), mô tả "Cấu trúc kỹ thuật do discovery quan sát — không chứa bản ghi nghiệp vụ".
Bố cục SplitView: trái 360px cây phân cấp theo nguồn (MongoDB: DATABASE → COLLECTION; Google Drive: DRIVE → ROOT → FOLDER → FILE) có ô tìm và bộ lọc eligibility; phải bảng/chi tiết.
Bảng (khi chọn nút cha): Tên/identity (mono, ví dụ qh_commerce.orders hoặc gdrive://my-drive/…/CS-0412.pdf) · Kind (COLLECTION/FILE/FOLDER) · Eligibility (ELIGIBLE xanh, NEEDS_REVIEW teal, OUT_OF_SCOPE xám) · Lý do (eligibility_reason, ví dụ MONGODB_COLLECTION_HANDOFF_READY, MIME_ALLOWED_FOR_LAYER2_HANDOFF, IMAGE_REQUIRES_LAYER2_OCR_CONTRACT) · Fact origin (DECLARED / INFERRED) · Độ tin cậy (HIGH/MEDIUM) · Change (ADDED/CHANGED/REMOVED) · Quan sát lúc.
Drawer chi tiết asset 720px, tabs: "Kỹ thuật" (MongoDB: observed_schema required fields, observation_level DECLARED_VALIDATOR, document_count_estimate; Drive: mime_type, path, modified_at, size); "Provenance" (provider_identity, source_id, config_version_id, discovery_run_id, connector_key, policy_version asset-eligibility-v1); "Candidate" (candidate_id, candidate_checksum, candidate_version); "Cảnh báo" (warnings, ví dụ "Observed sample is not an absolute schema"). Nút "Mở candidate để duyệt" nếu NEEDS_REVIEW.
Phía trên bảng: 3 số tổng (ELIGIBLE / NEEDS_REVIEW / OUT_OF_SCOPE) dạng stacked bar ngang có chú giải.
```

### M02-07 · Duyệt phạm vi & Publish manifest

```text
Dùng design system P00 và shell G-01. Trang "Duyệt & Publish" (route /sources/approvals) dạng SplitView: trái 400px danh sách candidate, phải chi tiết candidate đang chọn.
Danh sách: segmented "Chờ duyệt · Đã duyệt chưa publish · Đã publish · Từ chối"; mỗi item: tên nguồn, state (PENDING_APPROVAL/READY/APPROVED/PUBLISHED/REJECTED/EXPIRED), change_type (INITIAL/NO_CHANGE/CONFIG_ONLY/NON_BREAKING/BREAKING — BREAKING tô danger), số asset, created_at.
Chi tiết candidate:
- Header: "Candidate 7d1c… · Quang Huy Commerce", badge state, change_type, publication_gate (BLOCKED_REVIEW / READY), decision_version, expected_manifest_version.
- Banner giải thích cố định: "Quyết định bên dưới áp dụng cho toàn bộ candidate. Phê duyệt cho phép publish 10 asset ELIGIBLE; 0 asset OUT_OF_SCOPE sẽ không được publish."
- Nếu publication_blockers có BUSINESS_OWNER_REQUIRED: Alert warning + link sửa owner.
- Diff: 3 số Added / Changed / Removed với màu.
- Bảng asset của candidate: identity, kind, eligibility, lý do, change_status, cột HITL: với NEEDS_REVIEW có 2 nút nhỏ "Xác nhận đủ điều kiện" / "Loại khỏi phạm vi" (mở popover nhập lý do); các dòng khác ghi "Đã phân loại".
- Thanh quyết định dính đáy: ô "Lý do quyết định" (bắt buộc), nút "Yêu cầu chỉnh sửa" (secondary, confirm: candidate kết thúc, cần discovery mới), "Từ chối" (danger), "Phê duyệt" (primary). Khi APPROVED: nút đổi thành "Publish manifest v4" (primary) với ConfirmDialog nêu rõ "Layer 2 sẽ tự động tạo Processing Run và chạy M02 → M04".
- Sau publish: card "Biên nhận publish" (receipt_id, manifest_id, manifest_version, published_at, integrity_checksum, handoff delivery_state, replayed true/false) + nút "Theo dõi Processing Run" sang M03-03.
Lỗi xung đột phiên bản (409, decision_version đã đổi): Alert "Candidate đã thay đổi bởi người khác — tải lại để xem phiên bản mới".
```

## 7. Prompt: L5-M03 Pipeline Operations & Monitoring

Mười màn này chia hai nhóm: vận hành (M03-01…M03-06) và xem kết quả xử lý (M03-07…M03-10). Quy tắc vận hành lấy từ code: M02/M03 + M04 tự chạy khi Layer 1 publish; mọi run dừng sau M04 vì node `:entities` luôn MANUAL; M05 cần cohort ≥ 2 nguồn; M06/M07/M08 mở rộng run bằng REPLAY và không tính lại bước trước; chạy lại một giai đoạn làm mất hiệu lực các giai đoạn sau.

### M03-01 · Pipeline Overview

```text
Dùng design system P00 và shell G-01. Trang "Tổng quan pipeline" (route /pipeline), overline "L5-M03 · PIPELINE OPERATIONS", mô tả "Layer 2 — 8 module xử lý từ manifest Layer 1 tới manifest chất lượng". LiveIndicator 5 giây.

Hàng 1 — Sơ đồ pipeline (card full width, cao 260px), vẽ ngang, 2 nhánh:
  M01 Orchestrator (node gốc trái) → rẽ 2 nhánh:
  Nhánh "Bản ghi (MongoDB)": M02 Ingestion → M04 Chuẩn hóa → [cổng tay] M05 Entity Resolution → [cổng tay] M06 Ngữ nghĩa → (M07 bị DISABLED cho bản ghi, vẽ node mờ gạch chéo)
  Nhánh "Tài liệu (Google Drive)": M03 Trích xuất → M04 → [cổng tay] M05 → [cổng tay] M06 → [cổng tay] M07 Chunking & Embedding
  Hai nhánh hợp vào [cổng tay] M08 Quality gate → "Manifest → Layer 3".
  Cổng tay vẽ bằng icon khóa nhỏ hình thoi trên cạnh, tooltip "MANUAL — mở tại Điều phối giai đoạn". Mỗi node: tên module, StatusBadge runtime (state từ capabilities), số "succeeded/total" bước của run hiện hành, node đang có bước chạy viền running + dash chạy trên cạnh vào.

Hàng 2 — 6 KPI: Run hiện hành 2 (tổng attempt 5) · Đang chạy 1 · Thất bại 0 · Asset đã xử lý 130 · Output thực thể 130 · Asset cách ly 0.

Hàng 3 — "Trạng thái module" (bảng 8 hàng × 5 cột, mỗi ô là StatusBadge): Module · Triển khai (implemented) · Runtime (configured / state) · Worker (worker_ready) · Production ("Live acceptance pending"). Dòng chú thích cố định dưới bảng: "NOT_CONFIGURED nghĩa là tiến trình hiện tại thiếu profile hoặc binding, không phải thiếu code." Hàng có blocking_reason mở rộng hiển thị blocking_reason + required_action. Cột phụ bên phải cho M02 và M03 liệt kê capability theo route (MongoDB IMPLEMENTED; PostgreSQL/REST/MCP PLANNED_NOT_IMPLEMENTED; PDF/DOCX/TXT IMPLEMENTED; OCR PLANNED).

Hàng 4 — trái "Chính sách workflow đang dùng": card hiển thị policy thesis-m01-m08-v1 (M06/M07/M08 MANUAL; M07 SEMANTIC_TEXT chỉ tài liệu; completion FINAL_PUBLISH) và 2 policy dự phòng mờ (thesis-m01-m07-v1, thesis-m01-m06-v1) kèm điều kiện kích hoạt. Phải "Cần chú ý" từ overview.attention (FAILED_RUN, QUARANTINED_ASSET) với nút đi tới run.

Trạng thái: Layer 2 runtime tắt → toàn trang NotConfiguredState "Layer 2 runtime chưa bật (LAYER2_RUNTIME_UNAVAILABLE)" + hướng dẫn chạy scripts/dev_management.py.
```

### M03-02 · Processing Runs

```text
Dùng design system P00 và shell G-01. Trang "Processing Runs" (route /pipeline/runs). Mô tả "Mỗi manifest Layer 1 tạo một run; retry/restart tạo attempt mới cùng root_run_id".
FilterBar: tìm theo tên nguồn, run_id, manifest_id; segmented trạng thái (Tất cả · Đang chạy · Thành công · Thất bại · Đã hủy); chip workflow_phase (SOURCE_PROCESSING, READY_FOR_ENTITY_RESOLUTION, ENTITY_RESOLUTION); switch "Hiển thị lịch sử replay".
Bảng nhóm theo lineage (hàng cha = attempt mới nhất, mở rộng thấy attempt cũ thụt lề với đường nối): cột
  Nguồn (logo + source_display_name) · Run (IdChip) + "Attempt 3/3" · Trạng thái · Giai đoạn (workflow_phase dạng chip có màu) · Tiến độ bước (SegmentedProgress mini từ step_counts) · Module đang chạy (current_modules, ModuleChip nhỏ) · Asset (completed / failed / in_progress) · Manifest v{n} · Policy (policy_id@version) · Deadline · "…" (Hủy, Retry, Restart, Xóa lineage).
  Dòng completion_label hiển thị ngay dưới trạng thái khi SUCCEEDED, ví dụ "M04 hoàn tất — sẵn sàng chọn cohort để chạy Entity Resolution" (chữ teal + nút nhỏ "Mở cổng M05").
Dữ liệu mẫu: MongoDB run (10 asset, SUCCEEDED, READY_FOR_ENTITY_RESOLUTION) và Google Drive run (120 asset, RUNNING, M03 87/120, M04 80/120).
Các hành động mở ConfirmDialog riêng:
  - Retry: "Tạo attempt mới từ cùng manifest, tái sử dụng kết quả đã commit (REUSE_COMMITTED)".
  - Restart: "Chạy lại từ đầu (FROM_SCRATCH, L2-M01-OPERATOR-FRESH-RESTART)" + cảnh báo chi phí.
  - Xóa lineage: danger, gõ lại 8 ký tự đầu run_id để xác nhận.
  - Gợi ý cố định trong dialog: "Nếu nguồn đã đổi, hãy discover và publish manifest mới ở Layer 1 thay vì replay manifest cũ."
Sau lệnh 202: toast "Đã gửi lệnh · run mới 9b2e… · QUEUED" và hàng mới xuất hiện đầu bảng có hiệu ứng highlight 2s.
```

### M03-03 · Chi tiết Run

```text
Dùng design system P00 và shell G-01. Trang chi tiết Processing Run (route /pipeline/runs/:runId). Đây là màn quan trọng nhất của người vận hành; tham chiếu Airflow 3 Grid view và Dagster run view.

Header: H1 "Run · Google Drive — Tài liệu CSKH", dòng mono run_id · root_run_id · "Attempt 2/2 (replay của 51aa…)" · correlation_id; badge state + workflow_phase; nút: Hủy (khi PLANNED/RUNNING), Retry, Restart, "…" (Xóa lineage, Copy JSON). PhaseStepper ngang 5 bước: Nhận manifest → Đọc nguồn (M02/M03) → Chuẩn hóa (M04) → Entity Resolution (M05, cổng tay) → M06/M07/M08 (mở rộng bằng replay).
Dải meta 6 ô: Manifest (manifest_id v{n}) · Config version · Policy thesis-m01-m08-v1@1 · Snapshot checksum (ChecksumChip) · Deadline · Revision.

Tabs:
1) "Lưới bước" (mặc định): ma trận asset (hàng) × module theo pipeline_order (cột M02/M03, M04, M05, M06, M07, M08); mỗi ô là ô vuông 20px tô theo state (SUCCEEDED, RUNNING nhấp nháy, READY, DISPATCHED, RETRY_WAIT, PENDING rỗng, FAILED, QUARANTINED, BLOCKED gạch chéo, SKIPPED xám nhạt). Hàng có tên asset (ví dụ "orders", "CS-0412_doi-tra.pdf"). Thanh tổng hợp trên cùng mỗi cột: succeeded/total. Hover ô → tooltip (node_key, state, attempt, output_count). Click ô → drawer bước. Có ô tìm asset và lọc "Chỉ bước lỗi". Giới hạn hiển thị 120 hàng bằng virtual scroll.
2) "Đồ thị DAG": node theo node_key với dependency_node_keys, layout trái→phải, gom nhóm theo asset có thể thu gọn; minimap góc phải dưới; nút fit/zoom.
3) "Asset": bảng asset (display name, loại record/document, trạng thái cuối, số output).
4) "Output": bảng artifact theo module (artifact kind như RAW_ENVELOPE_BATCH, NORMALIZATION_BATCH…, artifact_id, version, checksum, module_owner, upstream), lọc theo module. Với NORMALIZATION_BATCH có nút "Tóm tắt chuẩn hóa" mở drawer: stacked bar trạng thái field (VALID, MISSING, EXPLICIT_NULL, EMPTY, UNKNOWN, INVALID, REDACTED) theo canonical_path, top 10 field có INVALID nhiều nhất, tổng output. Drawer này có loading "Đang quét toàn bộ trang của batch — có thể mất vài giây" với skeleton biểu đồ.
Drawer bước (560px): ModuleChip, node_key mono, operation, activation_mode (AUTOMATIC/MANUAL/DISABLED), state, attempt, fencing_token, checkpoint_reference_id, effect_receipt_id, output_count, danh sách output; nếu lỗi: card danger với safe_error_code mono + safe_error_message tiếng Việt (ví dụ "Kiểu _id thực tế của collection đã thay đổi so với manifest. Hãy chạy discovery và publish manifest mới…" cho L2-M02-ID-TYPE-MISMATCH) và blocked_by_step_run_id link tới bước gây chặn.
Live: polling 5 giây khi run PLANNED/RUNNING; khi chuyển trạng thái kết thúc hiện toast.
```

### M03-04 · Điều phối giai đoạn (Stage Gates)

```text
Dùng design system P00 và shell G-01. Trang "Điều phối giai đoạn" (route /pipeline/stages). Mục tiêu: một nơi duy nhất để mở 4 cổng thủ công theo đúng thứ tự và xem tiến độ trực tiếp. KHÔNG hiển thị kết quả chi tiết ở đây (kết quả nằm ở nhóm "Kết quả xử lý").

Bố cục: stepper ngang 4 bước ở đầu trang, mỗi bước là tab lớn có trạng thái tổng: ① Entity Resolution (M05) → ② Làm giàu ngữ nghĩa (M06) → ③ Chunking & Embedding (M07) → ④ Kiểm định chất lượng (M08). Bước chưa đủ điều kiện hiển thị khóa + lý do.

Mỗi tab có cùng cấu trúc 3 khối:
A. "Điều kiện & chọn run" — bảng readiness (checkbox, nguồn, run_id, run_state, số bước đầu vào đã xong, start_mode (OPEN_GATE / EXTEND_RUN / RERUN_…), ready, blocking_reason hiển thị tiếng Việt). Checkbox disable khi ready=false.
B. Thanh hành động — nút primary + mô tả tác động; ConfirmDialog nhắc "Chạy lại giai đoạn này sẽ làm mất hiệu lực các giai đoạn sau".
C. "Tiến độ trực tiếp" — card lớn: LinearProgress % tổng, SegmentedProgress bước (succeeded/running/queued/failed), thời gian đã chạy, ước tính còn lại, tốc độ; bên dưới mỗi run một hàng con có thanh % riêng và danh sách bước đang chạy / bước lỗi (error_code + error_message). LiveIndicator ghi tần suất polling.

Chi tiết từng tab:
① M05: banner quy tắc "Chọn ít nhất 2 nguồn khác nhau có M04 đã hoàn tất — ví dụ run MongoDB và run Google Drive — để liên kết chéo nguồn trong một lượt" (minimum_sources = 2, ready_sources). Cột readiness: M04 succeeded/total, M04 failed, M05 started/total, resumable. Nút "Bắt đầu Entity Resolution (2 nguồn)". Lỗi thường gặp: L2-M05-MULTI-SOURCE-REQUIRED, L2-M05-NORMALIZATION-INCOMPLETE. Tiến độ: state (NOT_STARTED / WAITING_FOR_START / RUNNING / RUNNING_WITH_FAILURES / SUCCEEDED / FAILED), percent, workload_done/workload_total record M04, totals (members, entities, candidates, decisions, review_requirements, relations) dạng 6 số nhỏ đếm lên, estimate.remaining_seconds + records_per_minute, cờ "đang xếp hàng sau nguồn khác" (queued_behind_other_sources). Ghi chú: "M05 chạy trên 1 worker duy nhất (blocking index toàn tổ chức) — các nguồn chạy tuần tự".
② M06: banner model — nếu model.status = CONFIGURED: "Gemini hỗ trợ (SINGLE_AGENT) · gemini-3.8-flash · 5 lượt/phút · còn 163/200 lượt hôm nay · tối đa 20 lượt/bước" với bullet chart quota; nếu KEY_MISSING/DISABLED: Alert neutral "M06 chạy RULE_ONLY". Bảng readiness: M05 succeeded/total, M06 pending/succeeded, start_mode, checkbox phụ "Chạy lại M05 trước" (can_refresh_m05). Bindings: danh sách context/policy/schema (kind, object_id, version, checksum, state APPROVED, current). Tiến độ: percent, artifacts_by_kind (bar), artifacts_by_disposition (ACCEPTED / REVIEW_REQUIRED / REJECTED), artifacts_by_tier (CORROBORATED, MODEL_ONLY, CONFLICT…).
③ M07: card policy chunking (policy_id@version, input_mode SEMANTIC_TEXT, asset_scope DOCUMENTS_ONLY, chunk min/target/hard_max/overlap tokens, tokenizer, masking) và 2 card profile: A Lexical BM25 (execution_kind, tokenizer, ready) · B Dense BAAI/bge-m3 (ready, dimension 1024, device, dtype, loaded; nếu chưa sẵn sàng hiển thị reason). Readiness: documents, M06 succeeded/total, M07 succeeded/total. Hai nút: "Bắt đầu M07" và sau khi xong "Xây chỉ mục (build index)". Tiến độ: totals (chunks, excluded, tokens), embedding_sets (SPARSE_BM25 / DENSE_FLOAT32_L2, vector_count, dimension, sealed_at).
④ M08: card bundle (bundle_id, checksum, 18 rule, ngưỡng fail_below 80,00% / pass_from 95,00%). Readiness: unit_kind (DOCUMENTS / RECORDS), documents, record_collections, inputs từng module (total/succeeded), m08_state, start_mode, evaluation gần nhất (gate PASS/REVIEW_REQUIRED/FAIL + điểm). Gợi ý thứ tự "Chạy run MongoDB trước, sau đó run tài liệu" (do QR-017 cross-source). Tiến độ M08 dùng PhaseStepper 9 pha với nhãn tiếng Việt: READ_RUN Đọc run · READ_M07 Đọc chunk · READ_M06 Đọc kết quả ngữ nghĩa · READ_M06_BODIES Đọc nội dung kết quả · READ_M05 Đọc thực thể · READ_M04 Đọc dữ liệu chuẩn hóa · INTAKE Tiếp nhận review · EVALUATE Chấm 18 rule · PUBLISH Phát hành manifest; kèm done/total, elapsed_seconds, percent; khi xong hiển thị gate + nút "Xem báo cáo" (sang M05-02).
```

### M03-05 · Sức khỏe hệ thống & Worker

```text
Dùng design system P00 và shell G-01. Trang "Sức khỏe hệ thống" (route /monitoring/health), overline "GIÁM SÁT". Mục tiêu: trả lời "thành phần nào đang sẵn sàng, thành phần nào không, vì sao". Polling 10 giây.

Hàng 1 — Banner trạng thái tổng (cao 88px): icon lớn + "Hệ thống ổn định / suy giảm / sự cố" (Health status), observed_at, correlation_id, version 0.1.0 · aaefcdb.
Hàng 2 — "Hạ tầng" 3 card: PostgreSQL vận hành · Migration (compatible/incompatible + danh sách head) · Broker Redis — mỗi card: StatusBadge, duration_ms dạng số lớn + sparkline 20 lần đo gần nhất (lưu phía client), error_code nếu có. Alert info: "Health API không kiểm tra worker thực thi (worker_execution_checked = false); trạng thái worker bên dưới lấy từ runtime readiness của từng module."
Hàng 3 — "Layer 2 runtime" lưới 8 card module (M01…M08): state (AVAILABLE/READY/NOT_CONFIGURED/DISABLED/NOT_REGISTERED), configured, worker_ready, blocking_reason, required_action. Bên cạnh card "Hàng đợi worker" liệt kê nhóm worker theo runbook: control (1), nosql_ingestion (1), document_extraction (2), m04 (1), entity_resolution (1), downstream (1), maintenance (1) — ghi chú "cấu hình khai báo; chưa có API heartbeat" (hiển thị xám, không tô xanh).
Hàng 4 — "Lưu trữ & mã hóa Layer 2" (từ platform-health): environment_profile, database_readiness, artifact_store_readiness, encryption mode AES_256_GCM_ENVELOPE · key_version, worker_recovery_status, m05_index_status, outbox_depth, quarantined_artifacts.
Hàng 5 — hai cột: "Layer 3" (capability, store_health L3-M01/L3-M02/L3-M03, queue_depth, retryable_jobs, integrity_failures, lag publish→receipt và publish→current bằng ms, safe_error_codes) và "Layer 4" (5 năng lực CURATED, VECTOR, GRAPH, LINEAGE, POLICY: state, maturity MISSING/DRAFT/BLOCKED/ACCEPTED, contract_version, checkpoint_ref, reason_code).
Hàng 6 — "Mô hình & quota": Gemini (status, model, requests_per_minute, daily_request_limit, usage hôm nay) và M07 dense model (ready, model_id BAAI/bge-m3, revision, device, loaded).
Mỗi card có trạng thái riêng khi endpoint trả 503: NotConfiguredState với mã (LAYER3_M04_UNAVAILABLE, L2_PUBLICATION_RUNTIME_UNAVAILABLE…), không làm hỏng cả trang.
```

### M03-06 · Cảnh báo & Lỗi

```text
Dùng design system P00 và shell G-01. Trang "Cảnh báo & Lỗi" (route /monitoring/alerts), overline "GIÁM SÁT". Mục tiêu: gom mọi tín hiệu lỗi rải rác thành một hàng đợi có mức độ, nhóm theo mã lỗi, để biết sửa gì trước. Lưu ý: cảnh báo được TỔNG HỢP từ API trạng thái (không có alert store riêng) — hiển thị dòng ghi chú nhỏ "Nguồn: runs, steps, progress, Layer 3 status, capabilities · cập nhật 10 giây".

Hàng 1 — 4 KPI theo mức độ: Nghiêm trọng (danger) 2 · Cảnh báo (warning) 3 · Chờ người xử lý (review) 773 · Chưa cấu hình (neutral) 1.
Hàng 2 — trái 8 cột: biểu đồ cột ngang "Mã lỗi theo số lần xuất hiện" (top 10 safe_error_code / error_code, màu theo module, nhãn mono); phải 4 cột: donut "Lỗi theo module" (L1, M02…M08, L3, L4).
Hàng 3 — Tabs:
  "Đang mở": bảng cảnh báo — Mức độ (icon) · Tiêu đề tiếng Việt · Mã (mono) · Phạm vi (ModuleChip + tài nguyên IdChip: run, step, asset, source) · Lần đầu thấy · Lần cuối thấy · Số lần · Hành động gợi ý (link). Loại cảnh báo cần có dữ liệu mẫu: run FAILED; step FAILED/QUARANTINED/BLOCKED; stage progress RUNNING_WITH_FAILURES; L1 validation/discovery FAILED/PARTIAL; Layer 3 integrity_failures > 0 hoặc safe_error_codes; capability có blocking_reason; quota Gemini còn < 10%; candidate bị chặn BUSINESS_OWNER_REQUIRED.
  "Theo mã lỗi": danh sách nhóm, mỗi nhóm là một mã (ví dụ L2-M06-EXECUTION-FAILED) + thông điệp tiếng Việt từ REASON_MESSAGES_VI + số bước bị ảnh hưởng + mở rộng thấy danh sách bước.
  "Đã xử lý": cảnh báo không còn xuất hiện trong lần quan sát gần nhất (giữ 24 giờ phía client).
Click một cảnh báo → Drawer 560px: mô tả, bằng chứng (trường liên quan dạng bảng key–value), correlation_id, dòng thời gian quan sát, nút "Đi tới run/step", "Mở Audit theo correlation ID", "Ẩn cảnh báo này 1 giờ".
Empty state: "Không có cảnh báo đang mở" icon shield-check.
```

### M03-07 · Entity Explorer (kết quả M05)

```text
Dùng design system P00 và shell G-01. Trang "Thực thể" (route /outputs/entities), overline "KẾT QUẢ XỬ LÝ · L2-M05 ENTITY RESOLUTION". Mục tiêu: cho thấy dữ liệu 2 nguồn đã được hợp nhất thành thực thể chuẩn và liên kết chéo nguồn thế nào.

Trạng thái xây explorer (status.state IDLE/BUILDING/READY/ERROR): khi BUILDING hiển thị card tiến độ toàn chiều rộng "Đang dựng chỉ mục explorer — bước {stage} ({done}/{total}) · {elapsed_seconds}s" với LinearProgress (total = 7) và skeleton phần còn lại; khi READY hiển thị "Xây lúc {built_at}" + nút làm mới (refreshing).

Hàng 1 — "Nguồn tham gia": 2 card nguồn (source_display_name, data_kind, assets, records, members).
Hàng 2 — KPI: Thực thể theo loại (CUSTOMER, ORDER, TICKET_COMPLAINT, DOCUMENT_MENTION) dạng 4 tile; "Liên kết chéo nguồn": entities_mentioned_in_documents và documents_linked_to_records (tile nổi bật, viền L2); Review: pending / approved / rejected.
Hàng 3 — 3 biểu đồ: (a) bar "Quan hệ theo loại" (PLACED, RAISED_BY, CONCERNS_ORDER…); (b) stacked bar "Quyết định theo vùng" (decisions_by_zone) + top decision_reasons; (c) histogram "Kích thước thực thể" (size_distribution: số member/thực thể) theo loại. Ghi chú: "Auto-link theo điểm đang tắt (ngưỡng 9000/7000 bp); chỉ liên kết tất định theo định danh".
Hàng 4 — Danh sách thực thể: FilterBar (ô tìm "mã khách, mã đơn, email…", segmented loại thực thể có đếm, facet "Chỉ đa nguồn", "Đang review"); lưới card 3 cột hoặc bảng (toggle). Card thực thể: icon loại, title (ví dụ "KH-004812 · Nguyễn Văn A" — dữ liệu giả lập), subtitle, chip nguồn (MongoDB, Google Drive), member_count, relation_summary (→ PLACED 3, ← RAISED_BY 1), badge "Đang review" nếu in_review, version. Phân trang "Tải thêm" (next_offset).
Click card → sang M03-08.
```

### M03-08 · Hồ sơ 360 (thực thể / tài liệu)

```text
Dùng design system P00 và shell G-01. Trang "Hồ sơ 360" cho một thực thể (route /outputs/entities/:entityId) và biến thể cho tài liệu (route /outputs/documents/:assetId). Kết hợp kết quả M05 (golden record, member, liên kết) và M06 (giá trị làm giàu). Tham chiếu bố cục "Customer 360".

Thanh tìm kiếm hồ sơ trên cùng (profiles/search): gõ mã/tên → dropdown kết quả 2 nhóm ENTITY / DOCUMENT.
Header thực thể: icon loại lớn, H1 title, subtitle, chip nguồn, entity_id IdChip, version, badge review.
Bố cục 3 cột (3–6–3):
  Trái — "Golden record": bảng role → value, mỗi dòng có canonical_path mono nhỏ, số contributors, distinct_values (nếu > 1 hiện icon cảnh báo "có giá trị khác nhau giữa nguồn"), rule chọn giá trị.
  Giữa — Tabs: "Quan hệ" (đồ thị ego-network: thực thể ở tâm, các cạnh PLACED/RAISED_BY/CONCERNS_ORDER IN/OUT tới card thực thể khác; bên dưới danh sách theo loại quan hệ với total); "Thành viên" (member theo nguồn: source/asset, values, trạng thái field, references; member là mention tài liệu hiển thị trích đoạn có document_name và reading_order); "Vì sao liên kết" (linking: zone, reason_codes, score_bp, matched values left_role/right_role, conflicts; near_misses với near_miss_total); "Review" (các cặp chờ duyệt liên quan, nút mở trong Review Workspace).
  Phải — "Làm giàu ngữ nghĩa (M06)": các giá trị như customer.order_count, customer.ticket_count, customer.document_mention_count, ticket.first_response_minutes, ticket.first_response_sla (badge ĐẠT/KHÔNG ĐẠT), mỗi giá trị có disposition, provenance RULE/MODEL, số evidence; "Mentions trong tài liệu" danh sách tài liệu nhắc tới thực thể (link sang hồ sơ tài liệu).
Biến thể hồ sơ tài liệu: header tên file PDF, document.type, document.summary (badge REVIEW_REQUIRED nếu chưa duyệt), topics, claims, policy references, danh sách mention (loại, giá trị, thực thể được liên kết), link sang chunk set (M03-10).
Không hiển thị toàn văn file; trích đoạn chỉ là dòng bằng chứng ngắn đã chuẩn hóa.
```

### M03-09 · Kết quả ngữ nghĩa (M06)

```text
Dùng design system P00 và shell G-01. Trang "Ngữ nghĩa" (route /outputs/semantics), overline "KẾT QUẢ XỬ LÝ · L2-M06 SEMANTIC ENRICHMENT".
Banner chế độ: "Rule + Gemini (SINGLE_AGENT)" hoặc "Chỉ rule (RULE_ONLY)".
Hàng 1 — KPI: Tổng kết quả · ACCEPTED · REVIEW_REQUIRED · REJECTED (từ by_disposition).
Hàng 2 — 3 biểu đồ: (a) heatmap kind × disposition (SEMANTIC_METADATA, ENRICHMENT_VALUE, ENTITY_MENTION, SEMANTIC_CLAIM, RELATIONSHIP_CLAIM, DERIVED_ASSESSMENT × ACCEPTED/REVIEW_REQUIRED/REJECTED/SUPERSEDED) từ by_kind_disposition; (b) bar ngang "Theo semantic_key" top 12 (document.type, document.summary, document.mention, ticket.first_response_sla…); (c) donut "Theo tier bằng chứng" (CORROBORATED, MODEL_ONLY, CONFLICT, RULE_ONLY, HEURISTIC).
Hàng 3 — card "Policy M06": object_id@version, checksum, rule_pack, danh sách topics/claims/document_types dạng chip, ngưỡng first_response_sla.
Hàng 4 — bảng kết quả (artifacts): FilterBar theo kind, disposition, semantic_key, subject. Cột: Loại · semantic_key (mono) · Chủ thể (subject.label + link) · Giá trị (rút gọn 1 dòng) · Disposition · Điểm (score_bp → %) · Nguồn xử lý (processors RULE/MODEL dạng chip) · Evidence (số) · version · created_at. Click hàng → drawer: value đầy đủ (CodeViewer nếu là object), details, reason_codes, calibration_state, linked_entity, danh sách evidence (owner, kind, object_id, support_role).
Phân trang offset/limit 50.
```

### M03-10 · Chunks & Chỉ mục tìm kiếm (M07)

```text
Dùng design system P00 và shell G-01. Trang "Chunks & Tìm kiếm" (route /outputs/chunks), overline "KẾT QUẢ XỬ LÝ · L2-M07 CHUNKING & EMBEDDING".
Hàng 1 — KPI: Tài liệu 120 · Chunk 391 · Token · Dòng bị loại (excluded) · Chunk dưới min (under_min) · Chunk có che PII (masked) · Có header ngữ cảnh (with_context).
Hàng 2 — trái: histogram "Số chunk / tài liệu" (chunks_per_document); phải: 2 card embedding set (A SPARSE_BM25: vector_count, terms; B DENSE_FLOAT32_L2: dimension 1024, vector_count, profile_fingerprint, sealed_at) và trạng thái "stored".
Hàng 3 — SplitView:
  Trái 420px danh sách tài liệu (tìm theo tên; mỗi dòng: display_name, số chunk, tokens, excluded, nhãn document_type).
  Phải: chi tiết chunk set — header (chunk_set_id, input_mode, labels: document_type, topics, claims, policies dạng chip); danh sách chunk theo ordinal, mỗi chunk là card: "#3 · 412 token · dòng 18–31", section_path breadcrumb, header ngữ cảnh (nền surface-subtle, chữ nhỏ), text chunk với các dòng được tô theo vai trò PRIMARY / OVERLAP (nền vàng nhạt) / DEPENDENCY_CONTEXT (nền indigo nhạt), phần bị che hiển thị ███; thanh nhỏ "citation coverage 100% · source coverage 98%"; cờ oversized / under_min_reason. Cuối: bảng exclusions (line_number, reason_code, character_count).
Hàng 4 — "Tìm kiếm minh họa" (card nổi bật): ô nhập câu truy vấn, segmented LEXICAL / DENSE / HYBRID (mode không có trong available_modes bị disable + tooltip reason_message), nút Tìm. Kết quả: danh sách hit (rank, score, lexical_score, dense_score dạng 2 thanh nhỏ, matched_terms tô đậm trong đoạn, display_name, line_range); unknown_terms hiển thị chip xám. Loading: skeleton 5 hit + "Đang tính điểm trên 391 chunk…".
Không bao giờ hiển thị vector số.
```

## 8. Prompt: L5-M05 Data Quality & Review Workspace

M08 chấm 18 rule (thesis-m08-rules-v1) theo từng đơn vị (1 tài liệu hoặc 1 collection), ngưỡng FAIL < 80,00% và PASS ≥ 95,00%; quyết định review chỉ được đưa vào manifest khi chạy lại M08. UI phải nói rõ hai điều này.

### M05-01 · Quality Dashboard

```text
Dùng design system P00 và shell G-01. Trang "Quality Dashboard" (route /quality), overline "L5-M05 · DATA QUALITY & REVIEW".
Hàng 1 — card cho mỗi run đã chấm (mỗi nguồn 1 card, 2 card cạnh nhau, 640×220): tên nguồn, gate lớn (PASS xanh / REVIEW_REQUIRED teal / FAIL đỏ), gauge bán nguyệt điểm content_score_bp hiển thị % với 2 vạch 80% và 95%, mean_score_bp, completeness manifest (COMPLETE / PARTIAL), manifest v{n}, evaluated_at, stacked bar document_gates (PASS/REVIEW_REQUIRED/FAIL theo số đơn vị). Nút "Xem báo cáo" và "Xem manifest". Mẫu: MongoDB — PASS, COMPLETE, 10 collection; Google Drive — REVIEW_REQUIRED, PARTIAL, 120 tài liệu, 332 kết quả chờ duyệt.
Hàng 2 — "Ma trận rule" (heatmap full width): hàng = 18 rule (QR-001 SCHEMA_VALID, QR-002 INPUT_BINDING, QR-003 EVIDENCE_RESOLVABLE, QR-004 SUPPORT_AND_CONDITIONS, QR-005 ENTITY_REFERENTIAL_INTEGRITY, QR-006 TEMPORAL_POLICY, QR-007 ACL_AND_PII, QR-008 CHUNK_COVERAGE, QR-009 VECTOR_INTEGRITY, QR-010 LINEAGE_COMPLETE, QR-011 UNIQUE_EFFECTS, QR-012 REQUIRED_COMPLETENESS, QR-013 CONFIDENCE_ACCEPTANCE, QR-014 TIMELINESS_AND_VALUES, QR-015 REVIEW_EFFECTS_COMPLETE, QR-016 MANIFEST_RECEIPTS, QR-017 CROSS_SOURCE_PUBLISHED, QR-018 DERIVED_VALUES_RECOMPUTED); cột = run; ô hiển thị phân bố PASS/WARN/FAIL/NOT_APPLICABLE/ERROR từ rule_summary dạng thanh mini; cột trái thêm dimension và icon khóa cho rule blocking/never-waive. Hover ô → số đơn vị theo từng trạng thái.
Hàng 3 — trái: "Điểm theo dimension" (radar hoặc bar nhóm, trung bình dimension_scores); phải: "Kết quả theo nguồn xử lý" (stacked bar RULE vs MODEL từ by_processor) + "Chờ liên kết chéo nguồn" (cross_source_pending).
Hàng 4 — bảng lịch sử báo cáo (reports): report_id, run, gate, điểm, manifest v{n}, completeness, reason_code, evaluated_at.
Card phụ "Bundle": bundle_id, checksum, ngưỡng, nút "Xem 18 rule" mở drawer liệt kê rule_id, name, dimension, blocking, waiver_policy, weight, scope, description.
Empty state: "Chưa có báo cáo — mở cổng M08 tại Điều phối giai đoạn".
```

### M05-02 · Báo cáo chất lượng chi tiết

```text
Dùng design system P00 và shell G-01. Trang báo cáo (route /quality/reports/:reportId).
Header: "Báo cáo chất lượng · Google Drive", report_id IdChip, gate badge lớn, run_score_bp và mean_score_bp dạng %, evaluated_at, policy_id, link "Manifest v2" và "Run".
Dải "Đầu vào đã chấm" (input): output_set_checksum ChecksumChip, documents, other_assets, record_collections, records, semantic_results, embedding_sets (kind, execution_kind, dimension, vector_count). Dải "Manifest" (manifest_stats theo nhóm).
Tabs:
1) "Đơn vị" (mặc định): bảng documents — tên tài liệu/collection, unit_kind, gate, score (bullet chart nhỏ có 2 vạch ngưỡng), failed_rules (chip đỏ), reasons, chunks, semantic_results, cross_source_pending. Lọc theo gate. Click → drawer 720px "Kết quả 18 rule của đơn vị": mỗi rule 1 hàng: status, message, expected vs valid, score, proof, số evidence, số failure (mở rộng thấy danh sách), measures (key–value), blocking, waiver_policy, dimension; dimension_scores dạng bar ngang.
2) "Rule cấp run": run_rules và receipt_rules cùng cấu trúc.
3) "Tổng hợp rule": rule_summary dạng bảng rule × trạng thái.
Callout cuối trang (info): "Quyết định duyệt mới chỉ được phát hành khi chạy lại M08 — manifest phiên bản kế tiếp" + nút "Chạy lại M08" (sang M03-04 tab ④).
```

### M05-03 · Review Workspace

```text
Dùng design system P00 và shell G-01. Trang "Review Workspace" (route /quality/review). Đây là nơi Domain Reviewer / Data Steward làm việc nhiều giờ: tối ưu bàn phím, ít click, bằng chứng rõ.
Thanh đầu: segmented 2 hàng đợi có đếm — "Liên kết thực thể (M05) 441" và "Kết quả ngữ nghĩa (M08/M06) 332"; bộ lọc trạng thái (OPEN/DECIDED hoặc PENDING/APPROVED/REJECTED/MIXED), tìm kiếm; phím tắt hiển thị nhỏ: J/K chuyển mục, A chấp nhận, R bác bỏ, E mở bằng chứng.
Bố cục 3 vùng: danh sách trái 380px · bằng chứng giữa · thanh quyết định phải 320px.

Hàng đợi M05 (cặp cần duyệt):
- Item danh sách: candidate_kind, relation_type, reason_codes (chip), 2 member rút gọn, status.
- Vùng giữa: bố cục so sánh 2 cột "Bên A" / "Bên B" — mỗi bên: member (nguồn, asset, values, trạng thái field), thực thể hiện tại (card); giữa hai cột là danh sách matched values (left_role ↔ right_role = value) nối bằng đường; nếu bên B là mention tài liệu thì hiển thị trích đoạn + document_name + reading_order.
- Quyết định: APPROVE / REJECT + ghi chú; Alert nhỏ "Duyệt gộp hai thực thể chưa được hỗ trợ — với loại cặp này chỉ có thể từ chối" khi áp dụng; sau quyết định hiển thị kết quả (requirements, created, relations_created). Quyết định là bất biến: item DECIDED hiển thị ai/lúc nào/ghi chú, không sửa được.

Hàng đợi M08 (mỗi item là MỘT kết quả M06):
- Item danh sách: nhãn kết quả đọc được (ví dụ "Chủ đề: Đối soát tiền thu hộ (COD)"), dòng phụ "Rút ra từ: CS-0412_doi-tra.pdf", chip provenance RULE/MODEL, semantic_key mono, điểm decision_score_bp và support_coverage_bp dạng %, trạng thái OPEN/DECIDED, effect_state.
- Vùng giữa (bằng chứng): giá trị đầy đủ (value + value_details); trích dẫn của model (quote) trong khung blockquote; số từ khóa khớp; độ tin cậy; lý do cần duyệt (reason_codes như MODEL_ONLY_REQUIRES_REVIEW, HEURISTIC_RULE_REQUIRES_REVIEW dịch tiếng Việt); danh sách dòng bằng chứng từ M04 (reading_order + text, tô đậm cụm trích dẫn), support_role.
- Quyết định: "Chấp nhận kết quả này" (primary) / "Bác bỏ kết quả này" (danger), ô lý do bắt buộc; dòng nhắc "Chỉ ảnh hưởng kết quả này, không ảnh hưởng tệp hoặc kết quả khác"; sau khi gửi hiển thị effect_state PENDING → APPLIED (M06 tạo version mới), receipt_state, result_artifact_id; nếu FAILED có nút "Đối soát lại (reconcile)".
- Banner trên hàng đợi: "Đã quyết định 120/332 · cần chạy lại M08 để phát hành vào manifest kế tiếp" + nút.
Tiến độ cá nhân phía trên thanh phải: "Hôm nay bạn đã duyệt 34 mục" (đếm phía client). Empty state mỗi hàng đợi: "Không còn mục nào cần duyệt".
Lỗi thường gặp cần vẽ: L2-M05-REVIEW-STALE ("M05 đã đánh giá lại cặp này ở lần chạy sau; hãy tải lại danh sách"), L2-M05-REVIEW-ALREADY-DECIDED, thiếu role REVIEWER (ForbiddenState).
```

## 9. Prompt: L5-M04 Data Catalog, Lineage, Layer 3 và Knowledge Query

Theo khóa luận, L5-M04 tra cứu qua Layer 4 và không đọc DB Layer 3; Layer 3 chỉ lộ status/resync cho Layer 5. Vì vậy mọi màn ở đây đều hiển thị tham chiếu (ID, version, checksum), không hiển thị payload.

### M04-01 · Data Catalog (manifest đã phát hành)

```text
Dùng design system P00 và shell G-01. Trang "Data Catalog" (route /catalog), overline "L5-M04 · DATA CATALOG & LINEAGE", mô tả "Dữ liệu đã qua quality gate M08 và được phát hành cho Layer 3".
Hàng 1 — KPI: Scope đã phát hành 2 · Manifest hiện hành 2 · Entry tham chiếu (tổng) · Omission (tổng) · Trạng thái đồng bộ Layer 3 (capability).
Hàng 2 — danh sách scope dạng card ngang (mỗi run-lineage một card, cao 120px): tên nguồn, scope_key mono ("run-lineage:01a1e29f…"), manifest hiện hành v{n} (head.is_current), lifecycle, completeness COMPLETE/PARTIAL, số entry theo nhóm dạng stacked bar ngang màu theo nhóm (NORMALIZED_RECORDS, NORMALIZED_TEXT, ENTITY_RESOLUTION, SEMANTIC_ARTIFACTS, CHUNK_SETS, EMBEDDING_SETS), số omission, gate của báo cáo gốc, quality_report_id link; phải card: nút "Xem manifest", "Lineage", "Truy vấn scope này" (sang M04-05 với scope điền sẵn).
Hàng 3 — bảng "Lịch sử manifest" (tất cả version): scope, version, lifecycle (CURRENT / SUPERSEDED), completeness, checksum, report, evaluated_at.
Ghi chú chân: "Danh sách được dựng từ báo cáo M08 (manifest_id); trạng thái receipt từng store xem tại Đồng bộ Layer 3".
```

### M04-02 · Chi tiết Manifest

```text
Dùng design system P00 và shell G-01. Trang manifest (route /catalog/manifests/:manifestId).
Header: "Manifest v2 · Google Drive", manifest_id + logical_id IdChip, badge lifecycle + completeness, head revision + is_current.
Dải "Niêm phong" 6 ô mono có copy: checksum, input_root, policy_root, lineage_root, workflow_snapshot_id, root_run_id; link quality_report_id.
Hàng trên: sơ đồ "Định tuyến sang Layer 3" (Sankey đơn giản trái→phải): nhóm entry → store đích — NORMALIZED_RECORDS/NORMALIZED_TEXT → L3-M01 Curated; ENTITY_RESOLUTION → L3-M01 + L3-M03 Graph; SEMANTIC_ARTIFACTS → L3-M01 + L3-M03; CHUNK_SETS/EMBEDDING_SETS → L3-M02 Vector; tất cả → L3-M04 Catalog/Lineage. Độ rộng dải = số entry; omission vẽ thành nhánh xám "Không materialize".
Tabs:
1) "Nhóm entry": accordion theo groups (kind, count), mỗi nhóm bảng entry (logical_id, artifact_id, version, checksum, producer_module ModuleChip, size, nguồn asset display_name). Tìm kiếm trong nhóm.
2) "Omission": tổng count, bar by_reason, bảng items (group_kind, target_id, reason_code).
3) "JSON": CodeViewer toàn bộ projection (đã sanitize).
Callout: "Layer 3 chỉ giữ tham chiếu + checksum; dữ liệu gốc vẫn ở nguồn và bản niêm phong Layer 2".
```

### M04-03 · Lineage Explorer

```text
Dùng design system P00 và shell G-01. Trang "Lineage" (route /catalog/lineage). Tham chiếu OpenMetadata lineage view (upstream/downstream, quick preview khi click node).
Thanh điều khiển trên: select "Neo" anchor_kind (MANIFEST, ARTIFACT, ENTITY, CHUNK, CLAIM, CATALOG_OBJECT, SOURCE_REFERENCE) + ô nhập anchor_id; selector "CURRENT" hoặc "Ghim manifest" (PINNED_MANIFEST: scope_key, manifest_id, version); segmented hướng UPSTREAM / DOWNSTREAM / BOTH; slider "Độ sâu cạnh tối đa" 1–12 (max_edges); nút "Truy vết".
Canvas chính (toàn chiều cao còn lại): đồ thị trái→phải theo tầng: L1_MANIFEST → SOURCE_REFERENCE → L2_RUN → ARTIFACT → MANIFEST → CATALOG_OBJECT, EVIDENCE bên cạnh. Node theo P00 (vạch màu Layer, public_id mono, version, state VERIFIED/PARTIAL/MISSING/REVOKED). Cạnh có nhãn kind (MATERIALIZED_FROM, SUPPORTED_BY, CITES, DERIVED_FROM, SOURCED_FROM, PRODUCED_BY_RUN, GOVERNED_BY_MANIFEST, SUPERSEDES); cạnh BROKEN đỏ nét đứt, REVOKED xám gạch; cạnh required in đậm hơn. Minimap, zoom, fit, nút "Mở rộng thêm" khi có next_cursor.
Panel phải 360px khi chọn node: kind, public_id, version, checksum, state, safe_metadata (key–value), cạnh vào/ra, link sang trang tương ứng (run → M03-03, manifest → M04-02).
Thanh trạng thái dưới canvas: status (OK/NOT_FOUND/NOT_READY/DENIED/FAILED), completeness COMPLETE/PARTIAL/MISSING, số node/edge, danh sách missing_links (warning).
Trạng thái chưa kết nối: NotConfiguredState "Lineage read chưa được mở qua gateway" (hiện tại đúng thực tế). Vẽ thêm trạng thái loading: canvas mờ + "Đang truy vết lineage… (tối đa 500 node)".
```

### M04-04 · Đồng bộ lưu trữ (Layer 3)

```text
Dùng design system P00 và shell G-01. Trang "Đồng bộ Layer 3" (route /catalog/storage). Mô tả "Layer 3 kéo manifest M08, xác minh checksum và ghi receipt — Control Plane chỉ quan sát và ra lệnh resync". Polling 10 giây.
Hàng 1 — banner capability (NOT_CONFIGURED / NOT_MIGRATED / WAITING_FOR_DEPENDENCY / DEGRADED / AVAILABLE) với giải thích tiếng Việt từng giá trị.
Hàng 2 — 4 card store (L3-M01 Curated Data Store · PostgreSQL schema layer3_curated; L3-M02 Vector Index · pgvector schema layer3_vector; L3-M03 Knowledge Graph · Neo4j AuraDB; L3-M04 Metadata, Evidence & Lineage · schema layer3_catalog): icon công nghệ, store_health UP/DEGRADED/DOWN/NOT_CONFIGURED, dòng mô tả nội dung lưu.
Hàng 3 — 5 KPI: queue_depth · retryable_jobs · integrity_failures (viền danger nếu > 0) · publish→receipt lag (ms → hiển thị giây) · publish→current lag; mỗi KPI có sparkline từ các lần poll trước (client).
Hàng 4 — trái "Mã lỗi an toàn" (safe_error_codes dạng danh sách chip kèm giải thích); phải card "Resync": form mode (VERIFY_ONLY — chỉ kiểm tra; REPAIR — sửa sai lệch; REBUILD_TEST — dựng lại thử nghiệm), reason_code (bắt buộc), scope_key (select từ catalog), manifest_id (tuỳ chọn); nút "Gửi lệnh resync" (chỉ role OPERATOR, kèm Idempotency-Key tự sinh); ConfirmDialog nêu tác động từng mode. Sau gửi: card kết quả resync_id, state (ACCEPTED / RUNNING / COMPLETED / FAILED / REBUILD_NOT_POSSIBLE), safe_error_code.
Trạng thái 503 LAYER3_M04_UNAVAILABLE: toàn trang NotConfiguredState "Layer 3 catalog chưa bật (enable_layer3_catalog_runtime)". 403 MANAGEMENT_FORBIDDEN: ForbiddenState nêu role cần.
```

### M04-05 · Knowledge Query Console (Layer 4)

```text
Dùng design system P00 và shell G-01. Trang "Knowledge Query" (route /catalog/query), overline "L5-M04 · TRA CỨU QUA LAYER 4", mô tả "Gửi truy vấn có kiểm soát vào /api/knowledge/v1 — mọi kết quả đều kèm bằng chứng và quyết định policy". Tham chiếu bố cục "query editor + result panel" của Supabase SQL editor.
Dải năng lực trên cùng: 5 chip CURATED, VECTOR, GRAPH, LINEAGE, POLICY với state + maturity (từ /capabilities), observed_at.
Bố cục 2 cột (5–7):
 Trái "Truy vấn": purpose (select: CUSTOMER_SUPPORT, COMPLAINT_HANDLING, ANALYTICS); query_mode segmented (AUTO, STRUCTURED, LEXICAL, DENSE, HYBRID, GRAPH, LINEAGE); nếu STRUCTURED: kind (CUSTOMER, ORDER, TICKET, ENTITY, ARTIFACT) + identifier; ngược lại: textarea text_query (ví dụ "Khách KH-004812 có khiếu nại đổi trả nào đang mở?"); scope_keys (multi-select từ catalog); filters (field, operator EQ/IN/PREFIX, value — tối đa 32 dòng); snapshot selector CURRENT / PINNED (pins: scope, manifest, version, checksum); top_k (1–20), page_size (1–100); nút "Chạy truy vấn" + phím tắt ⌘Enter; panel thu gọn "Xem request JSON" (KnowledgeQueryV1 với request_id, deadline). Lịch sử 10 truy vấn gần nhất (client) bên dưới.
 Phải "Kết quả": dải tóm tắt: status lớn (ANSWERED / PARTIAL / NO_MATCH / INSUFFICIENT_EVIDENCE / NEEDS_DISAMBIGUATION), thời gian phản hồi, request_id, correlation_id; card "Quyết định policy" (decision_id, policy_id thesis-org-knowledge-access, policy_version, policy_checksum) + chip masked_fields (ví dụ email, phone — nhãn "đã che"); "Snapshot đã gắn" (scope_key, manifest v{n}, receipt_id); warnings chip.
 Tabs kết quả: "Kết quả" (danh sách result: result_type FACT/CHUNK/PATH icon, payload hiển thị dạng key–value hoặc đoạn văn, chip evidence_ids và citation_ids click để tô sáng bên tab bằng chứng) · "Bằng chứng" (evidence: kind CURATED/VECTOR/GRAPH/LINEAGE, artifact_id, version, checksum) · "Trích dẫn" (citation: locator_type PAGE/LINE/SPAN/RECORD/PATH + locator) · "JSON" (GovernedKnowledgeResponseV1). Phân trang next_cursor.
Trạng thái lỗi theo mã L4: L4_AUTH_REQUIRED 401, L4_ACCESS_DENIED 403 (hiển thị policy từ chối), L4_INVALID_REQUEST 400, L4_BUDGET_EXCEEDED 422, L4_RATE_LIMITED 429, L4_SNAPSHOT_UNAVAILABLE 503, L4_STORE_UNAVAILABLE 503, L4_DEADLINE_EXCEEDED 504 — mỗi lỗi 1 ErrorState có hướng xử lý. Loading: thanh tiến trình không xác định + các bước "Kiểm tra policy → Lập kế hoạch truy xuất → Truy xuất store → Hợp nhất bằng chứng" chạy tuần tự (minh họa, không phải tiến độ thật) và đồng hồ đếm tới deadline 30 giây.
```

## 10. Prompt: L5-M06 Governance và L5-M07 Audit

Hai màn này chỉ có một phần dữ liệu thật; thiết kế đầy đủ nhưng phần chưa có API phải hiển thị trạng thái "chưa kết nối" thay vì số giả.

### M06-01 · Policy Center

```text
Dùng design system P00 và shell G-01. Trang "Policy Center" (route /governance/policies), overline "L5-M06 · GOVERNANCE POLICY", mô tả "Quản trị policy ở Control Plane; việc thực thi nằm tại Layer 2/3/4". Banner info: "Phiên bản hiện tại: chỉ đọc. Policy là bất biến, có version và checksum."
Bố cục: trái 260px danh mục policy theo nhóm, phải chi tiết.
Nhóm "Truy cập dữ liệu (L4-M08)":
  - thesis-org-knowledge-access (revision 1, active, hiệu lực 23/11/2026 → 31/12/2027). Chi tiết: purposes (ANALYTICS, COMPLAINT_HANDLING, CUSTOMER_SUPPORT) dạng chip; grants — scopes (run-lineage:… mono), modes (STRUCTURED, LEXICAL, DENSE, HYBRID, GRAPH, LINEAGE), classifications (PUBLIC, INTERNAL, CONFIDENTIAL), historical_access false; obligations dạng bảng (mask-email · MASK · full-mask-v1 · bắt buộc; mask-phone · MASK · last4-v1 · bắt buộc) kèm ví dụ trước/sau che ("•••••@••••", "••••••3412"); bảng "Ánh xạ vai trò → quyền store" (support_agent, analyst, data_steward × curated, vector, graph, pii) dạng ma trận check. Thanh timeline hiệu lực (effective_from → effective_until, vạch "hôm nay").
Nhóm "Xử lý Layer 2":
  - Workflow policy (thesis-m01-m08-v1 / m07 / m06): bảng module × activation_mode (AUTOMATIC / MANUAL / DISABLED).
  - M04 Chuẩn hóa: danh sách policy version (identity, kind, state ACTIVE/DRAFT, checksum), assignment (workflow policy, phạm vi source/asset, input kind, normalization/mapping policy), schema baselines.
  - M05 Entity Resolution: policy versions, assignments, promotions, gold fixtures; thông tin "auto_link_enabled = false; ngưỡng 9000 / 7000 bp".
  - M06 Ngữ nghĩa: bindings context/policy/schema (kind, object_id, version, checksum, state, current), rule pack, topics/claims/document_types.
  - M07 Chunking: policy_id@version, input_mode, asset_scope, tham số token, tokenizer, analyzer_root, synonym_groups, masking.
  - M08 Quality bundle: bundle_id, checksum, 18 rule, ngưỡng.
Nhóm "Lưu trữ & retention (Layer 3)": card NotConfiguredState "Retention/legal hold nằm ngoài phạm vi khóa luận".
Mỗi chi tiết policy có header (tên, version/revision, state, checksum ChecksumChip, nguồn "OWNER / POC_FIXTURE / file config"), tab "Cấu trúc" (bảng đọc được) và tab "JSON" (CodeViewer), tab "Nơi thực thi" (enforcement point: L4-M08, L2-M04…).
```

### M07-01 · Audit & Activity Explorer

```text
Dùng design system P00 và shell G-01. Trang "Audit & Activity" (route /audit), overline "L5-M07 · AUDIT & ACTIVITY", mô tả "Ai đã làm gì, khi nào, với tài nguyên nào — tra theo correlation ID xuyên layer".
Thanh đầu: ô tìm lớn "Dán correlation ID / run_id / source_id…"; bộ lọc: khoảng thời gian (preset 1h, 24h, 7 ngày), actor, action, layer (L1, L2, L3, L4, L5), outcome (SUCCEEDED/ACCEPTED/REJECTED/FAILED…).
Hàng 1 — biểu đồ cột theo giờ "Số sự kiện" xếp chồng theo outcome (kéo chọn vùng để lọc thời gian).
Hàng 2 — bảng sự kiện (compact): Thời điểm (dd/MM HH:mm:ss) · Layer (chip màu Layer) · Actor (avatar chữ + id) · Action (mono, ví dụ SOURCE_CREATED, MANIFEST_PUBLISHED, VALIDATION_COMPLETED, REVIEW_DECISION APPROVE) · Tài nguyên (IdChip) · Kết quả (StatusBadge) · Lý do (rút gọn) · Correlation ID (IdChip, click → lọc theo ID này).
Click hàng → Drawer 720px "Correlation trace": timeline dọc mọi sự kiện cùng correlation_id qua các layer (ví dụ: L5 lệnh publish → L1 MANIFEST_PUBLISHED → L2 run tạo → bước M02 SUCCEEDED → M08 manifest → L3 receipt), mỗi mục có thời gian tương đối so với mục đầu (+0,4 s), ô key–value metadata đã sanitize. Ghi chú: "Audit không chứa payload nghiệp vụ".
Ghi chú trạng thái nguồn dữ liệu (chip phía trên bảng): "Layer 1 audit — đã kết nối · Quyết định review Layer 2 — đã kết nối · Layer 3/4 audit — chưa kết nối" (chip xám viền đứt). Nút "Xuất CSV" (client).
Empty state khi lọc không ra: "Không có sự kiện khớp bộ lọc" + nút xóa lọc.
```

## 11. Khoảng trống backend cần biết trước khi tích hợp

Có 3 việc nên làm trước khi nối UI (ưu tiên Cao); phần còn lại UI hiển thị trạng thái "chưa kết nối" và làm sau được. Tất cả đều là route đọc, không đổi ranh giới kiến trúc.

| # | Khoảng trống (đã kiểm tra trong code) | Ảnh hưởng | Đề xuất | Ưu tiên |
| --- | --- | --- | --- | --- |
| 1 | Không có route lineage trên gateway; L3-M04 có `LineageReadRequestV1/ResultV1` nhưng chỉ dùng nội bộ | M04-03 không có dữ liệu | Thử trước `POST /api/knowledge/v1/query` với `query_mode: LINEAGE` (đúng kiến trúc "qua Layer 4"); nếu payload `PATH` không đủ node/edge thì thêm `POST /api/management/v1/layer3/lineage` gọi LineageReadPort, chỉ đọc | Cao |
| 2 | Không có route liệt kê manifest/head theo scope | M04-01 phải dựng từ `quality-review/reports` | Thêm `GET /layer2/quality-review/manifests?scope_key=` hoặc `GET /layer3/manifests` (L3 mục 11 ghi "tên đề xuất") | Trung bình |
| 3 | Access policy L4-M08 chỉ nằm ở `config/layer4/access-policy.json`, README L4-M08 ghi "requires an accepted Layer 5 policy reader" | M06-01 thiếu nhóm quan trọng nhất | Thêm `GET /api/management/v1/governance/access-policies` trả PolicySnapshotV1 đã sanitize (chỉ đọc) | Cao |
| 4 | `GET /audit` chỉ đọc bảng audit Layer 1 (limit 200); audit Layer 4 (`KnowledgeAccessAuditMetadataV1`) và L3 chưa lộ | M07-01 thiếu trace xuyên layer | Thêm tham số `layer`, `correlation_id`, cursor; gộp quyết định review từ M05/M08 | Trung bình |
| 5 | `dashboard_summary()` trả `platform_health` cố định DEGRADED, redis/worker UNAVAILABLE (comment trong code: "not exposed by this read model") | Hiển thị sai sức khỏe | UI dùng `/health` và bỏ qua trường này; không cần sửa backend | Cao (phía UI) |
| 6 | Step và run projection có `started_at`, `finished_at`, `duration_seconds` = `None` | Không vẽ được Gantt/thời lượng thật | UI ẩn cột thời lượng khi null; sau này điền từ dữ liệu step | Thấp |
| 7 | Không có API heartbeat worker / độ sâu hàng đợi Celery; `/health` ghi `worker_execution_checked: false` | M03-05 không tô xanh worker | Hiển thị cấu hình worker dạng xám; tùy chọn thêm route đọc Celery inspect | Thấp |
| 8 | Không có alert store hay push (SSE/WebSocket) | M03-06 và Notification Center là tổng hợp phía client bằng polling | Chấp nhận cho khóa luận; ghi rõ trong UI | Thấp |
| 9 | `/layer2/semantics`, `/layer2/chunks` luôn trả `[]` | Không dùng | Xóa phía frontend; giữ route backend hoặc đánh dấu deprecated | Thấp |
| 10 | Frontend cố định `actorHeaders` (`thesis-org`, `operator`, `PLATFORM_ADMIN`) trong `api/management.ts` | Không đổi role để demo phân quyền | Đưa vào SessionContext (G-03), vẫn là header dev, chưa OIDC | Trung bình |
| 11 | Layer 4 REST cần `verified_principal` (middleware) và runtime bật `enable_layer4_unified_access_runtime` | M04-05 lỗi 401/503 khi chưa cấu hình | UI hiển thị ErrorState theo mã L4; ghi cách bật trong runbook | Trung bình |

## 12. Cấu trúc code frontend theo module

Mỗi module L5 là một thư mục tự chứa (pages, components, api, model, hooks, tests) và tự khai báo route; module chỉ được import `shared/` và chính nó — cùng nguyên tắc với backend ("cross-layer communication uses only versioned public contracts").

```text
frontend/management-web-app/src/
├── app/                         # AppShell, router (ghép route của các module), providers, navigation, CommandPalette, NotificationCenter
├── shared/
│   ├── api/                     # http client, SessionContext → header X-Organization-ID/X-Principal-ID/X-Roles, ProblemDetails, query keys, pollingPolicy
│   ├── theme/                   # tokens.css (CSS variables từ P00), antdTheme.ts (light/dark), density
│   ├── status/                  # statusMap.ts: mã trạng thái → biến thể + nhãn tiếng Việt
│   ├── i18n/                    # vi.ts: nhãn, phase M08, reason code (bổ sung cho REASON_MESSAGES_VI của backend)
│   ├── format/                  # ngày giờ GMT+7, số vi-VN, bp → %, thời lượng
│   ├── ui/                      # StatusBadge, ModuleChip, IdChip, ChecksumChip, KpiTile, LinearProgress, SegmentedProgress,
│   │                            # PhaseStepper, LiveIndicator, DataTable, FilterBar, ConfirmDialog, CodeViewer, PageHeader,
│   │                            # states/ (Empty, Error, NotConfigured, Forbidden, Skeletons)
│   ├── charts/                  # Recharts wrapper: Donut, StackedBar, Heatmap, Sparkline, BulletChart, Gauge
│   └── graph/                   # @xyflow/react + elkjs: DagCanvas, LineageCanvas, node types
└── modules/
    ├── overview/                # G-02 CommandCenterPage
    ├── m02-sources/             # L5-M02: ConnectorCatalogPage, SourceListPage, SourceWizardPage, SourceDetailPage,
    │                            #         SourceRunsPage, AssetExplorerPage, ApprovalsPage
    ├── m03-pipeline/            # L5-M03 vận hành: PipelineOverviewPage, RunListPage, RunDetailPage, StageGatesPage
    ├── m03-monitoring/          # L5-M03 giám sát: SystemHealthPage, AlertsPage (+ alertRules.ts tổng hợp cảnh báo)
    ├── m03-outputs/             # L5-M03 kết quả: EntityExplorerPage, Profile360Page, SemanticResultsPage, ChunksSearchPage
    ├── m05-quality/             # L5-M05: QualityDashboardPage, QualityReportPage, ReviewWorkspacePage
    ├── m04-catalog/             # L5-M04: CatalogPage, ManifestDetailPage, LineagePage, StorageSyncPage, KnowledgeQueryPage
    ├── m06-governance/          # L5-M06: PolicyCenterPage
    ├── m07-audit/               # L5-M07: AuditExplorerPage
    └── settings/                # G-03 SettingsPage

Mỗi module:  <module>/index.ts (export routes + nav items) · pages/ · components/ · api.ts · model.ts (Zod) · hooks.ts (TanStack Query) · __tests__/
```

Quy ước polling (TanStack Query `refetchInterval`): trang đang có việc chạy 5 s; tiến độ giai đoạn 3 s (M08) / 5–10 s (M05–M07, giữ như code cũ); trang tĩnh 30 s; dừng khi tab ẩn. Trạng thái kết thúc (SUCCEEDED/FAILED/CANCELLED) thì ngừng polling.

## 13. Hướng dẫn từng bước: Claude Design → Claude Code

Làm theo thứ tự dưới đây; thứ tự màn ưu tiên luồng demo bảo vệ (nguồn → pipeline → chất lượng → catalog).

**Giai đoạn A — Thiết kế trong Claude Design**

1. Tạo một project Claude Design riêng cho Layer 5. Dán **P00**, kiểm tra bảng màu Light/Dark, StatusBadge 6 biến thể, các component tiến độ. Chỉnh đến khi ưng rồi mới đi tiếp — mọi màn sau kế thừa nó.
2. Dán **G-01** (shell). Kiểm tra sidebar mở/thu gọn, popover trạng thái, Command Palette, Notification Center.
3. Dán lần lượt, mỗi prompt một lượt, theo thứ tự: G-02 → M02-02 → M02-03 → M02-04 → M02-07 → M03-02 → M03-03 → M03-04 → M05-01 → M05-02 → M05-03 → M04-01 → M04-02 → M04-04 → M04-05 → M03-07 → M03-08 → M03-09 → M03-10 → M03-01 → M03-05 → M03-06 → M02-01 → M02-05 → M02-06 → M06-01 → M07-01 → M04-03 → G-03.
4. Sau mỗi màn, yêu cầu thêm 3 biến thể nếu Claude Design chưa vẽ: "trạng thái loading", "trạng thái lỗi/NOT\_CONFIGURED", "bản Dark". Câu nối tiếp mẫu: "Giữ nguyên bố cục, vẽ thêm trạng thái khi Layer 2 runtime trả 503 LAYER2\_RUNTIME\_UNAVAILABLE".
5. Giữ nhất quán: nếu phải sửa một component dùng chung (ví dụ StatusBadge), sửa ở trang Design System P00 trước rồi yêu cầu "áp dụng lại cho các màn đã làm".
6. Xuất kết quả mỗi màn (HTML/CSS hoặc code mà Claude Design cho tải về, kèm ảnh PNG 1440×900 Light và Dark). Nếu Claude Design của bạn có chức năng chuyển giao sang Claude Code thì dùng nó; nếu không, tải file về.

**Giai đoạn B — Đưa thiết kế vào repo**

7. Tạo thư mục `docs/design/layer5/` trong repo: `P00-design-system/`, `G-01-shell/`, `M02-02-sources/`… (tên thư mục = mã màn + slug), mỗi thư mục chứa HTML/CSS xuất ra và `light.png`, `dark.png`.
8. Xuất tài liệu này sang Markdown và lưu thành `docs/design/layer5/README.md` — Claude Code sẽ đọc bảng màn hình (mục 2), bảng giữ/gộp/bỏ (mục 3), token (mục 4) và khoảng trống backend (mục 11) từ đây.
9. Quyết định 3 việc backend ưu tiên Cao ở mục 11 (lineage, access policy, bỏ `platform_health` của dashboard): làm ngay hay để UI hiển thị "chưa kết nối".
10. Tạo branch `feature/layer5-ui-redesign` (không làm trên `main`).

**Giai đoạn C — Tích hợp bằng Claude Code**

11. Mở Claude Code ở thư mục gốc repo, dán prompt mục 14. Prompt chia 8 phase; yêu cầu Claude Code dừng sau mỗi phase để bạn xem.
12. Cuối mỗi phase tự kiểm tra: `npm run typecheck`, `npm run lint`, `npm run test`, `npm run test:a11y` trong `frontend/management-web-app`; chạy `scripts/dev_management.py` và mở `http://127.0.0.1:5173` để xem dữ liệu thật; so với `light.png`.
13. Phase cuối: chạy `npm run test:e2e`, chụp lại ảnh vào `integration/layer5/evidence/screenshots/` (thay bộ ảnh cũ dùng trong evidence) và cập nhật `docs/runbooks/management-user-guide.md`.
14. Chỉ xóa thư mục `src/features/` cũ khi màn mới tương ứng đã chạy với dữ liệu thật; giữ redirect route cũ.

## 14. Prompt tích hợp cho Claude Code

Dán nguyên khối dưới đây vào Claude Code (mở tại gốc repo, branch `feature/layer5-ui-redesign`) sau khi đã làm xong bước 7–10 ở mục 13.

```text
BỐI CẢNH
Repo HuyDang05/Data-Platform là nền tảng dữ liệu 5 layer (khóa luận). Tôi làm lại toàn bộ giao diện Layer 5 (Control Plane) trong frontend/management-web-app (React 19, Ant Design 6, TanStack Query 5, React Router 7, Zod 4, Vite 7). Lần này KHÔNG dùng Spec-Kit: không tạo spec.md/plan.md/tasks.md, không gọi skill speckit-*. Thiết kế đã làm bằng Claude Design và nằm trong docs/design/layer5/ (mỗi màn một thư mục có HTML/CSS xuất ra + light.png + dark.png). Đặc tả đầy đủ nằm ở docs/design/layer5/README.md: mục 2 (30 màn, route, API), mục 3 (giữ/gộp/bỏ UI cũ), mục 4 (token P00), mục 5–10 (mô tả từng màn), mục 11 (khoảng trống backend), mục 12 (cấu trúc thư mục).

MỤC TIÊU
Hiện thực 30 màn theo thiết kế, nối với API thật của gateway, sao cho mọi con số/trạng thái trên màn hình đều đến từ backend, đúng luồng nghiệp vụ Layer 1 → Layer 2 (M01–M08) → Layer 3 → Layer 4.

BƯỚC 0 — ĐỌC TRƯỚC KHI CODE (bắt buộc, tóm tắt lại cho tôi những gì đọc được)
- docs/design/layer5/README.md và ảnh của P00, G-01.
- src/data_platform/layer5/management_gateway/api.py, api_v2.py, application.py, contracts.py, layer2_runtime.py (overview, runs, run, steps, *_readiness, *_progress, control, delete_process), layer2_capabilities.py (REASON_MESSAGES_VI), layer2_quality_runtime.py, quality_view.py, chunking_view.py, entity_explorer.py, semantic_profiles.py.
- src/data_platform/layer1/management_runtime.py (dashboard_summary, source, list_sources, run projections, candidate projections, list_audit).
- src/data_platform/foundation/contracts/health.py (HealthObservation), src/data_platform/layer4/unified_access/transport/rest.py + public/v1/{query,response,capability}.py, src/data_platform/layer3/metadata_lineage/public/v1/{status,resync,lineage}.py, config/layer4/access-policy.json.
- frontend/management-web-app/src/api/management.ts (tất cả hàm gọi API và type hiện có — TÁI SỬ DỤNG, không viết lại từ đầu), src/features/**/model.ts (Zod schema), src/app/*, src/test/setup.ts và các file *.test.tsx để theo đúng cách mock hiện tại.
- docs/runbooks/management-user-guide.md, docs/architecture/system-overview.md.
Nếu đặc tả trong README.md khác với code (tên field, enum, route), CODE LÀ ĐÚNG: làm theo code và liệt kê chỗ khác cho tôi.

QUY TẮC BẮT BUỘC
1. Không bịa dữ liệu: không hard-code số liệu, không dùng dữ liệu mẫu trong thiết kế. Giá trị null/thiếu hiển thị "—" hoặc ẩn cột (ví dụ started_at/duration_seconds hiện luôn null). Mock chỉ nằm trong test.
2. Endpoint trả 503/404 “không cấu hình” (LAYER2_RUNTIME_UNAVAILABLE, LAYER3_M04_UNAVAILABLE, L2_PUBLICATION_RUNTIME_UNAVAILABLE, L2_M04_POLICY_REGISTRY_UNAVAILABLE, L4_SNAPSHOT_UNAVAILABLE…) → NotConfiguredState của đúng card đó, không làm sập cả trang. 403 → ForbiddenState nêu role cần. Lỗi khác → ErrorState có mã + correlation ID + Thử lại.
3. Không dùng dashboard.platform_health (backend cố định DEGRADED); sức khỏe lấy từ GET /health, /layer2/capabilities, /layer2/platform-health, /layer3/status, /api/knowledge/v1/capabilities.
4. Không hiển thị secret, raw record, nội dung file, vector. Không thêm field nhạy cảm vào projection.
5. Mọi response parse bằng Zod (mở rộng schema có sẵn, dùng .passthrough() cho object lớn để không vỡ khi backend thêm field).
6. Lệnh ghi: ConfirmDialog + lý do bắt buộc khi backend nhận reason; Idempotency-Key = crypto.randomUUID() cho mọi route khai báo header này; sau 202 hiện toast kèm correlation ID (header X-Correlation-ID nếu có) rồi invalidate query liên quan và chuyển sang tiến độ trực tiếp.
7. Ngữ cảnh danh tính: thay actorHeaders cố định bằng SessionContext (organization_id, principal_id, roles) lưu localStorage có try/catch, mặc định thesis-org / operator / PLATFORM_ADMIN, chỉnh ở trang Thiết lập. Giữ các override role hiện có (DATA_STEWARD cho candidate, REVIEWER cho quyết định M08, OPERATOR cho resync Layer 3).
8. Polling: đang chạy 5 s, tiến độ M08 3 s, M05–M07 5–10 s (giữ logic refetchInterval hiện có), tĩnh 30 s, refetchIntervalInBackground = false, ngừng khi trạng thái kết thúc.
9. Kiến trúc frontend theo mục 12: src/shared/* + src/modules/<module>/*; module không import module khác (điều hướng qua hằng route trong shared). Thêm rule no-restricted-imports trong eslint.config.js để chặn import chéo module.
10. Không dán nguyên HTML xuất từ Claude Design: chuyển thành component React dùng Ant Design (theme bằng ConfigProvider token từ P00) + CSS variables trong shared/theme/tokens.css. Bám sát bố cục, khoảng cách, màu, chữ của ảnh light.png/dark.png.
11. Dependency mới được phép: recharts, @xyflow/react, elkjs (ghim version chính xác như các dependency khác trong package.json). Icon dùng @iconify/react bộ lucide (đã có). Cần thêm gì khác phải hỏi tôi.
12. Backend: KHÔNG sửa Python trừ khi tôi đồng ý ở phase 6 (khoảng trống #1 lineage và #3 access policy, mục 11). Nếu sửa: route chỉ đọc, đi qua public contract, có test, chạy uv run python scripts/dev.py quality và scripts/verify_contracts.py, không vi phạm scripts/check_architecture.py.
13. Giữ redirect từ route cũ sang route mới (bảng mục 3). Chỉ xóa src/features/* cũ khi màn mới thay thế đã qua test.
14. Tiếng Việt cho nhãn; mã trạng thái/lỗi hiển thị nguyên văn bằng font mono kèm nhãn Việt; ưu tiên thông điệp từ backend (safe_error_message, error_message, reason_messages_vi của /layer2/capabilities).

KẾ HOẠCH THEO PHASE (dừng sau mỗi phase, báo cáo: file đã đổi, kết quả typecheck/lint/test, ảnh chụp màn hình màn vừa làm nếu chạy được, chỗ lệch so với thiết kế)
Phase 1 — Nền tảng: shared/theme (tokens.css, antdTheme light/dark, density), shared/status/statusMap.ts (bảng ánh xạ mục 6 của P00), shared/format, shared/i18n, shared/api (SessionContext, client, ProblemDetails, pollingPolicy), shared/ui (StatusBadge, ModuleChip, IdChip, ChecksumChip, KpiTile, LinearProgress, SegmentedProgress, PhaseStepper, LiveIndicator, DataTable, FilterBar, ConfirmDialog, CodeViewer, PageHeader, states/*), shared/charts, shared/graph. Unit test cho statusMap, format, component trạng thái.
Phase 2 — Shell + tổng quan: AppShell mới (sidebar theo nhóm mục 2, topbar, pill trạng thái, theme toggle), CommandPalette, NotificationCenter (tổng hợp từ polling), G-02 Command Center, G-03 Thiết lập, router ghép route module + redirect.
Phase 3 — L5-M02 (m02-sources): M02-01…M02-07. Giữ đúng luồng: create → validate → discover → review asset NEEDS_REVIEW → approve → publish (expected_version = decision_version, Idempotency-Key) → link sang run Layer 2.
Phase 4 — L5-M03 vận hành (m03-pipeline): M03-01…M03-04. Stage Gates dùng readiness/progress/start của entity-resolution, semantic-enrichment, chunking-embedding (+ build-index), quality-review; hiển thị blocking_reason tiếng Việt; tiến độ M08 theo 9 pha READ_RUN…PUBLISH.
Phase 5 — L5-M03 kết quả (m03-outputs): M03-07…M03-10 (explorer status BUILDING có tiến độ stage/done/total; search M07 theo available_modes).
Phase 6 — L5-M05 + L5-M04: M05-01…M05-03 (hợp nhất 2 hàng đợi review, phím tắt J/K/A/R/E), M04-01, M04-02, M04-04, M04-05 (gọi /api/knowledge/v1, xử lý mã L4_*), M04-03 theo quyết định của tôi về khoảng trống #1 (hỏi tôi trước khi sửa backend; nếu chưa làm thì NotConfiguredState).
Phase 7 — Giám sát & quản trị: M03-05 (lưu lịch sử 20 lần đo phía client cho sparkline), M03-06 (alertRules.ts: tổng hợp từ runs, steps, progress, Layer 3 status, capabilities, L1 runs, candidates; test cho từng rule), M06-01 (đọc policy M04/M05/M06/M07/M08 có sẵn; access policy theo quyết định khoảng trống #3), M07-01 (audit L1 + quyết định review; trace theo correlation_id).
Phase 8 — Hoàn thiện: xóa src/features cũ đã thay thế, cập nhật e2e/management.spec.ts theo route mới, chạy npm run typecheck, lint, test, test:a11y, build, test:e2e; chụp lại ảnh desktop/narrow vào integration/layer5/evidence/screenshots/; cập nhật docs/runbooks/management-user-guide.md và README mục Layer 5.

TIÊU CHUẨN HOÀN THÀNH MỖI MÀN
- Đủ trạng thái: loading (skeleton), empty, error, not-configured, forbidden, dữ liệu thật; Light và Dark; 1440/1280/1024.
- Không có số nào không truy được về một field API cụ thể (ghi chú field nguồn trong comment của component KPI).
- Test: ít nhất 1 test render với dữ liệu, 1 test lỗi/not-configured, 1 test hành động ghi (nếu có) theo cách mock hiện tại của repo; axe không có vi phạm.

DỪNG LẠI VÀ HỎI TÔI KHI
- Thiết kế cần dữ liệu mà không endpoint nào có (ngoài danh sách mục 11).
- Cần sửa Python, migration, contract, hoặc thêm dependency ngoài danh sách.
- Test cũ không liên quan bị hỏng, hoặc phải xóa tính năng còn đang được dùng.
Commit theo phase trên branch feature/layer5-ui-redesign, message kiểu "feat(l5-ui): phase 3 — source & connector administration". Không push, không tạo PR khi tôi chưa yêu cầu.
```

## 15. Nguồn

**Code và tài liệu dự án (nguồn sự thật):** repo HuyDang05/Data-Platform commit `aaefcdb` (24/11/2026) — các file liệt kê ở mục 1 và mục 14; tài liệu khóa luận "KLTN\_Data platform" (mục Layer 5 Control Plane, V "Layer 5 trong use case", Phụ lục F, Layer 3 mục 3 và 11).

**Tham chiếu thẩm mỹ và mẫu tương tác** (dùng cho ý tưởng bố cục, không phải nguồn số liệu):

- [OpenMetadata — Explore the Lineage View](https://docs.open-metadata.org/v1.12.x/how-to-guides/data-lineage/explore): lineage upstream/downstream, xem nhanh asset khi click node.
- [OpenMetadata — Overview of Data Assets](https://docs.open-metadata.org/v2.1.x-SNAPSHOT/how-to-guides/guide-for-data-users/data-asset-tabs.md): trang chi tiết asset dạng tab.
- [Apache Airflow 3 — UI Overview](https://airflow.apache.org/docs/apache-airflow/3.1.3/ui.html): chỉ báo sức khỏe thành phần, grid view task × run, theme sáng/tối.
- [Cloudscape — Status indicator](https://cloudscape.design/components/status-indicator), [Density settings](https://cloudscape.design/patterns/general/density-settings/), [Loading and refreshing](https://cloudscape.design/patterns/general/loading-and-refreshing/), [Service dashboards](https://cloudscape.design/patterns/general/dashboard): chỉ báo trạng thái, mật độ compact/comfortable, phản hồi khi làm mới lâu, dashboard vận hành.
