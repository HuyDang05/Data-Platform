# Layer 5 UI — Nhật ký tích hợp màn hình với API

> **Cách đọc:** tài liệu được ghi nối theo thời gian (25–29/11/2026, bổ sung 01/12 và 03/12). Mục đánh số lớn hơn
> thay thế điều mâu thuẫn ở mục trước; tên file trong `src/features/`, `src/api/management.ts` và các trang
> "Layer 2 …" ở mục cũ đã bị xóa (§36, §40). Trạng thái kiểm chứng trên hệ thống thật: §37–§39a.
> Tổng quan thiết kế: [README.md](README.md).

Tài liệu được đối chiếu với code ở `src/data_platform/layer5_management/m01_management_gateway/` và đã chạy thử với dữ liệu thật.

## 1. Lớp gọi API dùng chung (`src/frontend/management-web-app/src/shared/api/`)

| File | Vai trò |
| --- | --- |
| `session.ts`, `SessionProvider.tsx` | Danh tính dev (org / principal / roles) lưu `localStorage` (try/catch), thay `actorHeaders` cố định; `COMMAND_ROLES` = đúng các `_actor(...)` trong `api.py`; `useSession().can(...)` để ẩn/disable nút. Đổi session thì invalidate mọi query. |
| `http.ts` | `apiRequest()` / `apiGet()`: gắn `X-Organization-ID`, `X-Principal-ID`, `X-Roles`, **luôn** gửi `X-Correlation-ID` mới (route Layer 3 bắt buộc header này), `Idempotency-Key` khi `idempotent: true`, parse Zod, trả `correlationId` từ header phản hồi. |
| `errors.ts` | Một `ApiError` cho cả 3 dạng lỗi: problem+json của gateway (`detail`), envelope Layer 4/foundation (`message`), lỗi validate 422 của FastAPI. `kind`: `not-configured` (→ NotConfiguredState của đúng card), `forbidden`, `unauthorized`, `not-found`, `conflict`, `invalid`, `rate-limited`, `timeout`, `unavailable`, `network`, `contract`. `pending` = `L2_M05_EXPLORER_BUILDING`. |
| `polling.ts` | `POLL` (running 5 s, M08 3 s, stage 5/10 s, health 10 s, static 30 s), `pollWhileActive()` ngừng khi trạng thái kết thúc, `refetchIntervalInBackground: false`. |
| `routes.ts` | Toàn bộ đường dẫn backend UI dùng (đã đối chiếu `api.py`). |
| `schemas.ts`, `controlPlane.ts` | Zod + hàm gọi cho `/health`, Layer 3 status/resync, catalog, lineage, access policy, audit, knowledge. Các route Layer 1/2 cũ vẫn dùng schema trong `src/features/**/model.ts` (tái sử dụng khi chuyển sang `modules/`). |

Proxy Vite (`vite.config.ts`) chuyển tiếp `/api/management` **và `/health`** tới API `:8000`.
Trình duyệt không gọi `/api/knowledge/v1` trực tiếp (xem §3.5).

## 2. Route mới / đã sửa ở gateway (mục 11 của README)

| # mục 11 | Route | Trạng thái | Ghi chú |
| --- | --- | --- | --- |
| 1 Lineage | `POST /api/management/v1/layer3/lineage` | **Xong** | Body `LineageTraceRequest` (`anchor_kind`, `anchor_id` dạng node id có tiền tố, `direction`, `depth` 1–4, `limit` 1–500/trang, `max_nodes` ≤ 500, `cursor`). Gateway mở rộng BFS trên `ReadLineage` (L3-M04 public), tối đa 24 lượt đọc/trace. Role: OPERATOR/AUDITOR/DATA_STEWARD. Purpose L3 mới `OPERATIONS_CATALOG` (thêm vào allowlist L3-M04 cho READ_LINEAGE + READ_HEAD). |
| 2 Danh sách manifest | `GET /api/management/v1/catalog/manifests` | **Xong** | Gom theo scope từ báo cáo M08 + cột lifecycle (không giải mã payload manifest): `versions[]`, `current`, `head` (L2-M08) và `layer3_head` (L3-M04 `ResolveHead`, chỉ khi có role đọc L3 — nếu không `layer3: "FORBIDDEN"`). Chi tiết nhóm entry vẫn ở `GET /layer2/quality-review/manifests/{id}`. |
| 3 Access policy | `GET /api/management/v1/governance/access-policies` | **Xong** | Đọc file `src/config/layer4/access-policy.json` qua `FilePolicyCatalog` ngay cả khi runtime L4 tắt. Trả `PolicySnapshotV1` + `state` (ACTIVE/EXPIRED/NOT_YET_EFFECTIVE/DISABLED/REVOKED), `store_access.role_mappings`, `source.file_checksum/file_revision`, `knowledge_principal`. 503 `L4_M08_POLICY_UNAVAILABLE` nếu file lỗi. |
| 4 Audit xuyên layer | `GET /api/management/v1/audit` (mở rộng) | **Xong** | Query: `correlation_id`, `layer=L1,L2,L4`, `resource`, `since`, `cursor`, `page_size` ≤ 200. Trả `{items, next_cursor, sources}`. L1 = **cả** `m03_audit_events` và `m01_source_audit_events` (trước chỉ m03). L2 = quyết định review M08 + M05 (M05 chỉ khi explorer đã nạp, không kích hoạt build). L4 = vòng đệm trong tiến trình 500 sự kiện (`SafeLogAudit.recent`, mất khi restart). Layer 3 không có audit cho L5 → `sources.L3 = NOT_EXPOSED`. Không nguồn nào hoạt động → 503. |
| 5 `platform_health` giả | `GET /dashboard` | **Xong** | Giờ trả `{"status": "NOT_OBSERVED", "source": "/health"}` thay vì DEGRADED cố định. UI lấy sức khỏe từ `/health`. |
| 6 Thời gian run/step | `GET /layer2/runs`, `/layer2/runs/{id}`, `/steps` | **Xong một phần** | Run: `started_at` = `created_at`, `updated_at`, `finished_at` (= `updated_at` khi SUCCEEDED/FAILED/CANCELLED), `duration_seconds`. Step: chỉ có `updated_at` và `finished_at` khi kết thúc; `started_at`/`duration_seconds` của step **luôn null** (M01 không lưu thời điểm bắt đầu) → không vẽ Gantt bước. |
| 7 Heartbeat worker | — | Không làm | Không có API; hiển thị cấu hình nhóm worker dạng xám (danh sách ở `src/scripts/dev_management.py`). |
| 8 Alert store / push | — | Không làm | Cảnh báo & Notification Center tổng hợp phía client bằng polling. |
| 9 `/layer2/semantics`, `/layer2/chunks` | đánh dấu `deprecated` | **Xong** | Luôn rỗng; không dùng trong UI mới. |
| 10 Danh tính cố định | `shared/api/session.ts` | **Xong (frontend)** | Vẫn là header dev, chưa OIDC. |
| 11 Layer 4 REST cần bearer | `GET /api/management/v1/knowledge/capabilities`, `POST /api/management/v1/knowledge/query` | **Xong** | Cầu nối phía server gọi cùng runtime L4-M01: `principal_id` = `X-Principal-ID`, còn org/roles/scopes lấy từ cấu hình server (`layer4_unified_access_*`) — **không** lấy role từ trình duyệt. Role L5 cần: OPERATOR/AUDITOR/DATA_STEWARD/REVIEWER. Lỗi L4 giữ envelope L4 (`L4_*`, status như bảng ở `transport/rest.py`). Runtime L4 tắt → 503 `L4_RUNTIME_DISABLED`. |

## 3. Chỗ đặc tả (README) lệch với code — làm theo cột "Thực tế"

### 3.1 Toàn cục

| Đặc tả | Thực tế |
| --- | --- |
| Health "PostgreSQL vận hành / Migration / Broker Redis" | `checks.operational_database`, `checks.migration`, `checks.broker` (`status` up/down/compatible/incompatible/unknown, `duration_ms`, `error_code`). `application.application_version`, `source_revision`, `built_at`, `supported_migration_heads`. `/health` trả **503 kèm body** khi degraded/unhealthy — `getHealth()` đã chấp nhận 503. |
| Role "PLATFORM_ADMIN, OPERATOR, DATA_STEWARD, REVIEWER, AUDITOR" | Thêm **APPROVER** (duyệt asset/candidate nhận APPROVER hoặc DATA_STEWARD). Quyết định review **M05** nhận OPERATOR/REVIEWER (không phải DATA_STEWARD); review **M08** nhận REVIEWER/DATA_STEWARD. Bảng đầy đủ: `COMMAND_ROLES`. |
| Bảng quyền ở G-03 | Dùng `COMMAND_ROLES` thay cho bảng viết tay. |

### 3.2 L5-M02

- `GET /connectors` trả `{items}`; khi chỉ dựng catalog (test) chỉ `mongodb` AVAILABLE — Google Drive AVAILABLE phụ thuộc runtime. Luôn dựa vào `runtime_status` + `allowed_actions`, không cố định.
- Validate/Discover: `POST /sources/{id}/actions/validate|discover` cần `Idempotency-Key` + role OPERATOR.

### 3.3 L5-M03

- Hành động run Layer 2: `POST /layer2/runs/{id}/actions/{retry|restart|cancel}`, `DELETE /layer2/runs/{id}` (OPERATOR).
- `started_at/finished_at/duration_seconds`: xem §2 mục 6 — chỉ có ở mức run.
- Worker: không có heartbeat (mục 7).

### 3.4 L5-M04 — Layer 3

| Đặc tả | Thực tế |
| --- | --- |
| KPI "Độ trễ L3 publish→current 4,2 s", "publish→receipt lag" | `publish_to_receipt_lag_ms` và `publish_to_current_lag_ms` **luôn null** (`ReadStatus` của L3-M04 chưa tính). Hiển thị "—" + tooltip "L3-M04 chưa đo độ trễ". |
| `capability` có 5 giá trị | Khi L3-M04 được dựng, `ReadStatus` luôn trả `AVAILABLE`; các giá trị khác chỉ xuất hiện khi route trả 503 `LAYER3_M04_UNAVAILABLE` (→ NotConfiguredState). Sức khỏe từng store nằm ở `store_health`. |
| Lineage: tầng `L1_MANIFEST → SOURCE_REFERENCE → L2_RUN → ARTIFACT → MANIFEST → CATALOG_OBJECT` | Node thật có: `MANIFEST` (`m08-manifest:<id>@<v>`), `ARTIFACT` (`l2-artifact:<id>@<v>`), `SOURCE_REFERENCE` (`source:<asset>`), `EVIDENCE` (`evidence:<id>`) và node gateway tự thêm `STORE_OBJECT` (`l3:<store>:<group>:<id>@<v>`, `catalogued: false`). **Không có** `L1_MANIFEST`, `L2_RUN`. Cạnh thật: `GOVERNED_BY_MANIFEST` (artifact→manifest), `SOURCED_FROM` (artifact→source), `SUPPORTED_BY` (artifact→evidence), `MATERIALIZED_FROM` (l3 object→artifact). |
| Hướng UPSTREAM/DOWNSTREAM | Theo L3-M04: `DOWNSTREAM` = cạnh có `from_id` = node (đi về **nguồn gốc**), `UPSTREAM` = cạnh có `to_id` = node (đi về phía **dẫn xuất**). Cạnh luôn "from dẫn xuất → to nguồn gốc". UI nên đặt nhãn theo nghĩa: "Nguồn gốc" = DOWNSTREAM, "Dẫn xuất" = UPSTREAM, hoặc dùng BOTH. |
| Selector CURRENT / PINNED_MANIFEST | L3-M04 chưa áp selector (lineage toàn tổ chức); gateway vẫn gửi để audit. Ẩn selector hoặc ghi "chưa áp dụng". |
| Neo "ENTITY", "CHUNK", "CLAIM" | Chỉ neo được bằng node id có tiền tố ở trên; anchor_kind chỉ là nhãn. |
| Manifest neo (21k entry) | Trang đầu giới hạn `limit`; khi `next_cursor` ≠ null thì hiện "Mở rộng thêm" (gửi lại với `cursor`). |

### 3.5 L5-M04 — Knowledge Query (Layer 4)

- Gọi `POST /api/management/v1/knowledge/query` (body `KnowledgeQueryV1` y hệt `/api/knowledge/v1/query`: `request_id` UUID, `organization_id` = `principal.organization_id` từ capabilities, `purpose`, `query_mode`, đúng một trong `text_query` / `structured_query`, `scope_keys` 1–16 (lấy từ catalog hoặc `grants.scopes` của policy), `snapshot_selector`, `top_k` 1–20, `page_size` 1–100, `deadline` UTC).
- Capabilities: `GET /api/management/v1/knowledge/capabilities` → `{runtime_enabled, snapshot: KnowledgeCapabilitySnapshotV1, principal}`.
- Role L4 thực tế là role cấu hình server (hiện `support_agent` → email/phone bị che). Chip "đã che" lấy từ response, không suy ra từ role L5.

### 3.6 L5-M06 / L5-M07

- Policy Center: nhóm "Truy cập dữ liệu (L4-M08)" dùng route mới; các nhóm Layer 2 dùng route có sẵn (`/layer2/normalization/*`, `/layer2/entity-resolution/policies|assignments|promotions|gold-fixtures`, bundle trong `/layer2/quality-review/readiness`, policy M07 trong `/layer2/chunking-embedding/readiness`, bindings M06 trong `/layer2/semantic-enrichment/readiness`).
- Audit: sự kiện L2 **không có** `correlation_id` (quyết định review không mang mã tương quan) → trace theo correlation chỉ nối được L1 ↔ L4. `sources` cho biết nguồn nào đang kết nối để hiển thị chip trạng thái.

## 4. Đã kiểm chứng với dữ liệu thật (25/11/2026, chỉ đọc)

Script dựng runtime bằng `.env` + biến của launcher, **không** chạy lifespan (không reconcile
smoke, không gửi task Celery), gọi route qua `TestClient`. Kết quả (dữ liệu thật của `thesis-org`):

| Route | Kết quả thật | Thời gian |
| --- | --- | --- |
| `GET /catalog/manifests` | 2 scope. File-Unstructured: manifest `f5d83769…` v1 PUBLISHED, PARTIAL, gate REVIEW_REQUIRED, 9539 bp, 1.390 entry, 332 omission (`semantic_review_pending` 332), L3 head CURRENT + receipt. Mongo: manifest `c7edda2f…` v1, L3 head CURRENT. | 3,9 s (lần đầu) |
| `POST /layer3/lineage` (manifest, UPSTREAM, depth 2, limit 20) | OK/PARTIAL (trang đầu còn cursor): 20 ARTIFACT + 20–22 STORE_OBJECT; cạnh GOVERNED_BY_MANIFEST + MATERIALIZED_FROM; 21 lượt đọc L3. | 4–9 s |
| `POST /layer3/lineage` (artifact, BOTH, depth 1) | 5 node; cạnh GOVERNED_BY_MANIFEST, SOURCED_FROM, MATERIALIZED_FROM, SUPPORTED_BY. | 0,3–0,5 s |
| `GET /governance/access-policies` | `thesis-org-knowledge-access` rev 1, ACTIVE, 2 scope, 6 mode, 2 obligation MASK, 3 role mapping. | < 0,1 s |
| `GET /audit` | `sources`: L1 CONNECTED, L2 PARTIAL (explorer M05 chưa nạp), L4 IN_PROCESS_RING, L3 NOT_EXPOSED. Sự kiện thật: REVIEW_DECISION (L2-M08, APPROVE), MANIFEST_PUBLISHED, CANDIDATE_APPROVED, REGISTER_SOURCE (L1-M01). Cursor trang 2 đúng thứ tự. | 0,5 s/trang |
| `GET /layer2/runs` | `started_at/finished_at/duration_seconds` có giá trị (ví dụ run SUCCEEDED 1.147 s; run FAILED gốc 78.218 s vì `updated_at` là lần đổi cuối). | chậm do projection cũ + nạp bge-m3 cùng lúc |
| `GET /dashboard` | `platform_health = NOT_OBSERVED` | — |
| `GET /knowledge/capabilities` | `runtime_enabled: true`, 5 năng lực AVAILABLE/ACCEPTED, principal `operator` + role `support_agent`. | < 0,1 s |
| `POST /knowledge/query` (STRUCTURED CUSTOMER QH-CUST-003399, 2 scope) | PARTIAL, 36 kết quả, `mask_count` 4; sự kiện xuất hiện trong `/audit?layer=L4`. | 6,5 s |

