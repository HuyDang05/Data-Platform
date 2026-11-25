# Layer 5 UI — Tích hợp API thật (bổ sung cho README.md)

Cập nhật 25/11/2026, làm trực tiếp trên `main`. Tài liệu này là nguồn sự thật khi
nối UI: nếu `README.md` (đặc tả màn hình) khác ở đây thì **làm theo tài liệu này** — nó được
đối chiếu với code ở `src/data_platform/layer5/management_gateway/` và đã chạy thử với dữ liệu thật.

## 1. Lớp gọi API dùng chung (`frontend/management-web-app/src/shared/api/`)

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
| 3 Access policy | `GET /api/management/v1/governance/access-policies` | **Xong** | Đọc file `config/layer4/access-policy.json` qua `FilePolicyCatalog` ngay cả khi runtime L4 tắt. Trả `PolicySnapshotV1` + `state` (ACTIVE/EXPIRED/NOT_YET_EFFECTIVE/DISABLED/REVOKED), `store_access.role_mappings`, `source.file_checksum/file_revision`, `knowledge_principal`. 503 `L4_M08_POLICY_UNAVAILABLE` nếu file lỗi. |
| 4 Audit xuyên layer | `GET /api/management/v1/audit` (mở rộng) | **Xong** | Query: `correlation_id`, `layer=L1,L2,L4`, `resource`, `since`, `cursor`, `page_size` ≤ 200. Trả `{items, next_cursor, sources}`. L1 = **cả** `m03_audit_events` và `m01_source_audit_events` (trước chỉ m03). L2 = quyết định review M08 + M05 (M05 chỉ khi explorer đã nạp, không kích hoạt build). L4 = vòng đệm trong tiến trình 500 sự kiện (`SafeLogAudit.recent`, mất khi restart). Layer 3 không có audit cho L5 → `sources.L3 = NOT_EXPOSED`. Không nguồn nào hoạt động → 503. |
| 5 `platform_health` giả | `GET /dashboard` | **Xong** | Giờ trả `{"status": "NOT_OBSERVED", "source": "/health"}` thay vì DEGRADED cố định. UI lấy sức khỏe từ `/health`. |
| 6 Thời gian run/step | `GET /layer2/runs`, `/layer2/runs/{id}`, `/steps` | **Xong một phần** | Run: `started_at` = `created_at`, `updated_at`, `finished_at` (= `updated_at` khi SUCCEEDED/FAILED/CANCELLED), `duration_seconds`. Step: chỉ có `updated_at` và `finished_at` khi kết thúc; `started_at`/`duration_seconds` của step **luôn null** (M01 không lưu thời điểm bắt đầu) → không vẽ Gantt bước. |
| 7 Heartbeat worker | — | Không làm | Không có API; hiển thị cấu hình nhóm worker dạng xám (danh sách ở `scripts/dev_management.py`). |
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
- Thư mục `docs/design/layer5/<mã-màn>/` đã tạo sẵn để chứa HTML/CSS + `light.png`/`dark.png` xuất từ Claude Design.
- API đang chạy phải **restart** để nạp route mới (không tự restart tiến trình của bạn).

## 6. G-01 App Shell — mỗi con số lấy từ đâu (đã dựng, 25/11)

Code: `frontend/management-web-app/src/app/shell/` (`AppShell`, `CommandPalette`, `NotificationCenter`, `navigation.ts`, `useShellData.ts`); thiết kế gốc lưu ở `docs/design/layer5/G-01-shell/AppShell.dc.html`.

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