Lưu ý thời gian: sau khi API khởi động, bge-m3 nạp nền ~60 s làm mọi request chậm hơn; UI cần
skeleton + LiveIndicator, không timeout ngắn hơn 30 s cho truy vấn Layer 4.

## 5. Việc còn lại trước/trong lúc dựng màn

- Đã cài (25/11, ghim chính xác, phát hành ≥ 2 tuần): `recharts@3.10.1` (+ peer `react-is@19.3.1`), `@xyflow/react@12.12.1` (không dùng 13.x vì mới ra 16/11), `elkjs@0.13.0` (dùng `elkjs/lib/elk.bundled.js`). `npm audit --omit=dev`: 0 lỗ hổng.
- Thư mục `docs/design/layer5/<mã-màn>/` đã tạo sẵn để chứa HTML/CSS + `light.png`/`dark.png` xuất từ công cụ thiết kế.
- API đang chạy phải **restart** để nạp route mới (không tự restart tiến trình của bạn).

## 6. G-01 App Shell — mỗi con số lấy từ đâu (đã dựng, 25/11)

Code: `src/frontend/management-web-app/src/app/shell/` (`AppShell`, `CommandPalette`, `NotificationCenter`, `navigation.ts`, `useShellData.ts`); thiết kế gốc lưu ở `docs/design/layer5/G-01-shell/AppShell.dc.html`.

| Phần tử | Nguồn | Ghi chú |
| --- | --- | --- |
| Pill trạng thái | `GET /health` (`status`) + các dòng Layer 2/3/4 | Healthy chỉ khi `/health` healthy **và** L2 đủ module, L3 store UP và `integrity_failures = 0`, L4 đủ năng lực. Mất kết nối API → "Mất kết nối" + banner. |
| Popover: API / PostgreSQL / Migration / Broker | `/health.checks.{operational_database,migration,broker}` (`status`, `duration_ms`, `error_code`) | |
| Popover: Layer 2 | `/layer2/capabilities.module_statuses[*].runtime_status` (AVAILABLE/READY = sẵn sàng) | 503 → `NOT_CONFIGURED`. |
| Popover: Layer 3 | `/layer3/status` (`capability`, `store_health`) | 403 → "không có quyền" (cần OPERATOR/AUDITOR/DATA_STEWARD). |
| Popover: Layer 4 | `/knowledge/capabilities` (`snapshot.capabilities[*].state`, `runtime_enabled`) | |
| Badge "Duyệt & Publish" | `/candidates` — số candidate `PENDING_APPROVAL` + `READY` | |
| Badge "Processing Runs" | `/layer2/overview.running_runs` ("n đang chạy") | Thiết kế đặt badge ở "Điều phối giai đoạn"; chuyển sang Processing Runs vì số này là run đang chạy, không riêng các cổng M05–M08. |
| Badge "Review Workspace" | `/layer2/quality-review/review-items?state=OPEN&limit=1` → `counts.OPEN` | **Chỉ M08.** Số chờ duyệt M05 nằm trong explorer M05; gọi nó từ shell sẽ kích hoạt dựng index explorer, nên shell không gọi. |
| Badge "Cảnh báo & Lỗi" | Số thông báo mức danger | |
| Thông báo | Tổng hợp phía client từ: `overview.attention` (FAILED_RUN, QUARANTINED_ASSET), M08 OPEN, candidate chờ duyệt, L3 `integrity_failures`/`safe_error_codes`, check health down/incompatible, module L2 có `blocking_reason`, L4 runtime tắt. "Lần đầu thấy" và "đã đọc" lưu `localStorage`. | Không có alert store (§2 mục 8). |
| Org / principal / role | `shared/api/session.ts` | Bấm vào → `/settings` (G-03). |
| Version | `/health.application.application_version` + 7 ký tự `source_revision` | |
| Badge môi trường | `import.meta.env.MODE` (chế độ build giao diện) | Backend không lộ environment profile trong `/health`. |
| Command Palette | Trang = `NAV_ITEMS`; hành động chỉ điều hướng tới màn sở hữu lệnh; dán UUID → Run / Manifest / Nguồn / Audit theo correlation ID. | Không gọi API. |

Route mới đã gắn vào router; màn chưa dựng mới tạm dùng trang cũ tương ứng (vẫn dữ liệu thật) hoặc placeholder "Màn hình đang được dựng" (không có số giả). Route cũ redirect sang route mới.

## 7. G-02 Command Center (route `/`) — nguồn từng ô (đã dựng, 25/11)

Code: `src/frontend/management-web-app/src/modules/overview/` (`CommandCenterPage`, `overviewModel.ts`); thiết kế gốc: `docs/design/layer5/G-02-command-center/Overview.dc.html`. Query dùng chung với shell qua `shared/api/queries.ts` (cùng cache, không gọi trùng).

| Ô | Nguồn | Ghi chú |
| --- | --- | --- |
| Node L1 Nguồn | `/dashboard.source_summary` (`total`, `by_lifecycle.ACTIVE`), `connector_count`, `available_connector_count` | |
| Node L1 Manifest | `/dashboard.manifest_summary.current` (**mới**: đếm `m03_source_manifests` theo `status`), `approval_summary.awaiting_review` | |
| Node L2 Xử lý | `/layer2/overview` (`total_runs`, `running_runs`, `failed_runs`) | 503 → NotConfiguredState trong node |
| Node L2 Quality gate | `/catalog/manifests` → `current.gate` theo từng nguồn | Viền warning nếu có gate ≠ PASS |
| Node L3 Lưu trữ | `/layer3/status` (`capability`, `store_health`, `publish_to_current_lag_ms`) | lag luôn null hiện nay → "lag —" |
| Node L4 Truy xuất | `/knowledge/capabilities` | Liệt kê năng lực thiếu |
| KPI Nguồn / Asset / Chờ phê duyệt | `/dashboard` (`source_summary`, `asset_summary.by_eligibility.ELIGIBLE`/`total`, `approval_summary`) | |
| KPI Run Layer 2 + spark | `/layer2/overview` + `/layer2/runs?page_size=50` (14 run hiện hành gần nhất, màu theo `state`) | |
| KPI Chờ người duyệt | M08 `review-items?state=OPEN` | Chỉ M08 (lý do như shell) |
| KPI Độ trễ L3 | `publish_to_current_lag_ms` | "—" + "L3-M04 chưa đo" |
| Cần chú ý | `overview.attention`, check health down, L3 `integrity_failures`/store DOWN/NOT_CONFIGURED, M08 OPEN, candidate chờ duyệt, module L2 có `blocking_reason`, năng lực L4 thiếu | Sắp xếp danger → warning → review → neutral; rỗng → empty state |
| Sức khỏe nền tảng | `/health.checks`, `module_statuses[*].worker_ready`, `store_health`, năng lực L4 | |
| Kết quả đầu ra | `/layer2/overview` (`processed_assets`, `normalized_outputs`, `entity_outputs`, `needs_review`, `quarantined_assets`) + tổng `module_progress` của run hiện hành | Thiết kế có IdChip 1 run; số liệu backend là tổng nhiều run → bỏ IdChip |
| Hoạt động gần đây | `/audit?page_size=10` | |

Khác thiết kế: banner mất kết nối nằm ở shell (dùng chung mọi trang) thay vì riêng trang này; "cập nhật N giây trước" tính từ lần tải thật (overview poll 30 s vì projection nặng).

## 8. G-03 Thiết lập (`/settings`)

Mã: `src/modules/settings/`, store `src/shared/preferences/preferences.ts`, phím tắt `src/app/shell/shortcuts.ts`.

| Mục | Nguồn thật |
|---|---|
| Thông tin hệ thống, migration heads, 3 kiểm tra phụ thuộc | `GET /health` (cùng cache với shell) |
| Organization / Principal / Roles | `shared/api/session.ts` (localStorage); lưu → `update()` và invalidate mọi query |
| Bảng "Quyền cần cho từng lệnh" | `COMMAND_ROLES` (phản chiếu `api.py`) + `hasAnyRole` trên roles đang chỉnh |
| Tần suất làm mới, tạm dừng khi ẩn tab | `POLL` / `POLLING_DEFAULTS` đọc từ preferences (áp dụng cho query tạo sau khi lưu; health cố định 10 s) |
| Mật độ bảng | `data-density` trên `<html>` + token `--size-row` + antd Table padding |
| Theme | `ThemeProvider` (xem trước ngay, "Hoàn tác" khôi phục) |

Lệch so với thiết kế: thêm role `APPROVER` (gateway có dùng); thêm nút "Đặt về mặc định"; chặn lưu khi không còn role hoặc principal trống; phím tắt `?` mở `/settings#keys`; `G→P`/`G→R`/`/`/Ctrl+K chạy thật ở mọi trang. Chưa có trang dùng `--size-row` nên mật độ chỉ hiện rõ ở antd Table và khối xem trước.

## 9. M02-01 Connector (`/sources/connectors`)

Mã: `src/modules/connectors/` (thay `features/connectors/ConnectorCatalogPage` + `ConnectorCard`; `ConnectorDetailPage` giữ cho deep link `/sources/connectors/:key`).

| Khu vực | Nguồn thật |
|---|---|
| Lưới card, bộ lọc, số trên segmented | `GET /connectors` (`runtime_status`, `project_scope`, `native_category`, `allowed_actions`, `disabled_reason`) |
| "Tạo nguồn" | chỉ khi `allowed_actions` có `CREATE_SOURCE`; link `/sources/new?connector=<key>` |
| Drawer "Nguồn đang dùng" | `GET /sources` lọc theo `connector_key` |

Lệch so với thiết kế: logo dùng bộ logo thật đã có (`ConnectorLogo`, fallback chữ cái) thay vì monogram; số "Hiển thị x/N" lấy N từ catalog thật (không cố định 15); lưới `auto-fill` thay vì 4 cột cố định; cảnh báo drawer dùng `disabled_reason` của backend nếu có.

## 10. M02-02 Nguồn dữ liệu (`/sources`)

Mã: `src/modules/sources/` (thay `features/sources/SourceListPage`; Create/Detail cũ giữ nguyên).

| Khu vực | Nguồn thật |
|---|---|
| Bảng, bộ lọc, KPI | `GET /sources?page_size=200` (L1-M01) |
| Cột Publication, KPI "Đã publish manifest" | **Bổ sung backend:** `/sources` trả thêm `publication_state` (`PUBLISHED`/`NOT_PUBLISHED`) và `published_version` (manifest `CURRENT` của L1) |
| Validate / Discover | `POST /sources/{id}/actions/{validate\|discover}` + `Idempotency-Key`; chỉ hiện khi role OPERATOR **và** `allowed_actions` cho phép |

Lệch so với thiết kế: owner là `technical_owner_id` / `business_owner_id` (mã principal, backend không có tên hiển thị); không có phân trang (tối đa 200 nguồn/lần); KPI "Validation lỗi gần nhất" là nguồn có validation FAILED mới nhất; sau khi gửi lệnh hiện thông báo kèm link `/sources/runs/{run_id}` thay vì toast; thao tác copy source_id báo ngay chân bảng.

## 11. M02-03 Wizard tạo nguồn (`/sources/new`)

Mã: `src/modules/sources/wizard/` (thay `features/sources/SourceCreatePage`).

| Khu vực | Nguồn thật |
|---|---|
| Tile connector chọn được / tile mờ | `GET /connectors`: chọn được khi `allowed_actions` có `CREATE_SOURCE` (và là `mongodb`/`google-drive`); còn lại hiển thị mờ kèm trạng thái runtime. `?connector=<key>` chọn sẵn |
| Kiểm tra trùng `source_key` | `GET /sources` (cùng cache với trang danh sách); backend vẫn là nơi quyết định cuối |
| Đăng ký | `POST /sources` + `Idempotency-Key` (cùng body như trang cũ: `credential`, `endpoint`, `scope`, owner). Phản hồi `credential_receipt` dùng cho thẻ receipt |
| Lỗi bước 6 | map theo `code`: `MANAGEMENT_CREDENTIAL_INVALID` → bước 3, `MANAGEMENT_SOURCE_OWNER_REQUIRED` → bước 2, `MANAGEMENT_CREDENTIAL_STORE_FAILED` → bước 5; mã khác → thông điệp chung quay về bước 5 |
| "Chạy Validate ngay" | `POST /sources/{id}/actions/validate` (role OPERATOR) rồi chuyển tới `/sources/runs/{run_id}` |

Bảo mật: password / nội dung Service Account JSON chỉ nằm trong state trình duyệt tới khi POST thành công thì xóa; không ghi localStorage; tóm tắt luôn hiện "•••••• sẽ được lưu vào vault", Drive chỉ hiện `client_email` đã che.

Lệch so với thiết kế: tệp JSON được đọc thật (kiểm tra `type`, `client_email`, `private_key`, `token_uri`); MIME "DOCX" gửi đúng chuỗi `application/vnd.openxmlformats-officedocument.wordprocessingml.document`; kiểu `_id` theo hợp đồng gateway (Int32/Int64/UUID binary…); thiếu Business owner **không** chặn bước 2 (đúng thiết kế: cảnh báo, máy chủ từ chối ở bước gửi); bước gửi cần role OPERATOR (nút bị khóa kèm cảnh báo); owner là mã principal, không có danh bạ tên.

## 12. M02-04 Chi tiết nguồn (`/sources/:sourceId?tab=…`)

Mã: `src/modules/sources/detail/` (thay `features/sources/SourceDetailPage`; `RunStatusPanel` và `ConnectorAssetExplorer` cũ còn đó cho M02-05/M02-06). Tab nằm trên URL (`overview|config|runs|assets|manifests|activity`).

| Khu vực | Nguồn thật |
|---|---|
| Header, badge, Tổng quan, Cấu hình, Asset, Hoạt động | `GET /sources/{id}` (`configuration_versions`, `assets`, `activity`, `credential_ref`, `allowed_actions`) |
| Runs, panel tiến độ | `GET /runs` lọc theo `source_id`; theo dõi 1 run bằng `GET /runs/{id}` (2 s tới khi kết thúc); Hủy = `POST /runs/{id}/actions/cancel` (OPERATOR) |
| Validate / Discover | `POST /sources/{id}/actions/{kind}` + Idempotency-Key; khóa khi có run QUEUED/RUNNING hoặc thiếu OPERATOR / `allowed_actions` |
| Manifest, handoff | `GET /sources/{id}/manifests`, `GET /manifests/{id}/handoff` (mở hàng mới gọi) |
| "Bàn giao Layer 2" | manifest CURRENT + handoff `delivery_state` + `GET /layer2/runs` khớp `manifest_id`/`source_id` → link `/pipeline/runs/{id}` |
| Xếp hàng xử lý Layer 2 | `POST /layer2/manifests/{id}/actions/process` (giữ lại từ trang cũ) |

**Bổ sung backend:** mỗi phiên bản cấu hình trong `configuration_versions` trả thêm `canonical_hash` (cột đã có ở `ConfigVersionRow`).

Lệch so với thiết kế: tiến độ run là 0/50/100 vì backend chỉ báo QUEUED/RUNNING/kết thúc (không có % thật hơn); card "Sức khỏe kết nối" không có danh sách check theo từng bước (backend không công bố) — chỉ trạng thái, lần validate gần nhất, mã kết thúc; donut tính từ asset của candidate gần nhất; "asset trong manifest" là số item trong manifest đã publish; cây asset dựng từ `identity`/`parent`, hiển thị tối đa 600 dòng; metadata kỹ thuật là các thuộc tính backend trả (không bịa schema mẫu) và lọc khóa nhạy cảm; so sánh phiên bản dùng diff dòng trên JSON đã sanitize (endpoint, scope, adapter pin).

## 13. M02-05 Validation & Discovery (`/sources/runs`, `/sources/runs/:runId`)

Mã: `src/modules/sources/runs/` (thay `RunListPage`/`RunDetailPage` ở route; hai component cũ vẫn nằm trong `OperationalPages.tsx`). `/sources/runs/:runId` là cùng trang với drawer mở sẵn — link "Theo dõi run" từ trang Nguồn và Wizard trỏ vào đây.

| Khu vực | Nguồn thật |
|---|---|
| Bảng, bộ lọc, phân bố trạng thái, 3 số | `GET /runs` (tối đa 100 run mỗi loại, mới nhất trước); tên nguồn ghép từ `GET /sources` theo `source_id` |
| Polling | 5 s (`POLL.running`) khi còn run QUEUED/RUNNING, ngược lại theo nhịp trang tĩnh; chỉnh được ở Thiết lập |
| Hủy / Thử lại | `POST /runs/{id}/actions/cancel|retry`; chỉ hiện khi OPERATOR **và** `allowed_actions` có `CANCEL`/`RETRY` |
| "Đã tạo candidate — chờ duyệt" | `GET /candidates` có candidate `READY`/`PENDING_APPROVAL` của cùng nguồn → link `/sources/approvals/{candidate_id}` |

Lệch so với thiết kế: **không có timeline từng bước** (backend chỉ có `current_step = terminal_code | state` và 3 mốc created/completed) — drawer hiện PhaseStepper QUEUED→RUNNING→kết quả và 3 mốc thời gian thật, mốc "bắt đầu chạy" ghi rõ là backend không ghi; tiến độ 0/50/100; "thất bại 24h" và "thời lượng trung vị" tính từ chính danh sách đã tải (không phải toàn bộ lịch sử); gợi ý hành động suy từ **ý nghĩa mã kết thúc** (AUTH/TIMEOUT/EXPIRED/CANCEL…) chứ không cố định theo mã vì backend trả mã tự do; số candidate cụ thể không hiển thị (candidate summary không gắn run).

## 14. M02-06 Asset (`/sources/assets`, `/sources/assets/:assetId`)

Mã: `src/modules/sources/assets/` (thay `AssetExplorerPage`/`AssetDetailPage` ở route; hai component cũ còn trong `OperationalPages.tsx`). `/sources/assets/:assetId` = cùng trang với drawer 720px mở sẵn (link từ tab Asset của trang chi tiết nguồn).

| Khu vực | Nguồn thật |
|---|---|
| Cây, bảng, 3 số + stacked bar | `GET /assets` (tất cả asset của mọi candidate) → **chỉ giữ candidate mới nhất của từng nguồn**; tên nguồn từ `GET /sources`; cây dựng từ `identity`/`parent` |
| Drawer: Kỹ thuật / Provenance / Candidate / Cảnh báo | `technical_metadata`, `provenance` (lọc khóa nhạy cảm), `candidate_*`, `policy_version`; "Mở candidate để duyệt" khi `NEEDS_REVIEW` → `/sources/approvals/{candidate_id}` |

Lệch so với thiết kế (do backend không có dữ liệu): **bỏ cột "Tin cậy"** (không có confidence); cột **Change** hiện `candidate_version` của candidate (Ban đầu / Không đổi / Đổi cấu hình / Không phá vỡ / Phá vỡ), không phải ADDED/CHANGED/REMOVED theo từng asset; "Quan sát lúc" = `candidate_created_at`; tab Cảnh báo dựa trên `warnings` của asset nếu có, cộng lý do eligibility khi asset không ELIGIBLE (backend không công bố cảnh báo theo asset); không có bảng `observed_schema` riêng — thuộc tính kỹ thuật hiện nguyên như backend trả; `/assets` không phân trang nên trang tải toàn bộ asset của tổ chức một lần.

## 15. M02-07 Duyệt & Publish (`/sources/approvals`, `/sources/approvals/:candidateId`)

Mã: `src/modules/sources/approvals/` (thay `ApprovalListPage`/`ApprovalDetailPage` ở route; hai component cũ còn trong `OperationalPages.tsx`). Candidate chọn nằm trên URL (link từ Asset/Runs/Wizard trỏ thẳng vào đây).

| Khu vực | Nguồn thật |
|---|---|
| Danh sách + 4 tab | `GET /candidates?page_size=200` gom theo `state`: Chờ duyệt = READY/PENDING_APPROVAL, Đã duyệt = APPROVED, Đã publish = PUBLISHED, Từ chối = REJECTED/NEEDS_CHANGES/EXPIRED/SUPERSEDED; tên nguồn từ `GET /sources` |
| Chi tiết, bảng asset, 3 số | `GET /candidates/{id}` (`assets`, `decision_version`, `expected_manifest_version`, `publication_gate`, `publication_blockers`, `allowed_actions`) |
| HITL | `POST /candidates/{id}/assets/{assetId}/review` `{decision: ELIGIBLE|OUT_OF_SCOPE, reason, expected_version: decision_version}` (lý do nhập inline) |
| Quyết định | `POST /candidates/{id}/actions/{approve|reject|request-changes}` `{reason, expected_version: decision_version}`; Phê duyệt bị khóa khi `allowed_actions` không có `APPROVE` (còn NEEDS_REVIEW) |
| Publish | `POST /candidates/{id}/actions/publish` + Idempotency-Key, `expected_version = expected_manifest_version`, nhãn nút "Publish manifest v{expected+1}"; biên nhận lấy từ phản hồi (`receipt_id`, `manifest_id`, `handoff.delivery_state`, `replayed`) |
| Biên nhận của candidate đã publish | dựng lại từ `GET /sources/{id}/manifests` (khớp `candidate_id`) — không có `receipt_id`/`replayed` vì backend không lưu lại |
| Lỗi 409 | `M03-STALE-CANDIDATE` → banner "Candidate đã thay đổi bởi người khác" + nút Tải lại; các mã M03-* khác có thông điệp tiếng Việt |

Quyền: gateway yêu cầu `APPROVER` hoặc `DATA_STEWARD` (PLATFORM_ADMIN luôn qua) — UI khóa nút và nói rõ khi phiên thiếu quyền.

Lệch so với thiết kế: **không có "Added / Changed / Removed" theo từng asset** (backend chỉ có `change_type` của cả candidate) — khối này hiện 3 số eligibility (đủ điều kiện / cần review / ngoài phạm vi) cùng `change_type` ở header; danh sách không có số asset (list projection cố ý không tải asset); cột Change theo asset bị bỏ; popover HITL là form mở ngay dưới dòng; "Sửa owner" dẫn tới trang chi tiết nguồn (chưa có API sửa owner).

## 16. L5-M03-01 — Tổng quan pipeline (`/pipeline`)

Code: `src/frontend/management-web-app/src/modules/pipeline/overview/` (`pipelineModel.ts`, `PipelinePage.tsx`, `pipeline.css`, test). Thiết kế: `M03-01-pipeline-overview/Pipeline.dc.html`.

| Khối | Nguồn |
| --- | --- |
| KPI, "Cần chú ý" | `GET /layer2/overview` (`attention` giữ nguyên `kind`, link `/pipeline/runs/:runId`) |
| Bảng "Trạng thái module" | `GET /layer2/capabilities` → `module_statuses` (implementation/runtime/worker/production, `blocking_reason`, `required_action`) |
| "Năng lực theo route" | `GET /layer2/capabilities` → `modules` (`L2-M02` theo provider, `L2-M03` theo capability) |
| Sơ đồ | `GET /layer2/runs` (chỉ `is_latest_attempt`, tối đa 6 run) + `GET /layer2/runs/{id}/steps?page_size=200` cho từng run |
| Chính sách đang dùng | `policy_id`/`policy_version` của các run hiện hành |

Sơ đồ: lane "Bản ghi" = asset có bước L2-M02, lane "Tài liệu" = asset có bước L2-M03. Mỗi node gộp các bước cùng module trong lane (đang chạy > lỗi > thành công; chưa chạy thì lấy `runtime_status` của module). Cổng MANUAL vẽ trước module nào có `activation_mode = MANUAL` (M05–M07, M08). Khi không có run, hiện cả hai lane với trạng thái runtime.

Khác thiết kế (backend không có dữ liệu):
- Không có thẻ "Chính sách dự phòng" và `completion` (backend không công bố danh mục chính sách) — chỉ hiện chính sách run đang tham chiếu, số run và số cổng MANUAL.
- Cột "Production" là `production_status` thật (`PENDING_LIVE_EVIDENCE` → "Chờ bằng chứng live").
- Run có >200 bước: sơ đồ chỉ tổng hợp 200 bước đầu (có ghi chú trên màn).
- Lỗi `not-configured` từ overview/capabilities → trạng thái "Layer 2 runtime chưa bật" + lệnh `python src/scripts/dev_management.py` (nút sao chép).
- Legacy `Layer2OverviewPage` vẫn còn trong `features/layer2/Layer2Pages.tsx` (không còn route).

## 17. L5-M03-02 — Processing Runs (`/pipeline/runs`)

Code: `modules/pipeline/runs/` (`processingRunsModel.ts`, `ProcessingRunsPage.tsx`, `processingRuns.css`, test). Thiết kế: `M03-02-processing-runs/ProcessingRuns.dc.html`.

- Danh sách: `GET /layer2/runs?page_size=200` (mọi attempt), gom theo `root_run_id`; attempt hiện hành = `is_latest_attempt`. Poll theo `POLL.running`.
- Cột: tiến độ bước từ `step_counts`; module đang chạy từ `current_modules`; asset từ `completed/failed/in_progress_assets`; giai đoạn từ `workflow_phase`; deadline chỉ hiện cho run còn sống (`deadline_at`).
- Lệnh (role OPERATOR, `COMMAND_ROLES.runControl`, có Idempotency-Key): Hủy `POST /layer2/runs/{id}/actions/cancel` (không hỏi xác nhận); Retry (`REUSE_COMMITTED`) và Restart (`FROM_SCRATCH`, cảnh báo chi phí theo `asset_count`) qua hộp xác nhận; Xóa lineage `DELETE /layer2/runs/{id}` phải gõ lại 8 ký tự đầu run_id. Quy tắc bật/tắt: Hủy khi run còn sống, Retry khi FAILED/CANCELLED, Restart khi không còn sống. Sau retry/restart: toast + hàng lineage được highlight 2 giây và mở rộng.
- Dòng "M04 hoàn tất…" + nút "Mở cổng M05" (→ `/pipeline/stages`) chỉ hiện khi run SUCCEEDED ở phase `READY_FOR_ENTITY_RESOLUTION`, dùng `completion_label` của backend.

Khác thiết kế:
- Trạng thái dùng giá trị thật (`PLANNED` hiện "Xếp hàng"); không có dòng lỗi dưới badge (projection không có mã lỗi cấp run — xem chi tiết lỗi ở trang run).
- Công tắc "Hiển thị lịch sử replay": backend không đánh dấu lineage "replay"; công tắc bật = mở sẵn mọi attempt cũ và gắn nhãn REPLAY cho lineage có >1 attempt; tắt = mở từng lineage bằng mũi tên.
- Mã run chi tiết `/pipeline/runs/:runId` vẫn dùng trang cũ (`Layer2RunDetailPage`); `Layer2RunListPage` cũ không còn route.

## 18. L5-M03-03 — Chi tiết Processing Run (`/pipeline/runs/:runId`)

Code: `modules/pipeline/run-detail/` (`runDetailModel.ts`, `RunDetailPage.tsx`, `runDetail.css`, test) + hộp xác nhận dùng chung `modules/pipeline/runs/RunCommandDialog.tsx`. Thiết kế: `M03-03-run-detail/RunDetail.dc.html`.

| Khối | Nguồn |
| --- | --- |
| Header, meta, phase | `GET /layer2/runs/{id}` (poll `POLL.running` khi run còn sống, dừng khi kết thúc; toast khi vừa kết thúc) |
| Lưới bước / DAG / Asset | `GET /layer2/runs/{id}/steps` (đọc hết các trang 200, tối đa 15 trang → có cảnh báo cắt) + `GET /layer2/runs/{id}/assets` (loại asset) |
| Output, drawer bước | `GET /layer2/runs/{id}/outputs` (lọc theo `step_run_id`) |
| Tóm tắt chuẩn hóa | `GET /layer2/runs/{id}/outputs/{artifactId}/normalized-summary` (quét cả batch, có skeleton + lỗi) |
| Lệnh | cùng route với danh sách: cancel / retry / restart / xóa lineage (OPERATOR). Retry/restart điều hướng sang run mới; xóa về `/pipeline/runs`. |

Lưới bước: cột = module có bước (theo `pipeline_order`), hàng = asset, cuộn ảo (28 px/hàng); mỗi trạng thái có hình + glyph riêng; tooltip (node_key, state, attempt, output_count); "Chỉ bước lỗi" = FAILED/QUARANTINED/RETRY_WAIT. Drawer bước 560 px hiển thị `safe_error_code/message`, "bị chặn bởi" (nhảy sang bước chặn qua `blocked_by_step_run_id`), operation, activation_mode, attempt, fencing_token, checkpoint, effect_receipt, dependency_node_keys, output.

Khác thiết kế:
- Giai đoạn "Nhận manifest/Đọc nguồn/Chuẩn hóa/M05" suy ra từ số bước SUCCEEDED theo module; "M06/M07/M08" luôn là bước gạch nét ("mở rộng bằng replay").
- Meta: backend chỉ có `config_version_id` (không có số version cấu hình) nên hiển thị chip id; Revision lấy từ `revision`.
- DAG: tối đa 12 asset (ưu tiên asset lỗi/đang chạy), mũi tên theo `dependency_node_keys`, zoom 50–140%, minimap là lưới trạng thái thu nhỏ (không kéo khung nhìn).
- Cột "Upstream" của Output chỉ lấy `upstream_artifact_ids[0]`. Tóm tắt chuẩn hóa chỉ hiện top-10 field có INVALID (backend trả đủ `state_counts`).
- Run lịch sử có banner trỏ tới attempt hiện hành. `Layer2RunDetailPage` cũ không còn route (vẫn nằm trong `Layer2Pages.tsx`).

## 19. L5-M03-04 — Điều phối giai đoạn (`/pipeline/stages`)

Code: `modules/pipeline/stages/` (`stagesModel.ts`, `StagesPage.tsx`, `stages.css`, test). Thiết kế: `M03-04-stages/Stages.dc.html` (cùng nguồn cho "Stages Page 2": M07/M08, khóa, xác nhận).

Bốn giai đoạn M05 → M06 → M07 → M08, mỗi giai đoạn có A (điều kiện & chọn run), B (hành động), C (tiến độ trực tiếp):

| Giai đoạn | Readiness | Progress | Bắt đầu (OPERATOR, Idempotency-Key) |
| --- | --- | --- | --- |
| M05 | `/layer2/entity-resolution/readiness` | `/progress` | `/actions/start` `{run_ids}` (cần ≥ `minimum_sources`, mặc định 2) |
| M06 | `/layer2/semantic-enrichment/readiness` (model, bindings) | `/progress` | `/actions/start` `{run_ids, refresh_entity_resolution?}` |
| M07 | `/layer2/chunking-embedding/readiness` (policy, profiles) | `/progress` | `/actions/start`; nút phụ `/actions/build-index` |
| M08 | `/layer2/quality-review/readiness` (bundle, ngưỡng) | không có route riêng — dùng `items[].progress` | `/actions/start` |

- Lý do chưa sẵn sàng: `blocking_reason` được dịch bằng `reason_messages_vi` của `/layer2/capabilities` (nếu thiếu thì hiện mã).
- Khóa tab: giai đoạn n bị khóa khi giai đoạn n-1 chưa SUCCEEDED/đang chạy **và** không có run nào `ready`; mỗi run vẫn bị chặn theo `ready` của backend. Hộp xác nhận liệt kê các run đã chọn; sau khi gửi hiện toast `outcome` của backend, tiến độ lấy từ polling (`POLL.stageProgress`).
- M08: 9 pha (READ_RUN … PUBLISH) theo `phase` của tiến độ; cổng chất lượng + "Xem báo cáo" (→ `/quality`) từ `evaluation` của từng run; thanh ngưỡng từ `bundle.thresholds`.

Khác thiết kế (backend không có dữ liệu):
- M06: không có bộ đếm hạn mức/ngày ("còn 163/200") — backend chỉ công bố giới hạn (`daily_request_limit`…) và thống kê gọi của các run hiện có (`usage.calls/cache_hits/skipped_budget/failures`), nên hiển thị các số đó thay cho thanh hạn mức.
- "Thời gian đã chạy" bị bỏ; "Tốc độ" chỉ hiện khi M05 trả `records_per_minute`; "Ước tính còn lại" từ `estimate.remaining_seconds`.
- Bảng M05 không có cột `start_mode` (readiness M05 không trả); thay bằng `Resumable`.
- `Layer2EntityResolutionPage` cũ không còn route (các bảng governed collections của trang cũ không thuộc màn này).

## 20. G-04 — Sức khỏe hệ thống (`/monitoring/health`)

Code: `modules/monitoring/health/` (`healthModel.ts`, `HealthPage.tsx`, `health.css`, test). Thiết kế: `G-04-health/Health.dc.html`.

Mỗi thẻ có query riêng nên một endpoint 503 chỉ làm thẻ đó hiện `NotConfiguredState` (các thẻ còn lại vẫn chạy):

| Thẻ | Nguồn |
| --- | --- |
| Trạng thái tổng, Hạ tầng (DB / migration / broker) | `GET /health` (chấp nhận 503; poll 10 s) — nhãn "vì sao" dựng từ các check không đạt |
| Layer 2 runtime | `GET /layer2/capabilities` → `module_statuses` (configured, worker_ready, blocking_reason, required_action) |
| Lưu trữ & mã hóa L2 | `GET /layer2/platform-health` |
| Layer 3 | `GET /layer3/status` |
| Layer 4 | `GET /knowledge/capabilities` |
| Gemini (M06) / M07 dense | `readiness` của M06 (`model`) và M07 (`profiles.dense`) |

Sparkline: 20 lần đo `duration_ms` gần nhất, **chỉ lưu trong tab trình duyệt** (API không có lịch sử); mỗi lần polling thêm một mẫu.

Khác thiết kế (backend không có dữ liệu):
- Không có thanh "Usage hôm nay 37/200": backend chỉ công bố giới hạn (`requests_per_minute`, `daily_request_limit`, `max_calls_per_step`), không có bộ đếm trong ngày.
- Không có khối "Hàng đợi worker": không có API cấu hình/heartbeat của queue.
- Màn cũ `Layer2PlatformHealthPage` còn các lệnh có kiểm soát (reconciliation dry-run/ghi nhận, tạo backup manifest, restore drill) và danh sách publication artifacts; màn mới theo thiết kế không có các lệnh này nên chúng **không còn lối vào trên UI** (API vẫn còn). Cần quyết định có giữ trong màn Cài đặt/Audit không.

## 21. M03-06 — Cảnh báo & Lỗi (`/monitoring/alerts`)

Code: `modules/monitoring/alerts/` (`alertsModel.ts`, `AlertsPage.tsx`, `alerts.css`, test). Thiết kế: `M03-06-alerts/Alerts.dc.html`.

Backend **không có alert store**: màn tổng hợp cảnh báo từ các API trạng thái (như thiết kế ghi), mỗi cảnh báo có id ổn định:

| Cảnh báo | Nguồn / quy tắc |
| --- | --- |
| Bước L2 lỗi / chờ retry, bước bị chặn | `/layer2/runs` (attempt hiện hành FAILED, tối đa 4 run) + `/runs/{id}/steps`; gom theo (state, `safe_error_code`, module). Không có bước lỗi → "RUN_FAILED" |
| Run L1 validate/discover | `/runs`: chỉ **run mới nhất** của mỗi (nguồn, kind) và chỉ khi FAILED/PARTIAL (run cũ đã được run sau thay thế thì không còn cảnh báo) |
| Asset cách ly | `/layer2/overview.quarantined_assets` |
| Layer 3 | `/layer3/status`: `integrity_failures`, store không UP (NOT_CONFIGURED → neutral), `safe_error_codes` |
| Hạ tầng | `/health` check down/incompatible |
| Chưa cấu hình | `/layer2/capabilities` (module có `blocking_reason`), `/knowledge/capabilities` (runtime tắt / năng lực không AVAILABLE) |
| Chờ người xử lý | `/quality-review/review-items` (OPEN), `/candidates` (PENDING_APPROVAL/READY); candidate thiếu Business owner → cảnh báo (warning) |

Mức độ có hình + glyph riêng (vuông/tròn, nét liền/đứt). KPI, top-10 mã lỗi (không gồm hàng đợi review), donut theo module, 3 tab (Đang mở / Theo mã lỗi / Đã xử lý), drawer 560 px (mô tả, bằng chứng, correlation_id nếu có, dòng thời gian quan sát, "Ẩn 1 giờ", link hành động).

Lưu phía trình duyệt (`dp.control-plane.alerts.v1`): lần đầu/lần cuối **quan sát** (không phải thời điểm lỗi xảy ra), cảnh báo đã hết xuất hiện (giữ 24 giờ → tab "Đã xử lý"), cảnh báo đã ẩn 1 giờ. Chỉ ghi nhận khi mọi query đã tải xong, tránh cảnh báo nhấp nháy sang "Đã xử lý" lúc đang tải.

Khác thiết kế (backend không có dữ liệu):
- Không có cảnh báo hạn mức Gemini (backend không có bộ đếm trong ngày) và "Lần đầu/Lần cuối" là thời điểm quan sát của trình duyệt.
- "Mở Audit theo correlation ID" chỉ hiện khi cảnh báo có correlation_id (run L2 / health).
- Badge "Cảnh báo & Lỗi" trên sidebar vẫn tính từ `useShellData` (chưa dùng chung bộ quy tắc này).

## 22. M03-07 — Thực thể (M05) (`/outputs/entities`)

Code: `modules/outputs/entities/` (`entitiesModel.ts`, `EntitiesPage.tsx`, `entities.css`, test). Thiết kế: `M03-07-entities/Entities.dc.html`.

- Nguồn dữ liệu: `GET /layer2/entity-resolution/explorer/summary` (nguồn tham gia, đếm theo loại, quan hệ, vùng quyết định + lý do, phân bố kích thước, review, liên kết chéo nguồn) và `GET .../explorer/entities?entity_type&facet&q&offset&limit=24` (thẻ/bảng, "Tải thêm" theo `next_offset`, nối các trang đã tải).
- Trạng thái chỉ mục explorer (`status.state`): BUILDING → thanh tiến độ bước `done/total` + giây (poll 3 s), ERROR → thông báo lỗi + "Dựng lại", IDLE → hướng dẫn chạy M05 ở Điều phối giai đoạn, READY → toàn bộ nội dung (poll 60 s). Không có endpoint "dựng chỉ mục" riêng: nút "Dựng lại/Dựng ddựng chỉ mục/Làm mới" chỉ gọi lại `summary` (backend tự dựng khi được đọc).
- Thẻ thực thể dẫn tới `/outputs/entities/:id` (trang chi tiết cũ `M05EntityDetailPage` vẫn dùng).

Khác thiết kế:
- Bộ lọc "Chỉ đa nguồn / Đang review" thay bằng 4 facet của backend (chọn một): Gộp từ nhiều hồ sơ (`merged`), Được nhắc trong PDF (`in_documents`), Đang review (`review`), Bị chặn gộp nhầm (`conflicts`) — backend chỉ nhận một `facet` mỗi lần.
- Ghi chú "Auto-link theo điểm đang tắt (9000/7000 bp)" thay bằng câu mô tả chung (backend không công bố ngưỡng).
- Màn cũ `M05ResultsPage` còn các khối **không có trong thiết kế** và không còn lối vào: tab "Cần người duyệt" (danh sách cặp + duyệt APPROVE/REJECT qua `/entity-resolution/reviews/{id}/decision`), tab "Ngoài phạm vi ER" và khối "Xem thử vài kết quả tiêu biểu". Hàng đợi duyệt dự kiến thuộc Review Workspace (L5-M05-03).

## 23. M03-08 — Hồ sơ 360 (`/outputs/entities/:entityId`, `/outputs/documents/:assetId`)

Code: `modules/outputs/profile/` (`profileModel.ts`, `ProfilePage.tsx`, `profile.css`, test). Thiết kế: `M03-08-profile360/Profile360.dc.html`. Nhãn (role, lý do, vùng, xung đột) dùng lại `features/layer2/m05/labels.ts`.

| Khối | Nguồn |
| --- | --- |
| Ô tìm hồ sơ (combobox, nhóm Thực thể / Tài liệu) | `GET /layer2/semantic-enrichment/profiles/search?q=` (debounce 250 ms) → chuyển route |
| Thực thể: header, golden record, quan hệ (ego-network), thành viên, vì sao liên kết, near-miss, review | `GET /layer2/entity-resolution/explorer/entities/{id}` |
| Thực thể: làm giàu ngữ nghĩa, mentions trong tài liệu | `GET /layer2/semantic-enrichment/profiles/entities/{id}` (M06 tắt chỉ làm khối này hiện NotConfiguredState) |
| Tài liệu: tóm tắt, chủ đề, claims, mentions → thực thể | `GET /layer2/semantic-enrichment/profiles/documents/{assetId}` |

Sơ đồ ego: thực thể "vào" bên trái, "ra" bên phải (tối đa 4 mỗi phía), bấm node để mở hồ sơ của nó; danh sách đầy đủ + `total` ở bên dưới. Golden record có cảnh báo khi `distinct_values > 1`. Chỉ có dòng bằng chứng ngắn (không có toàn văn tài liệu).

Khác thiết kế (backend không có dữ liệu):
- Thẻ SLA ("KHÔNG ĐẠT") của ticket và khối "Policy references" của tài liệu: backend không có trường tương ứng → không dựng (không suy diễn từ `semantic_key`). Mỗi fact M06 hiện key, giá trị, disposition, provenance (`processors`, mặc định RULE) và số evidence.
- "Loại mention" trong bảng mentions của tài liệu: backend không trả loại; hiện dòng, giá trị/identifier và thực thể liên kết. Nút "Mở chunk set (M03-10)" → `/outputs/chunks`.
- Nút "Mở trong Review Workspace" → `/quality/review` (màn đó chưa được dựng).
- `M05EntityDetailPage` cũ không còn route; bố cục chi tiết cũ (collapse "Vì sao các hồ sơ là một", highlight ô trùng golden) được thay bằng các tab của thiết kế.

## 24. M03-09 Ngữ nghĩa — `/outputs/semantics`

Module: `modules/outputs/semantics/` (`semanticsModel.ts`, `SemanticsPage.tsx`, `semantics.css`, test). Nguồn thiết kế: `docs/design/layer5/M03-09-semantics/Semantics.dc.html`. Thay `M06ResultsPage` cũ trong router.

| Khối UI | Nguồn dữ liệu |
|---|---|
| Banner Rule+model / RULE_ONLY, KPI, heatmap Loại × Disposition, top 12 semantic_key, donut tier, Policy M06 | `GET /layer2/semantic-enrichment/summary` (`model`, `by_disposition`, `by_kind_disposition`, `by_semantic_key`, `by_tier`, `policy`), poll 30 s |
| Bảng kết quả + lọc loại / disposition / semantic_key / chủ thể, phân trang 50 | `GET /layer2/semantic-enrichment/artifacts?kind&disposition&key&subject&offset&limit=50` (lọc phía server) |
| Drawer chi tiết (giá trị object → JSON, chi tiết, reason_codes, evidence, linked_entity) | từ chính hàng đã tải (không gọi thêm) |

Khác thiết kế:
- Ô "Tìm chủ thể": backend lọc theo `subject_id` chính xác (Enter hoặc blur), không tìm chuỗi con theo mã hiển thị như mẫu (KH-004812…).
- Donut tier chỉ hiện khi summary có `by_tier`; heatmap/KPI dùng số thật thay cho số cố định 1.553 của mẫu.
- Ngưỡng SLA lấy từ `policy.first_response_sla` (mọi khóa), không cố định "30 phút".
- Cột "Tạo lúc" chỉ hiện giờ:phút; "Điểm" = `score_bp/100 %`. Tier của từng hàng chỉ có khi nằm trong `details`.
- Khởi chạy / tiến độ M06 (StartCard, ProgressCard của trang cũ) không còn ở đây: đã nằm ở Điều phối giai đoạn (§19). Hồ sơ 360 (§23) thay panel hồ sơ cũ.

## 25. M03-10 Chunks & Tìm kiếm — `/outputs/chunks`

Module: `modules/outputs/chunks/` (`chunksModel.ts`, `ChunksPage.tsx`, `chunks.css`, test). Nguồn thiết kế: `docs/design/layer5/M03-10-chunks/Chunks.dc.html`. Thay `M07ResultsPage` cũ trong router.

| Khối UI | Nguồn dữ liệu |
|---|---|
| 7 KPI, histogram số chunk/tài liệu, thẻ A (SPARSE_BM25) / B (DENSE_FLOAT32_L2), profile dense | `GET /layer2/chunking-embedding/summary` (`chunks_per_document`, `embedding_sets`, `profiles`), poll 30 s |
| Danh sách tài liệu (tìm theo tên, tối đa 200) | `GET /layer2/chunking-embedding/documents?q&offset&limit=200` |
| Chunk set: nhãn, từng chunk (dòng P/O/D, header ngữ cảnh, coverage), Exclusions | `GET /layer2/chunking-embedding/chunk-sets/{chunk_set_id}` |
| Tìm kiếm minh họa LEXICAL/DENSE/HYBRID, unknown_terms, matched_terms, điểm lex/dense | `GET /layer2/chunking-embedding/search?q&mode&limit=10` |

Khác thiết kế:
- DENSE/HYBRID khóa theo `profiles.dense.ready` + có embedding set dense; sau lần tìm đầu thì theo `available_modes` của backend. Lý do hiển thị lấy từ `reason_message` hoặc `profiles.dense.reason` (không cố định "thiếu bge-m3").
- Không tự tìm khi mở trang (mẫu điền sẵn truy vấn); chỉ tìm khi Enter / bấm Tìm. Thanh điểm lex/dense chuẩn hoá theo điểm cao nhất của kết quả (BM25 không nằm trong 0–1).
- Chip "oversized · lý do" / "under_min · lý do": backend chỉ có cờ `oversized` (không có lý do), `under_min_reason` có.
- Nhãn `policies`, `topics`, `claims` hiện khi chunk set có; thẻ A/B hiện cảnh báo khi chưa có embedding set tương ứng.
- Nút khởi chạy / dựng chỉ mục của trang M07 cũ nằm ở Điều phối giai đoạn (§19).

## 26. M05-01 Quality Dashboard — `/quality`

Module: `modules/quality/dashboard/` (`qualityModel.ts`, `QualityPage.tsx`, `quality.css`, test). Nguồn thiết kế: `docs/design/layer5/M05-01-quality/Quality.dc.html`. Thay `M08ResultsPage` cũ trong router.

| Khối UI | Nguồn dữ liệu |
|---|---|
| Danh sách run (mỗi root run lấy báo cáo mới nhất, tối đa 4): gate, gauge điểm, mean, completeness, manifest, document_gates | `GET /layer2/quality-review/reports` rồi `GET /layer2/quality-review/reports/{id}` cho từng báo cáo |
| Tên run | `GET /layer2/quality-review/readiness` (`source_display_name`); thiếu thì `Run <8 ký tự>` |
| Ma trận rule × run | `rule_summary` của báo cáo chi tiết, danh sách rule từ `readiness.bundle.rules` (hoặc `bundle.rules` của báo cáo) |
| Điểm theo dimension | trung bình `documents[].dimension_scores` (bp → thang 100) |
| Kết quả theo nguồn xử lý, Chờ liên kết chéo nguồn | cộng `documents[].by_processor` / `cross_source_pending` |
| Lịch sử báo cáo (30 gần nhất), Bundle + ngưỡng, drawer rule | danh sách reports, `readiness.bundle` (`thresholds`) |
| Badge "N kết quả chờ duyệt" | `GET /layer2/quality-review/review-items?state=OPEN&limit=1` (`counts.OPEN`) |

Khác thiết kế:
- Số kết quả chờ duyệt là tổng toàn hệ thống (header), không tách theo từng run như mẫu: API review-items không lọc theo run.
- Dimension: mỗi run một thanh (thanh đặc / vằn xen kẽ), không cố định "MongoDB" / "Google Drive"; tên lấy từ nguồn của run.
- "Chờ liên kết chéo nguồn": mô tả chung, không nêu "QR-017" cố định.
- Link "Xem báo cáo" → `/quality/reports/:id` và "Xem manifest" → `/catalog/manifests/:id`: hai màn này chưa dựng (đang là Pending).
- Chỉ hiện tối đa 4 run gần nhất để giới hạn số request; lịch sử báo cáo hiện đủ.
- Ngưỡng 80% / 95% lấy từ bundle, không cố định.

## 27. M05-02 Báo cáo chất lượng — `/quality/reports/:reportId`

Module: `modules/quality/report/` (`reportModel.ts`, `QualityReportPage.tsx`, `report.css`, test). Nguồn thiết kế: `docs/design/layer5/M05-02-quality-report/QualityReport.dc.html`. Thay trang giữ chỗ trong router; Quality Dashboard (§26) link tới đây.

| Khối UI | Nguồn dữ liệu |
|---|---|
| Header (gate, run_score_bp, mean_score_bp, evaluated_at, policy_id, link Manifest/Run), Đầu vào đã chấm, manifest_stats | `GET /layer2/quality-review/reports/{reportId}` (`input`, `manifest_stats`, ...) |
| Tên run trong tiêu đề | `GET /layer2/quality-review/readiness` (`source_display_name`); thiếu thì `Run <8 ký tự>` |
| Tab Đơn vị (lọc gate, điểm có vạch 80/95 từ `thresholds`) | `documents[]` của báo cáo, sắp theo điểm tăng dần (xấu nhất trước) |
| Drawer 720px: dimension_scores + rule của đơn vị (mở rộng measures / failures / proof) | `GET /layer2/quality-review/reports/{id}/documents/{assetId}` |
| Tab Rule cấp run | `run_rules` + `receipt_rules` |
| Tab Tổng hợp rule | `rule_summary` × `bundle.rules` |

Khác thiết kế:
- Bảng đơn vị hiện toàn bộ `documents` của báo cáo (backend không phân trang), không có chú thích "mẫu"; số đếm là số thật.
- `manifest_stats`, `input` và danh sách `embedding_sets` hiện theo khóa/giá trị backend trả, không cố định 5 ô như mẫu.
- Số failure hiển thị theo backend (`failures` có thể ít hơn `failure_count`; có dòng "Hiển thị n/N failure").
- Nút "Chạy lại M08" → `/pipeline/stages`; không có hành động chạy trực tiếp ở trang này.
- "Manifest v2 →" → `/catalog/manifests/:id` (màn M04-02 chưa dựng).

## 28. M05-03 Review Workspace — `/quality/review`

Module: `modules/quality/review/` (`reviewModel.ts`, `ReviewPage.tsx`, `review.css`, test). Nguồn thiết kế: `docs/design/layer5/M05-03-review/Review.dc.html`. Thay trang giữ chỗ; đây cũng là nơi dùng lại hàng đợi duyệt APPROVE/REJECT của M05 mà trang Thực thể (§22) đã bỏ.

| Khối UI | Nguồn dữ liệu |
|---|---|
| Hàng đợi **Liên kết thực thể (M05)**: danh sách cặp, hai bên A/B (trích đoạn tài liệu, giá trị, thực thể hiện tại), giá trị khớp | `GET /layer2/entity-resolution/explorer/reviews?status&limit=100` (`sides`, `matched`, `reason_codes`, `status`, `decision`, `counts`) |
| Quyết định M05 (ghi chú bắt buộc) | `POST /layer2/entity-resolution/reviews/{id}/decision` `{action, note}` (OPERATOR / REVIEWER) |
| Hàng đợi **Kết quả ngữ nghĩa (M08/M06)**: danh sách, giá trị, mã lý do, điểm | `GET /layer2/quality-review/review-items?state&limit=100` (`counts`, `effects`), poll 3 s khi còn effect PENDING, 15 s còn lại |
| Dòng bằng chứng từ M04 (tô đậm trích dẫn của mô hình) | `GET /layer2/quality-review/review-items/{id}` (`evidence[].text`, `reading_order`, `support_role`) |
| Quyết định M08 (lý do bắt buộc), Đối soát lại | `POST …/review-items/{id}/decision` `{action, reason}` (REVIEWER / DATA_STEWARD); `POST …/reconcile` khi `effect_state = FAILED` |

Phím tắt J/K chuyển mục, A chấp nhận, R bác bỏ, E bật/tắt bằng chứng (chỉ nhận khi tiêu điểm nằm trong vùng làm việc, không nhận khi đang gõ ghi chú). Cặp `SAME_ENTITY` chỉ được từ chối (backend không hỗ trợ duyệt gộp). Lỗi `L2-M05-REVIEW-STALE` / `…ALREADY-DECIDED` hiện banner và nút "Tải lại danh sách".

Khác thiết kế:
- Bộ đếm "Hôm nay bạn đã duyệt N mục" chỉ đếm trong phiên trình duyệt này (backend không có thống kê theo ngày); không có thanh tiến độ mục tiêu 50.
- Hàng đợi liệt kê tối đa 100 mục đầu (backend phân trang theo offset; chưa có "tải thêm"); số tổng lấy từ `total`/`counts`.
- Thẻ "Độ tin cậy" / "từ khóa khớp" của M08: backend không có → thay bằng `decision_score`, `support_coverage`, số `reason_codes`. Khối "Trích dẫn của mô hình" chỉ hiện khi `value_details.quote` có.
- Bảng "Chờ duyệt" và số liệu bên M08 lấy từ cùng `review-items`; trạng thái quyết định M05 hiển thị `decision.action/actor/note` (backend không trả `rows` requirements/created/relations_created cho cặp đã quyết định trong danh sách).
- Thiếu role (`m05ReviewDecision` và `m08ReviewDecision`) → trạng thái "Bạn không có quyền duyệt" thay vì tải danh sách.
- Mục đã quyết định là bất biến; không có hành động hoàn tác.

## 29. M04-01 Data Catalog — `/catalog`

Module: `modules/catalog/overview/` (`catalogModel.ts`, `CatalogPage.tsx`, `catalog.css`, test). Nguồn thiết kế: `docs/design/layer5/M04-01-catalog/Catalog.dc.html`. Thay trang giữ chỗ M04-01.

| Khối UI | Nguồn dữ liệu |
|---|---|
| 4 KPI (scope, manifest hiện hành, entry, omission), scope cards, lịch sử manifest | `GET /catalog/manifests` (`items[].versions/current/head/layer3_head`, `totals`, `layer3`) |
| KPI "Đồng bộ Layer 3" | `GET /layer3/status` (capability + `store_health` → `store n/m UP`) |
| Entry theo nhóm + omission của từng scope | `GET /layer2/quality-review/manifests/{current.manifest_id}` (`groups[].count`, `omissions.count`), mỗi scope một request |
| Link báo cáo gốc / manifest / lineage / truy vấn | `/quality/reports/:id`, `/catalog/manifests/:id`, `/catalog/lineage?scope=`, `/catalog/query?scope=` |

Khác thiết kế:
- Cột "Checksum" của lịch sử manifest được thay bằng "Gate · điểm": `/catalog/manifests` không trả checksum từng phiên bản (chỉ có ở chi tiết manifest).
- Scope card thêm chip trạng thái head Layer 3 (`layer3_head.status`, version, "lệch L2" khi `manifest_id` khác head Layer 2); khi không đủ quyền / chưa bật Layer 3 chip nói rõ thay vì ẩn.
- Phân nhóm entry chỉ hiện nhóm có `count > 0` và nhãn tiếng Việt cố định cho 6 nhóm đã biết; nhóm lạ hiện nguyên mã. Nếu không đọc được manifest, hiện tổng `entries` từ catalog và ghi chú.
- "Truy vấn scope này" là link tới `/catalog/query?scope=…` (màn M04-05 chưa dựng; mẫu chỉ hiện toast). "Xem manifest" / "Lineage" cũng trỏ tới màn chưa dựng (M04-02, M04-03).
- Lịch sử manifest sắp theo `evaluated_at` mới nhất trước, trộn mọi scope; phiên bản là head của scope được đánh dấu CURRENT.

## 30. M04-02 Chi tiết Manifest — `/catalog/manifests/:manifestId`

Module: `modules/catalog/manifest/` (`manifestModel.ts`, `ManifestPage.tsx`, `manifest.css`, test). Nguồn thiết kế: `docs/design/layer5/M04-02-manifest/Manifest.dc.html`. Thay trang giữ chỗ M04-02; Data Catalog (§29) và Báo cáo chất lượng (§27) link tới đây.

| Khối UI | Nguồn dữ liệu |
|---|---|
| Tiêu đề, manifest_id / logical_id, lifecycle, completeness, head rev, niêm phong (6 giá trị, sao chép), quality_report_id | `GET /layer2/quality-review/manifests/{id}` |
| Tên nguồn trong tiêu đề | `GET /catalog/manifests` (`source_display_name` theo `scope_key`); thiếu thì dùng `scope_key` |
| Sơ đồ định tuyến sang Layer 3 (Sankey) | `groups[].count` + `omissions.count`; bảng group → store là hằng số trong `manifestModel.ts` |
| Tab Nhóm entry (mở/đóng, tìm trong nhóm đang mở) | `groups[].entries` (backend trả tối đa 50 entry mỗi nhóm) |
| Tab Omission | `omissions.count`, `by_reason`, `items` (tối đa 100 dòng) |
| Tab JSON | projection dựng từ chính response (niêm phong, đếm nhóm, omission), không kèm entry |

Bảng định tuyến group → store (lấy từ `layer3/materialization.py` và các `materialize_route`): NORMALIZED_RECORDS / NORMALIZED_TEXT / SEMANTIC_ARTIFACTS → L3-M01; ENTITY_RESOLUTION → L3-M01 + L3-M03 (đồ thị); CHUNK_SETS / EMBEDDING_SETS → L3-M02; mọi nhóm đều ghi nhận ở L3-M04 (catalog/lineage). Gateway không có route trả định tuyến thực tế của từng manifest, nên đây là bảng cố định theo mã nguồn, không phải trạng thái receipt.

Khác thiết kế:
- Mẫu cho SEMANTIC_ARTIFACTS đi cả L3-M03; theo mã nguồn chỉ ENTITY_RESOLUTION đi đồ thị nên bản này không vẽ nhánh đó.
- Độ rộng dải co theo tổng entry để sơ đồ không quá cao (hệ số tối đa 0,13 px/entry như mẫu; tối thiểu 2 px).
- Danh sách entry chỉ có tối đa 50 entry/nhóm; chân bảng ghi rõ giới hạn. Thông báo "(mẫu)" của thiết kế được thay bằng số thật.
- "head rev … · is_current" lấy từ `head`; manifest không còn là head hiện ghi "không phải head".
- Cột Asset lấy từ `source[].display_name`, "— (cấp run)" khi không có nguồn.
- Nút sao chép dùng `navigator.clipboard` (bỏ qua lỗi nếu trình duyệt chặn); thông báo không tự tắt, bấm Đóng.

## 31. M04-03 Lineage — `/catalog/lineage`

Module: `modules/catalog/lineage/` (`lineageModel.ts`, `LineagePage.tsx`, `lineage.css`, test). Nguồn thiết kế: `docs/design/layer5/M04-03-lineage/Lineage.dc.html`. Thay trang giữ chỗ M04-03; Data Catalog (§29) link tới đây qua `?scope=`.

| Khối UI | Nguồn dữ liệu |
|---|---|
| Form (anchor_kind, anchor_id, hướng, độ sâu), nút Truy vết | `POST /layer3/lineage` `{anchor_kind, anchor_id, direction, depth}` (đọc, không cần Idempotency-Key) |
| Neo mặc định | `GET /catalog/manifests`: manifest hiện hành của scope (`?scope=`) hoặc scope đầu tiên → `m08-manifest:<id>@<version>`; `?anchor=` / `?kind=` ghi đè |
| Đồ thị (node theo cột loại, cạnh có nhãn kind, BROKEN đỏ nét đứt, REVOKED xám chấm, required đậm hơn) | `nodes`, `edges` của kết quả; bố cục tính ở client |
| Thanh trạng thái (status, completeness, node/cạnh, lượt đọc, `missing_links`, chạm giới hạn) | `status`, `completeness`, `budget`, `missing_links` |
| "Mở rộng thêm" | `next_cursor` → gọi tiếp với `cursor`, gộp node/cạnh vào đồ thị hiện tại |
| Xem nhanh node (state, checksum, safe_metadata, cạnh vào/ra bấm để nhảy, link mở manifest/nguồn) | node đã tải trong kết quả |

Khác thiết kế:
- Độ sâu là `depth` 1–4 bước (backend `LineageTraceRequest.depth`), không phải `max_edges` 1–12 (cố định 12 phía gateway).
- Bỏ phần "Ghim manifest (PINNED_MANIFEST)": L3-M04 lineage chạy theo cả tổ chức, `scope_key` chỉ để ghi audit, nên ghim không đổi kết quả.
- Bỏ minimap. "Vừa khung" chọn mức zoom lớn nhất còn vừa ~1000 px chiều ngang (6 mức 50–150%).
- Cột bố trí theo loại node thật của backend: `L1_MANIFEST → SOURCE_REFERENCE → L2_RUN → EVIDENCE → ARTIFACT → MANIFEST → CATALOG_OBJECT → STORE_OBJECT`; chỉ hiện cột có node. Đầu mút không nằm trong catalog (`catalogued = false`, ví dụ `l3:<store>:<group>:…`) vẫn vẽ và ghi "ngoài catalog".
- Hướng cạnh theo backend: `from_id` dẫn xuất từ `to_id`; trong panel "vào" = node này dẫn xuất từ đầu kia, "ra" = đầu kia dẫn xuất từ node này.
- Trạng thái "Lineage read chưa mở qua gateway" của mẫu chỉ hiện khi API trả lỗi NOT_CONFIGURED (503); route thật đã có nên mặc định chạy được. Status `NOT_FOUND` hiện "Không tìm thấy neo"; `NOT_READY` / `DENIED` / `FAILED` hiện nhãn tiếng Việt tương ứng.
- Không tự truy vết khi chưa có neo; ô anchor_id chấp nhận Enter. ARTIFACT/EVIDENCE/ENTITY không có trang đích để mở nên panel không có link cho chúng.

## 32. M04-04 Đồng bộ Layer 3 — `/catalog/storage`

Module: `modules/catalog/storage/` (`storageModel.ts`, `StoragePage.tsx`, `storage.css`, test). Nguồn thiết kế: `docs/design/layer5/M04-04-storage/Storage.dc.html`. Thay trang giữ chỗ M04-04 (link "Đồng bộ Layer 3" từ Catalog / Command Center).

| Khối UI | Nguồn dữ liệu |
|---|---|
| Banner capability, 4 thẻ store (health), 5 KPI + sparkline, mã lỗi an toàn | `GET /layer3/status` (`capability`, `store_health`, `queue_depth`, `retryable_jobs`, `integrity_failures`, 2 độ trễ, `safe_error_codes`), poll `POLL.health` |
| Chọn scope_key | `GET /catalog/manifests` (`items[].scope_key`) |
| Gửi lệnh resync (mode, reason_code, scope_key, manifest_id) → hộp xác nhận theo mode → kết quả | `POST /layer3/resync` (OPERATOR, `Idempotency-Key` tự sinh) trả `{resync_id, state, safe_error_code}` |

Khác thiết kế:
- Sparkline là lịch sử đo của riêng tab trình duyệt này (tối đa 20 điểm, mỗi lần poll thêm một điểm); backend không lưu chuỗi thời gian.
- Backend không có route theo dõi tiến trình resync: kết quả hiện đúng `state` mà lệnh trả về (thường `ACCEPTED`), không có chuyển động giả ACCEPTED → RUNNING → COMPLETED như mẫu. Kết quả cuối xem ở số liệu trạng thái bên trên và Audit theo `resync_id`.
- `scope_key` là tuỳ chọn (backend cho phép bỏ trống = toàn bộ tổ chức); mẫu bắt buộc chọn. Danh sách scope lấy từ catalog thật, không cố định hai scope.
- `reason_code` là danh sách gợi ý 3 giá trị của mẫu (backend nhận mọi chuỗi 1–128 ký tự).
- Không hiện `Idempotency-Key` trên form (khóa sinh ngay khi gửi); hộp xác nhận ghi chú lệnh có khóa riêng.
- Nội dung mô tả store (PostgreSQL / pgvector / Neo4j …) là hằng số theo mã nguồn cho L3-M01…M04; khóa lạ trong `store_health` vẫn hiện, không có mô tả. Mô tả mã lỗi chỉ có cho 3 mã đã biết, mã khác hiện câu chung.
- Thiếu quyền xem (403) hoặc runtime catalog chưa bật (503) hiện trạng thái riêng; vai trò không có OPERATOR vẫn xem được nhưng nút gửi bị khóa kèm giải thích.

## 33. M04-05 Knowledge Query — `/catalog/query`

Nguồn thiết kế: `docs/design/layer5/M04-05-query/Query.dc.html`. Code: `src/frontend/management-web-app/src/modules/catalog/query/`.

| Khối | Dữ liệu thật |
|---|---|
| Năng lực L4 | `GET /knowledge/capabilities` → `snapshot.capabilities[*].{state,maturity}`, `observed_at`, `runtime_enabled` |
| purpose | Hợp các `purposes` của policy đang `active` (`GET /governance/access-policies`); không đọc được thì ô nhập tự do |
| scope_keys / ghim snapshot | `GET /catalog/manifests`; PINNED lấy `manifest_id / version / checksum` từ `layer3_head` của scope (đúng manifest L4 sẽ gắn) |
| Chạy truy vấn | `POST /knowledge/query` (body `KnowledgeQueryV1`: `request_id` UUID sinh ở client, `organization_id` từ `principal` của capabilities, `deadline` = now + 30 s) |
| Kết quả / Bằng chứng / Trích dẫn / JSON | `GovernedKnowledgeResponseV1` thật: `status`, `warnings`, `policy_decision`, `snapshot_bindings`, `masked_fields`, `results`, `evidence`, `citations`, `next_cursor` |
| Trang kế | gửi lại cùng form kèm `cursor`, nối `results`, gộp trùng evidence/citation |

Lệch so với mẫu (đã cân nhắc):
- Các bước "Kiểm tra policy → Lập kế hoạch → Truy xuất → Hợp nhất" trong mẫu chỉ minh họa; L4 không báo tiến độ nên bỏ, thay bằng thanh thời gian đã dùng / deadline 30 s và nút **Hủy** (abort request).
- Thời gian phản hồi (`ms`) đo ở trình duyệt; mẫu để số cố định.
- Lịch sử 10 truy vấn chỉ giữ trong phiên (không có API lưu); chọn lại một dòng chỉ phục hồi chế độ và text.
- Khối "Policy từ chối" lúc `L4_ACCESS_DENIED` chỉ hiện purpose/chế độ đang gửi và link sang Trung tâm chính sách; backend không trả `rule` (envelope an toàn chỉ cho `field/dependency/capability/retry_after_seconds`).
- Bảng lỗi mở rộng ra toàn bộ `SafeErrorCode` của L4 (thêm POLICY_UNAVAILABLE, SNAPSHOT_REVOKED, PIN_STALE, CURSOR_INVALID, FILTER_UNSUPPORTED, EVIDENCE_GAP, AUDIT_UNAVAILABLE, INTERNAL_ERROR); mã lạ vẫn hiện kèm `correlation_id`.
- Bộ lọc `IN` nhập các giá trị cách nhau dấu phẩy; mỗi dòng phải đủ field + value. Không khóa chế độ theo năng lực (L4 tự trả `warnings`/`L4_STORE_UNAVAILABLE`).
- Chip `decision_id`, `policy`, `policy_checksum`, `masked_fields`, `receipt_id` lấy từ response, không còn chuỗi cố định.
- Link từ Catalog "Truy vấn scope này" (`?scope=`) chọn sẵn scope.
- Quyền: OPERATOR/AUDITOR/DATA_STEWARD/REVIEWER (cầu nối gateway); thiếu quyền (403) hoặc L4 tắt (503) hiện trạng thái riêng. Chưa chạy với API thật.

Khung "Query Page 2" (27g–27n, 8 trạng thái lỗi L4: 401, 403, 400, 422, 429, 503×2, 504) dùng chung bảng `ERRORS` của §33; test `L4 error states` phủ cả 8 mã. Lệch: mẫu ghi cứng "chờ khoảng 12 giây (Retry-After)" cho 429, bản thật chỉ nói "chờ theo Retry-After" vì client chưa đọc `retry_after_seconds`.

## 34. M06-01 Policy Center — `/governance/policies`

Nguồn thiết kế: `docs/design/layer5/M06-01-policies/Policies.dc.html`. Code: `src/frontend/management-web-app/src/modules/governance/policies/`.

| Mục trong danh mục | Dữ liệu thật |
|---|---|
| Truy cập dữ liệu (L4-M08) — mỗi policy một mục | `GET /governance/access-policies`: hiệu lực (timeline), `purposes`, `grants`, `obligations`, `store_access.role_mappings`, `checksum`, `state` |
| M04 · Chuẩn hóa | `GET /layer2/normalization/policies` + `/assignments` |
| M05 · Entity Resolution | `GET /layer2/entity-resolution/policies`, `/assignments`, `/promotions`, `/gold-fixtures` |
| M06 · Ngữ nghĩa | `policy` của `GET /layer2/semantic-enrichment/summary` |
| M07 · Chunking | `policy` của `GET /layer2/chunking-embedding/readiness` |
| M08 · Quality bundle | `bundle` của `GET /layer2/quality-review/readiness` |
| Retention / legal hold | Không gọi API: `NotConfiguredState` `L3_RETENTION_OUT_OF_SCOPE` (đúng mẫu) |

Lệch so với mẫu:
- Nhóm **Workflow policy** (`thesis-m01-m08-v1` / `m07` / `m06`) **bỏ**: backend không có API danh mục workflow policy (chỉ có `policy_id@version` trên từng run, đã hiện ở Processing Runs).
- Nhóm Layer 2 dựng bằng bộ hiển thị **chung** (giá trị đơn → bảng khóa/giá trị, danh sách chuỗi → chip, danh sách đối tượng → bảng tối đa 7 cột) thay cho bố cục cố định từng module, vì phản hồi các route này không có schema cố định; nội dung đúng như backend trả. Mục chỉ gọi API khi được chọn (không tải sẵn cả 10 route).
- Tab JSON bỏ mọi khóa trông như bí mật (`secret/password/credential/api_key/authorization/private_key`), nút "Sao chép JSON" dùng clipboard của trình duyệt.
- "Hôm nay" trên timeline hiệu lực lấy theo thời điểm tải dữ liệu (không dùng giờ giả).
- M06/M07/M08 chưa ghim policy hoặc chưa có bundle → trạng thái "Chưa có policy để hiển thị"; nguồn chưa bật (503) hoặc thiếu quyền (403) hiện trạng thái riêng, các nhóm khác vẫn xem được.
- Các khối tiêu đề, ví dụ "trước → sau che" của obligations và "Ánh xạ vai trò → quyền store" lấy từ `obligations[*]` và `role_mappings` thật; cột "Ví dụ trước → sau che" **bỏ** (không có dữ liệu).
- Router: không còn route nào dùng placeholder `Pending`, đã gỡ hàm này.

## 35. M07-01 Audit & Activity — `/audit`

Nguồn thiết kế: `docs/design/layer5/M07-01-audit/Audit.dc.html`. Code: `src/frontend/management-web-app/src/modules/monitoring/audit/`. Thay `AuditPage` cũ của `features/operations`.

| Khối | Dữ liệu thật |
|---|---|
| Danh sách, biểu đồ, chip nguồn | `GET /audit` (`useInfiniteQuery`, `page_size=200`, cursor "Tải thêm sự kiện cũ hơn"); `sources` → chip trạng thái từng layer |
| Preset 1 giờ / 24 giờ / 7 ngày | tham số `since` (mốc = lúc tải/làm mới) |
| Lọc Layer | tham số `layer` (L1/L2/L4) gửi lên máy chủ |
| Lọc Actor / Action / Kết quả, ô tìm, chọn cột biểu đồ | lọc **phía trình duyệt** trên các trang đã tải; tuỳ chọn lấy từ chính dữ liệu |
| Bấm mã correlation | đặt `correlation_id` (lọc ở máy chủ, có chip bỏ lọc); `?correlation_id=` / `?resource=` / `?layer=` trên URL cũng được nhận (link từ Alerts) |
| Hàng → drawer "Correlation trace" | `GET /audit?correlation_id=…` sắp theo thời gian, offset so với sự kiện đầu |
| Xuất CSV | tải file thật từ các sự kiện đang hiển thị (đủ cột, escape dấu nháy) |

Lệch so với mẫu:
- Layer chỉ có **L1 / L2 / L4** (L3 không công bố audit → chip "không công bố audit"; L5 không có nguồn). Mẫu có L3/L5 và 76 sự kiện giả.
- Sự kiện L2 **không có `correlation_id`**: hàng đó mở drawer chỉ với chính sự kiện đó và ghi chú "không nối được sang layer khác". Chuỗi xuyên layer thật chỉ nối được L1 ↔ L4.
- Ô tìm lọc trên các trang đã tải (correlation/resource/action/actor/request). Nếu không thấy, nút "Tra … như correlation_id trên máy chủ" gửi bộ lọc đó lên API.
- Khung biểu đồ phụ thuộc preset: 1 giờ = 12 cột 5 phút, 24 giờ = 24 cột 1 giờ, 7 ngày = 14 cột nửa ngày; màu theo nhóm kết quả (thành công / đã nhận / thất bại / khác) suy từ chuỗi `outcome`.
- Bảng hiện tối đa 100 dòng mới nhất sau lọc (số "x / y" nêu rõ); xuất CSV xuất toàn bộ y dòng đã tải.
- Cột "Tài nguyên" dùng `resource` (không có `resource_kind` trong ô); `resource_kind`, `module`, `request_id`, `audit_id` hiện trong drawer. L4 lưu vòng đệm 500 sự kiện, mất khi restart (ghi ở §28 ở trên).
- Thiếu quyền (403) / nguồn chưa bật (503) hiện trạng thái riêng.

## 36. Dọn dẹp frontend, cô lập module, a11y, bundle (25/11)

Phạm vi: chỉ frontend `src/frontend/management-web-app`; không đụng backend.

| Việc | Kết quả |
|---|---|
| Xóa code cũ | Xóa 31 file không còn route trong `src/features/*` (Dashboard, Layer2Pages, QualityPages, EntityResolution*, PlatformHealth, m05/m06/m07/m08 cũ, OperationalPages, ConnectorAssetExplorer, RunStatusPanel, layer2Reasons) cùng test. Giữ lại thứ router/module còn import: `ConnectorDetailPage`, `NormalizationPage`, `M04OutputPage` (đặc tả bảo bỏ hai trang sau, chưa xóa vì còn route) và các model. Test hỏng `M08Pages.test.tsx` được xử lý bằng việc xóa cùng trang. |
| Cô lập module (README quy tắc 9) | Rule `no-restricted-imports` trong `eslint.config.js`, sinh theo thư mục `src/modules/*`: module không import module khác, không import `src/features`. Đã dời về `shared/`: `shared/api/failure.ts` (`failureOf`, `describeCommandFailure`), `shared/format.ts` (`fmt`), `shared/api/layer3Summary.ts`, `shared/api/entityCard.ts`, `shared/labels/entityLabels.ts`, `shared/connectors/connectorsModel.ts`, `shared/ui/connectors/*` (ConnectorLogo + icon data), `shared/styles/{processingRuns,entities,quality,semantics}.css`. |
| Alerts và Health | Là màn tổng hợp nên trước đây mượn model của Pipeline/Sources. Nay có feed riêng với schema lỏng và query key riêng: `monitoring/alerts/alertsFeeds.ts`, `healthQueries.semantic/chunking`. Hệ quả: mở Alerts sau Pipeline gọi lại các route đó một lần nữa (không dùng chung cache). |
| Code splitting | Mọi màn trong `router.tsx` dùng `lazy` của React Router. Chunk chính 2,04 MB → 784 KB (gzip 253 KB); recharts/@xyflow chỉ tải ở màn dùng. |
| a11y | `src/test/accessibility.test.tsx` chạy axe trên 31 route × 2 trạng thái (503 và 200 rỗng), bỏ `color-contrast` (jsdom không đo được). Đã sửa các lỗi thật: `role=row` thiếu ô/parent (Settings, Audit, Quality, Semantics, Sources, Assets, Runs), `aria-label` trên phần tử không role (Alerts, Connector), progressbar thiếu tên (Stages), trang chi tiết ở trạng thái lỗi/đang tải không có `h1` (Run, Source, Profile, Connector → `h1.dp-sr-only`). |
| e2e | `e2e/management.spec.ts` viết lại theo route mới (smoke 23 màn + redirect + connector + wizard + 404, axe, không có request ghi). Bỏ `scripts/run-e2e.mjs` (script cũ gắn với `/dashboard` và thư mục `integration/` đã xóa); `npm run test:e2e` = `playwright test`; kết quả vào `test-results/`. **Chưa chạy** vì cần khởi động gateway preview + `vite preview`. |

Lệch/ghi chú:
- Bảng dạng lưới `div` không có `role=table` (danh sách Nguồn, Asset, Run L1) bỏ `role=row` ở dòng tiêu đề; chỉ các bảng đã có `role=table` mới có `columnheader`/`cell`.
- Test axe trong jsdom không thay thế kiểm bằng mắt (màu, tương phản, dark mode).

## 37. Lần mở thật đầu tiên trên hệ thống chạy thật (26/11)

Cách làm: trình duyệt headless (Chromium) mở 29 route qua Vite dev (5173) → gateway (8000), dùng id thật lấy từ API; ghi h1, chuỗi lỗi trong trang (`CONTRACT_MISMATCH`, `NaN`, `undefined`…), response ≥ 400, lỗi console. Sau đó parse response thật bằng Zod của UI.

Kết quả: 29/29 màn có h1, không màn trắng. Lỗi contract tìm được và đã sửa:
- `GET /health`: `application` có `name`, `version`, `source_revision`, `supported_migration_heads`; **không có** `application_name`, `application_version`, `built_at`. UI cũ parse hỏng nên Tổng quan, Sức khỏe và phiên bản ở chân sidebar đều báo `CONTRACT_MISMATCH`. Schema nay dùng `name`/`version` (tuỳ chọn), `built_at` tuỳ chọn.
- `GET /layer2/quality-review/reports/{id}`: `documents[].semantic` chứa thêm khóa `by_processor` (object) cạnh các số `accepted`/`pending`; schema cũ chỉ cho số nên Báo cáo chất lượng hỏng. Nay `semantic` là `record<unknown>`, `semanticTotal` chỉ cộng giá trị số.

Còn tồn (backend, chưa sửa):
- `GET /manifests/{id}/handoff` (manifest L1 của nguồn MongoDB `94387ab6…`) trả 500 `INTERNAL_ERROR` ổn định → chi tiết nguồn không có phần handoff.
- Tải đồng thời (một màn như Điều phối giai đoạn gọi ~8 route) làm vài route trả 500 và `/health` trả 503; gọi lần lượt thì đều 200. Chậm: `layer2/overview` ~11 s, `entity-resolution/readiness` ~8 s, `chunking-embedding/readiness` ~7 s, `catalog/manifests` ~3,6 s, `layer2/runs` ~3,3 s. Màn Điều phối giai đoạn mất ~41 s để yên mạng.
- Chưa kiểm bằng mắt dark mode và độ rộng 1280/1024; chưa chạy luồng review → manifest v2.

## 38. Sửa backend: handoff 500 và tải đồng thời (26/11)

Nguyên nhân (đọc từ `.runtime/logs/api.log` + profile cProfile trên runtime thật):
- `GET /manifests/{id}/handoff` trả 500 vì `GatewayService.handoff` không bọc `_raise_safe`: `ManagementConflict("M03-REFERENCE-UNAVAILABLE")` (tham chiếu đọc đã hết hạn/không còn hợp lệ) và `LookupError` thoát thành `INTERNAL_ERROR`. Nay trả 409 `M03-REFERENCE-UNAVAILABLE` / 404 `MANAGEMENT_NOT_FOUND` (test `test_handoff_failures_are_safe_errors_not_internal_errors`). Lưu ý: manifest MongoDB `94387ab6…` vẫn không có handoff (tham chiếu hết hạn); `POST` publication-event mới gia hạn.
- Chậm + 500/503 khi tải đồng thời: `runs(limit=200)` tải ~8 MB JSON mỗi lần (7 snapshot ≈ 3,5 MB, 3.302 step ≈ 4,9 MB; chỉ 2 truy vấn mất 3–6 s mỗi cái) và 6–7 route (`runs`, `overview`, các `readiness`…) cùng tính lại. Mỗi lần giữ một kết nối trong pool nhỏ (2+4, chờ 30 s) nên các request còn lại hết hạn với `TimeoutError`.
- Sửa: `layer5/management_gateway/read_cache.py` (`SingleFlightTtlCache`: lời gọi đồng thời dùng chung một lần tính, TTL ngắn, trả bản sao, không lưu lỗi, `invalidate`); facade bọc `runs()` bằng cache 3 s (`RUNS_PROJECTION_CACHE_SECONDS` trong `bootstrap.py`, mặc định của constructor là 0 = tắt) và xóa cache sau `control`, `delete_process`, `process_manifest`, `start_entity_resolution`, `start_semantic_enrichment`; snapshot workflow (bất biến, chỉ thêm) được giữ trong bộ nhớ tối đa 64 cái.
- Đo (6 lời gọi đồng thời, runtime thật): trước ≈ 8–12 s mỗi lời gọi và lỗi khi tranh pool; sau: tổng 6,2 s lần đầu (19 s khi chưa có cache snapshot), 1,5 s khi nóng, không lỗi.
- Giới hạn còn lại: tiến độ run hiển thị trễ tối đa 3 s; lệnh bắt đầu M07/M08 (ở `chunking_view`/`quality_view`) chưa gọi `invalidate` nên chờ hết TTL; `semantic_enrichment_readiness` vẫn ~3–15 s, `catalog/manifests` ~3,6 s chưa tối ưu; mỗi lần tính `runs` vẫn tải ~5 MB step (muốn giảm nữa cần truy vấn tóm tắt bằng JSON ở Postgres, kèm nhánh SQLite cho test).
- Cần khởi động lại API để nạp thay đổi.

### 38a. Đo lại sau khi khởi động lại API (26/11)

- Handoff: trả 409 `M03-REFERENCE-UNAVAILABLE` (hết 500). Chi tiết nguồn mở bình thường.
- 8 route đồng thời qua curl: tất cả 200, chậm nhất 4,9 s (trước đó 500 + tới 11 s). Điều phối giai đoạn: hết 500.
- Còn tồn: mở Chi tiết Run ngay sau trang Điều phối vẫn có 500 `steps`/`assets`/`candidates`/`review-items` và `/health` 503. Log: 28 s không có phản hồi rồi bốn request cùng hết hạn chờ pool (30 s) — request của trang trước vẫn chạy phía server và giữ hết 6 kết nối (2 + 4 overflow). Cache chỉ che `runs`; các route `progress`, `readiness`, `steps`, `assets` vẫn giữ kết nối lâu.
- Sửa thêm: `src/scripts/dev_management.py` đặt pool riêng cho tiến trình API (`DATA_PLATFORM_DATABASE_POOL_SIZE=8`, `…MAX_OVERFLOW=8`, chỉ khi dùng Supabase transaction pooler; biến đã đặt tay không bị ghi đè; worker giữ mặc định). Cần khởi động lại launcher để có hiệu lực; chưa đo lại.

## 39. Xử lý triệt để chậm và lỗi khi tải đồng thời (26/11)

Thay cho chẩn đoán ở §38/§38a (chỉ đúng một phần). Công cụ đo: kiểm toán 56 route GET trong tiến trình (thời gian, số câu SQL, số lần mượn kết nối, **số kết nối một request giữ cùng lúc**) trên DB thật.

### Nguyên nhân gốc
1. **Hold-and-wait trên một pool** (nguyên nhân chính của 500): ~14 route gọi `layer1.source()` hoặc resolver M04 trong khi đang giữ unit-of-work Layer 2; Layer 1 và Layer 2 dùng chung engine nên mỗi request chờ kết nối thứ hai → pool tự khóa tới khi hết 30 s (`TimeoutError`). Nới pool chỉ đẩy ngưỡng.
2. Tải lại ~5 MB step và nhiều truy vấn theo từng run ở mỗi lần đọc.
3. N+1: một kết nối cho mỗi batch M04 (`progress` 132 lần, `outputs` 119 lần).
4. `/health`: kiểm tra migration mở 5 kết nối nối tiếp (~20 lượt đi về) trong ngân sách 2 s.

### Sửa
- Mọi view đọc theo mẫu "đọc workflow → trả kết nối → gọi layer khác"; có `_read_uow`, `_run_states` và test `test_read_views_never_ask_another_layer_while_holding_a_connection`.
- `run_read_cache.py`: snapshot (bất biến) và step được giữ trong bộ nhớ; step chỉ tải lại khi dấu vân tay `(count, sum(revision), max(updated_at))` đổi (mọi lần ghi step đều CAS tăng `revision`). Chỉ dùng cho đường đọc.
- Đọc theo lô (chỉ đọc): `get_runs`, `step_fingerprints` (L2-M01); `get_batches` + `resolve_many` (L2-M04), tham chiếu batch niêm phong được cache.
- `_m06_runs` và projection nguồn Layer 1 được chia sẻ (3 s / 15 s); head M06 và chỉ mục head chỉ một luồng dựng, cột suy ra từ thân artifact bất biến được giữ lại.
- `CombinedMigrationHeadReader`: 1 kết nối, 2 câu lệnh.

### Kết quả đo (DB thật)
| | Trước | Sau |
|---|---|---|
| Request giữ ≥ 2 kết nối | 14 route | 0 |
| 18 request đồng thời, pool 2+4 (lạnh / nóng): số 5xx | 12 / 10 | 1 / 1 (`/health`) |
| Cùng bài, pool 2+4: tổng thời gian | 97 s / 92 s | 13 s / 5,8 s |
| Cùng bài, pool 8+8 của launcher: số 5xx; tổng thời gian | — | 0 / 0; 14 s / 6,8 s |
| `entity-resolution/progress` (lạnh / lặp lại) | 27 s | 5,3 s / 1,4 s |
| `runs/{id}/outputs` (lạnh / lặp lại) | 26 s | ~10 s / 1,5 s |
| `/health` khi rảnh | ~1,2 s | ~0,25–0,7 s |

Đối chiếu đúng dữ liệu: 22 route đọc, JSON từ mã cũ (HEAD) và mã mới trên cùng DB **giống hệt 22/22**.

### Còn lại (không phải lỗi, nêu để biết)
- Lần gọi đầu sau khi khởi động API vẫn trả giá nạp cache: hồ sơ thực thể M06 ~30–50 s (head ghi trước khi có cột chỉ mục phải tải thân artifact), `outputs` ~10 s (tóm tắt batch M05), `semantic-enrichment/summary` ~5 s. Muốn bỏ hẳn khoản đầu cần backfill cột chỉ mục của head cũ (ghi dữ liệu, chưa làm) hoặc làm ấm cache khi khởi động.
- Tiến độ run hiển thị trễ tối đa 3 s; tên/asset nguồn trễ tối đa 15 s.
- Độ trễ tới Supabase (~0,2 s mỗi lượt) vẫn là sàn: route cần 5 lượt thì không dưới 1 s.

### 39a. Bỏ chi phí lần gọi đầu và lúc cache hết hạn (26/11)

Sau §39, hệ thống thật (trình duyệt, 12 màn liên tiếp): **378 request, 0 lỗi** (trước: 5 lỗi, trang Điều phối 54 s → 14 s, chi tiết Run 54 s → 3,3 s). Còn hai nguồn chậm, nay đã xử lý:

- **Hết TTL 3 s là phải chờ tính lại.** `SingleFlightTtlCache` có thêm chế độ stale-while-revalidate: trong 3 s trả ngay; từ 3 s tới 30 s trả bản đang có và chạy **một** lần làm mới ở nền; quá 30 s hoặc sau một lệnh thì tính đồng bộ. Áp dụng cho `runs`, `_m06_runs` và 10 view nặng (`overview`, readiness/progress M05–M08, summary M06/M07) qua `_share_reads`. Lỗi của lần làm mới nền không bị lưu; bản cũ tiếp tục được trả tới khi quá hạn.
- **Lệnh ghi xóa cache ngay.** Middleware trong `bootstrap.py`: mọi `POST/PUT/PATCH/DELETE` dưới `/api/management/` (trừ `knowledge/` và `layer3/lineage`, là POST chỉ đọc) gọi `invalidate_reads()`.
- **Khởi động lại không tải lại dữ liệu bất biến.** `derived_cache.py` lưu xuống `.runtime/layer2/l5-derived/` (chỉ id/số đếm/checksum, không có nội dung): tóm tắt batch M05 đã niêm phong, cột chỉ mục suy ra từ thân artifact M06. Môi trường production-like (S3) không ghi đĩa, chỉ giữ trong bộ nhớ.
- **Làm ấm lúc khởi động.** Lifespan API chạy `prewarm()` trên một luồng nền cho các org `layer3_sync_organization_ids` + `tenant_id`; không chặn khởi động, lỗi chỉ ghi log.

Đo trong tiến trình trên DB thật:

| | Khởi động lần đầu (chưa có file) | Các lần sau |
|---|---|---|
| Làm ấm nền | 128 s (M05 batches 79 s, head M06 29 s; chỉ một lần) | 23 s |
| Hồ sơ thực thể M06 sau khi làm ấm | 3,6 s | 0,74 s |
| readiness / progress / summary / overview | 0,01–0,96 s | ~0,01 s |

Dữ liệu: 22 route đọc, JSON mã cũ (HEAD) và mã mới trên cùng DB vẫn **giống hệt 22/22**.

Giới hạn còn lại: số liệu progress có thể trễ một vòng làm mới (≤ 3 s + thời gian tính) khi worker đang chạy; trình duyệt chỉ mở 6 kết nối HTTP/1.1 tới Vite dev, nên màn gọi > 6 route cùng lúc vẫn xếp hàng phía trình duyệt (không phải phía server); nếu API vừa khởi động mà người dùng mở màn trước khi làm ấm xong thì vẫn chịu chi phí như cũ một lần.

## 40. Hoàn thiện offline trước buổi quay (26/11)

Chỉ frontend và tài liệu; không chạy hệ thống, không đụng backend.

| Việc | Kết quả |
|---|---|
| Gỡ 3 route còn dùng code cũ | `/sources/connectors/:connectorKey` → `ConnectorCatalogPage` mở drawer theo URL (đóng drawer quay về `/sources/connectors`, link chia sẻ được). `/pipeline/normalization` → `/governance/policies?policy=m04`; `/pipeline/m04-outputs` → `/pipeline/runs` (tóm tắt chuẩn hóa nằm ở Chi tiết Run). Redirect `/layer2/normalization`, `/layer2/m04-outputs` trỏ thẳng tới đích mới. |
| Xóa code cũ | `src/features/**` (connectors, layer2, management, operations, sources), `src/api/management.ts` (+ test), `src/api/qualityAuth.ts`, `src/components/AsyncState.tsx`. Giữ `src/api/generated/schema.ts` vì `scripts/check-api.mjs` so nó với OpenAPI. Mất đi các lệnh ghi dạng debug của trang Normalization cũ (tạo/kích hoạt policy M04, tạo assignment, duyệt schema baseline) — đặc tả §3 cho bỏ; muốn dùng lại thì gọi thẳng API hoặc khôi phục từ git. |
| Policy Center | Nhận `?policy=access|m04|m05|m06|m07|m08|ret` để mở thẳng nhóm. |
| Toast | `shared/ui/useAutoDismiss.ts`: mọi toast tự ẩn sau 6 s (design system), nút "Đóng" giữ nguyên. Sửa lỗi toast màn Chunks biến mất ngay sau hiệu ứng hiện (`onAnimationEnd`). |
| Lưu phía trình duyệt | `shared/preferences/localStore.ts` (try/catch, khóa theo org + principal): lịch sử 10 truy vấn Knowledge Query và bộ đếm "hôm nay bạn đã duyệt" (reset lúc 0 giờ theo giờ máy). Sparkline Đồng bộ Layer 3 vẫn chỉ trong tab (là mẫu đo của phiên xem). |
| Tài liệu | Viết lại `docs/runbooks/management-user-guide.md` theo 30 màn + luồng end-to-end + giới hạn; README phần Layer 5. |

## 41. Knowledge Query: trình bày kết quả dễ đọc + sửa style dùng chung (29/11)

Phản hồi khi dùng thật: kết quả STRUCTURED (36 FACT) khó đọc — ô "Snapshot đã gắn" vỡ chữ theo cột dọc, tab không có style, bảng bằng chứng đè chữ, kết quả đổ nguyên khóa kỹ thuật (`predicate`, `value` JSON, `claim_kind`…).

| Việc | Kết quả |
|---|---|
| Tóm tắt câu trả lời | Trạng thái bằng tiếng Việt ("Trả lời một phần"), câu hỏi đã gửi, đếm theo loại (trường bản ghi / sự thật đã xác nhận / đoạn văn / quan hệ / số nguồn), cảnh báo L4 có giải thích (`L4_M07_LINEAGE_INCOMPLETE` …), ghi chú che dữ liệu theo số kết quả ("#2 (giá trị)") thay cho JSON pointer, ghi chú lineage. |
| Thẻ ngữ cảnh | "Policy cho phép truy vấn" (policy, phiên bản, mục đích; id/checksum vào "Chi tiết kỹ thuật"); "Dữ liệu đã dùng" theo tên nguồn + link manifest + receipt. |
| Kết quả | `resultView.ts` gom theo đối tượng: mỗi bản ghi/thực thể/tài liệu/quan hệ là một khối; dòng = nhãn tiếng Việt (`/full_name` → Họ tên, `customer.order_count` → Số đơn hàng…) + giá trị đã định dạng (OBJECT/ENUM/MONEY/PHONE), dấu "đã che"; nút mở chi tiết kỹ thuật từng dòng (loại claim, phát biểu, lineage + gap code, JSON gốc). Bản ghi được đặt tên theo trường tên nếu không bị che. |
| Bằng chứng/Trích dẫn | Nhãn ngắn E1, E2…/C1… thay sha256; cột "Dùng cho" (#n, bấm để quay lại câu trả lời và tô dòng); loại bằng chứng ghi store Layer 3. |
| Form | Chip scope hiện tên nguồn + scope rút gọn. |
| Style dùng chung | `qr-tabs`, `sm-select`, `rv-err` chỉ nằm trong CSS của Báo cáo chất lượng / Ngữ nghĩa / Review nên mất style ở Query, Manifest, Policy Center, Storage, Lineage, Audit sau khi tách bundle (§36). Dời vào `shared/styles/controls.css`, import ở 10 màn; `pr-note--neutral` vào `shared/styles/processingRuns.css`. |

Không đổi dữ liệu: mọi trường gốc vẫn ở "Chi tiết kỹ thuật" và tab "JSON thô". Kiểm: tsc, lint, build sạch; vitest 34 file / 270 test qua.

Bổ sung cùng ngày (phản hồi thứ hai: "kết quả này khác gì tra thẳng MongoDB?"):

| Việc | Kết quả |
|---|---|
| Thẻ tóm tắt | `profile()` dựng thẻ "Tóm tắt khách hàng / đơn hàng / ticket" (theo `kind` của form; câu hỏi văn bản → "Tóm tắt đối tượng") trên cùng: tên, mã, trạng thái, liên hệ (giữ dấu "đã che"), địa chỉ… và các sự thật do M06 tính (vd. Số đơn hàng, ghi "do hệ thống tính từ quan hệ"). Bấm một giá trị → tô và cuộn tới dòng kết quả tương ứng. |
| Trường kỹ thuật | `isTechnicalField()` (source_id, schema_version, dataset_id/version, source_channel…) — các dòng này ẩn mặc định trong khối bản ghi, mở bằng "Xem toàn bộ hồ sơ (+N trường kỹ thuật)". Dòng đang được tô (từ bằng chứng/thẻ tóm tắt) luôn hiện. |
| Đếm nguồn | "2 nguồn dữ liệu" (đếm snapshot_bindings, tức nguồn **được chọn**) gây hiểu nhầm → "tra trên N nguồn · có kết quả từ M (tên nguồn)" theo `scope_key` của results (`sourceCoverage()`). |

## 42. Rà soát UI toàn hệ thống: dễ đọc, không vỡ chữ (29/11)

Phản hồi khi dùng thật (7 ảnh). Nguyên tắc chung: màn chính hiển thị **nhãn tiếng Việt và tên người đọc được**; mã kỹ thuật (snake_case, mã lỗi, id) vẫn còn trong tooltip (`title`), drawer chi tiết hoặc JSON gốc — không mất dữ liệu.

| Màn / chỗ | Lỗi | Sửa |
|---|---|---|
| Toàn ứng dụng | `.dp-shell a` (specificity 0,1,1) đè màu chữ của mọi `<Link>` dạng nút → nút "Tạo nguồn" xanh trên nền xanh, trông như nút trống; 6 màn đã tự vá riêng, `.pl a.dp-btn` còn vá sai (nút primary chữ tối). | Mặc định link chuyển sang `:where(...)` (specificity 0) trong `shell.css`, `global.css`; gỡ 8 bản vá riêng lẻ. |
| Toàn ứng dụng | Ô lưới mặc định `min-width: auto` → mã dài (CONSISTENCY_REFERENTIAL, sha256, id Drive) tràn sang cột bên. | Lưới an toàn trong `shared/ui/ui.css`: mọi hàng bảng (~40 class) `> * { min-width: 0; overflow-wrap: anywhere }`, specificity 0. |
| Connector | Nút xanh không chữ; lý do dài bị "…". | Lỗi màu ở trên; thẻ dùng được ghi "✓ Sẵn sàng dùng"; thẻ khác một dòng ngắn ("Chỉ để tham khảo", "Đã kiểm thử · chưa mở tạo nguồn"), lý do đầy đủ trong tooltip và drawer; bỏ `project_scope = …`; khóa trong drawer ghi tiếng Việt. |
| Asset | Tên = id file Drive, cột Fact origin/Change, mã lý do. | Tên lấy `technical_metadata.name` (Drive) / `collection` (Mongo); dòng phụ "PDF · 245 KB" hoặc "~1.204 bản ghi"; cột: Tên · Loại · Trạng thái · Lý do (tiếng Việt, theo `asset_policy.py`) · Sửa lần cuối (`modified_at`); cây hiện `display_name` của nguồn; drawer có khối tóm tắt (nguồn, vị trí, trạng thái, kích thước…). Dùng lại ở Source detail và Approvals. |
| Ngữ nghĩa | Giá trị là JSON bị "…"; loại/semantic_key/disposition dạng mã. | `semanticKeyLabel()` ("SLA phản hồi đầu", "Chủ đề · Hoàn tiền"), `readableValue()` ("Đạt SLA — phản hồi sau 2 giờ (ngưỡng 2 giờ, ưu tiên HIGH)"), cột Giá trị được xuống dòng (tối đa 3 dòng); disposition/tier/loại tiếng Việt; JSON gốc trong drawer ("Giá trị gốc"). |
| Quality dashboard / report | Cột Dimension 110px mono bị đè; rule chỉ có mã. | `DIMENSION_LABEL` (Hợp lệ schema, Nhất quán tham chiếu…), `RULE_TITLE` cho QR-001…018 (tóm từ `thesis_rules.py`); cột 160–170px, được xuống dòng; "Điểm theo khía cạnh"; nhãn `mean_score_bp`, `by_processor`, `run_rules`… đổi sang tiếng Việt. |
| Review Workspace | 3 cột chật, 2 bên của cặp + cột khớp bị cắt chữ. | Chỉ 2 cột (danh sách + chi tiết). Thanh quyết định gọn trên đầu chi tiết (sticky): APPROVE/REJECT luôn hiện, ô ghi chú mở bằng nút "Thêm ghi chú" (tự mở khi bấm quyết định mà chưa nhập); hai bên A/B chia đôi toàn bộ chiều rộng, giá trị khớp thành dải phía trên; khóa trường tiếng Việt (`roleLabel`), lý do (`reasonLabel`), tiêu đề cặp "Liên kết quan hệ · Đã đặt đơn hàng". |
| Pipeline · Năng lực theo route | Tên route dài bị cắt trong thẻ 300px cao cố định. | Cột 320–380px, hàng tự cao; tên dễ đọc + mã nhỏ bên dưới. |
| Khác | Nhãn snake_case trên màn chính (Chunks, Entities, Stages, Health, Manifest, Storage, Processing runs, Report). | Đổi sang tiếng Việt, mã trong tooltip. Cột "Lý do" của đơn vị trong báo cáo được xuống dòng. |

Không đổi API hay dữ liệu. Mã kỹ thuật trong drawer/khối "Chi tiết kỹ thuật" (correlation_id, decision_id, checksum…) giữ nguyên có chủ đích.

Bổ sung sau khi chụp màn hình từng trang trên hệ thống thật (§42 lúc đầu chỉ rà bằng đọc code):

| Chỗ | Lỗi | Sửa |
|---|---|---|
| Tổng quan hệ thống | Nửa dưới trang mất style: Vite dev server giữ bản `overview.css` bị cắt cụt (4.094/11.561 ký tự), file trên đĩa vẫn đúng. | Cập nhật mtime để Vite đọc lại. Nếu gặp lại: lưu lại file hoặc khởi động lại Vite. |
| Tổng quan | Ô "Nguồn", "Quality gate" bị cắt chữ. | "2/15 connector"; nhãn gate ngắn (Đạt / Cần duyệt), mã đầy đủ ở tooltip. |
| Ngữ nghĩa | Chú giải tier chữ chồng lên nhau (lỗi do đợt sửa trước); nhãn biểu đồ cột bị "…". | Sửa cấu trúc chú giải; nhãn cột xuống dòng. |
| Pipeline | Tên module trong sơ đồ và bảng bị cắt. | Cỡ chữ gọn, tên ngắn "Chunking", "Chất lượng", "Manifest L3"; bảng cho xuống dòng. |
| Điều phối giai đoạn | Tiêu đề cột đè nhau, "Lý do chặn" bị che. | Cột cố định theo tỷ lệ, tiêu đề được xuống dòng. |
| Review | Phím tắt trên nút APPROVE là ô trắng trơn. | Đặt màu chữ cho `kbd`. |
| Asset, Nguồn, Cảnh báo | Cột cuối bị tràn ra ngoài ở màn 1440. | Thu cột. |
| Thực thể | Mã `ZONE:REASON` tràn khỏi thẻ; `NEEDS_REVIEW` không có nhãn. | `reasonLabel()`, thêm nhãn "Cần duyệt". |
| Policy Center | `pr-note--info` chưa định nghĩa (viền đen). | Thêm style. |

## 43. Cập nhật sau 29/11 (01/12)

- Nhãn giao diện và tên màn hình hiện là tiếng Anh (ví dụ *Stage Orchestration*, *Approvals & Publishing*);
  tên tiếng Việt ở các mục trên là tên tại thời điểm ghi.
- Gateway không còn `/api/management/v2/layer2` và cổng publication V3. Review Workspace đi qua `/api/management/v1`.
- Frontend bỏ `@ant-design/icons`, `@xyflow/react`, `elkjs`, `react-hook-form`, `@hookform/resolvers`,
  `openapi-fetch`, `openapi-typescript` (không màn nào import) và bộ kiểm thử Playwright.
- Mục `L2-M08` của `GET /layer2/capabilities` không còn các trường publication V3.

## 44. Đăng nhập và phân quyền theo vai (03/12)

Thay thế §1 dòng 10 ("Danh tính cố định … vẫn là header dev"): khi gateway ở chế độ `accounts` (launcher
`dev_management.py` đặt mặc định), danh tính thuộc về tài khoản đăng nhập, không còn chỉnh ở Settings.

| Phần | Màn / file | API |
| --- | --- | --- |
| Cổng đăng nhập | `app/AuthGate.tsx` | `GET /auth/config` (công khai), `GET /auth/me` mỗi 15 s |
| Đăng nhập (không có đăng ký) | `modules/auth/login/LoginPage.tsx` | `POST /auth/login`; `POST /auth/logout` |
| Access Control (quản trị viên) | `modules/administration/access-control/` | `GET /access-control`, `PUT /access-control/role-features`, `POST /access-control/accounts/{username}`, `POST /access-control/accounts/{username}/password` |
| Quyền ở trang | `shared/api/access.ts`, `SessionProvider` | `can('<action>')` thay `can(COMMAND_ROLES.x)`; `canView('<nav key>')` |

- Gateway trả `403 FEATURE_LOCKED` cho lệnh không được cấp; `QueryClient` làm mới `auth-me` khi thấy mã này.
- Thông báo trên các nút không còn ghi cứng tên vai ("Requires OPERATOR role") vì quản trị viên có thể đổi quyền;
  thay bằng "Locked for your role by the platform administrator".
- Launcher chờ API qua `/auth/config` (công khai) thay vì `/connectors` (trả 401 khi bắt buộc đăng nhập).
