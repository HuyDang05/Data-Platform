# Thiết kế kỹ thuật: L5-M01 — Management Gateway

> **Tài liệu as-built**, cập nhật 2026-12-03 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer5_management/m01_management_gateway`](../../src/data_platform/layer5_management/m01_management_gateway) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
api/            router chia theo khu vực console (platform, runs, entity_resolution, …)
  → pipeline/   facade và view của Layer 2 (layer2_runtime/ tách theo giai đoạn)
  → sources/ catalog/ knowledge/ governance/   facade của Layer 1, Layer 3, Layer 4, audit & chính sách
  → port công khai của L1–L4
common/         dịch vụ gốc, hợp đồng, middleware danh tính · caching/  cache đọc
access/         tài khoản, token phiên, danh mục tính năng + luật route → tính năng
```
`bootstrap.py` lắp facade và mount router. Thứ tự đăng ký route là có ý nghĩa vì có route bắt-tất-cả.

## 2. Cấu trúc mã nguồn

```text
layer5_management/m01_management_gateway/
  access/                            features, grant, store
  api/                               access, chunking, dependencies, entity_resolution, governance, normalization, platform, quality, runs, semantic, sources
  caching/                           derived_cache, read_cache, run_read_cache
  catalog/                           lineage_trace
  common/                            application, contracts, domain, identity
  governance/                        audit_view, governance_view
  knowledge/                         knowledge_proxy
  pipeline/                          chunking_view, entity_explorer, layer2_capabilities, normalized_output_preview, quality_view, semantic_profiles, upstream_source_preview
  pipeline/layer2_runtime/           base, common, entity_resolution, facade, normalization, runs, semantic
  sources/                           source_operations
```

## 3. Luồng xử lý chính

Request → middleware danh tính → kiểm vai → facade → port layer → chiếu an toàn → phản hồi.

Ở chế độ `accounts`, middleware: kiểm token phiên (chữ ký, hạn, `session_version` của tài khoản) → thay
`X-Principal-ID`/`X-Roles`/`X-Organization-ID` bằng dữ liệu tài khoản → tra tính năng của route
(`feature_for`) → nếu vai không được cấp thì trả `FEATURE_LOCKED`; nếu được cấp thì đặt contextvar
(`access/grant.py`) để `_actor` không chặn vai mà quản trị viên đã thêm. Quyền đọc từ tệp ở mỗi request
(nạp lại khi tệp đổi), nên thay đổi có hiệu lực ngay ở request kế tiếp.

## 4. Giao diện lập trình

Tiền tố: `/api/management/v1`

| Phương thức | Đường dẫn | File |
| --- | --- | --- |
| GET | `/auth/config` | api/access.py (công khai) |
| POST | `/auth/login` | api/access.py (công khai) |
| GET | `/auth/me` | api/access.py |
| POST | `/auth/logout` | api/access.py |
| GET | `/access-control` | api/access.py (quản trị viên) |
| PUT | `/access-control/role-features` | api/access.py (quản trị viên) |
| POST | `/access-control/accounts/{username}` | api/access.py (quản trị viên) |
| POST | `/access-control/accounts/{username}/password` | api/access.py (quản trị viên) |
| GET | `/dashboard` | api/platform.py |
| GET | `/connectors` | api/platform.py |
| GET | `/layer2/capabilities` | api/platform.py |
| GET | `/layer3/status` | api/platform.py |
| POST | `/layer3/resync` | api/platform.py |
| POST | `/layer2/m07/chunks/read` | api/platform.py |
| POST | `/layer2/m07/citations/resolve` | api/platform.py |
| POST | `/layer2/m07/embeddings/status` | api/platform.py |
| GET | `/layer2/overview` | api/platform.py |
| GET | `/layer2/semantics` | api/platform.py |
| GET | `/layer2/chunks` | api/platform.py |
| GET | `/layer2/platform-health` | api/platform.py |
| GET | `/layer2/artifacts` | api/platform.py |
| POST | `/layer2/operations/reconciliation` | api/platform.py |
| POST | `/layer2/operations/backups` | api/platform.py |
| POST | `/layer2/operations/backups/{backup_id}/restore-drill` | api/platform.py |
| GET | `/layer2/normalization/policies` | api/normalization.py |
| POST | `/layer2/normalization/policies` | api/normalization.py |
| POST | `/layer2/normalization/policies/{kind}/{policy_id}/versions/{version}/activate` | api/normalization.py |
| GET | `/layer2/normalization/assignments` | api/normalization.py |
| POST | `/layer2/normalization/assignments` | api/normalization.py |
| GET | `/layer2/normalization/schema-baselines` | api/normalization.py |
| GET | `/layer2/normalization/observations` | api/normalization.py |
| GET | `/layer2/normalization/duplicate-groups` | api/normalization.py |
| POST | `/layer2/normalization/schema-baselines/{baseline_id}/actions/{action}` | api/normalization.py |
| GET | `/layer2/entity-resolution/policies` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/readiness` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/explorer/summary` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/explorer/entities` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/explorer/entities/{entity_id}` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/explorer/reviews` | api/entity_resolution.py |
| POST | `/layer2/entity-resolution/reviews/{review_requirement_id}/decision` | api/entity_resolution.py |
| GET | `/layer2/semantic-enrichment/readiness` | api/semantic.py |
| GET | `/layer2/semantic-enrichment/progress` | api/semantic.py |
| GET | `/layer2/semantic-enrichment/summary` | api/semantic.py |
| GET | `/layer2/semantic-enrichment/artifacts` | api/semantic.py |
| GET | `/layer2/semantic-enrichment/profiles/search` | api/semantic.py |
| GET | `/layer2/semantic-enrichment/profiles/entities/{entity_id}` | api/semantic.py |
| GET | `/layer2/semantic-enrichment/profiles/documents/{asset_id}` | api/semantic.py |
| POST | `/layer2/semantic-enrichment/actions/start` | api/semantic.py |
| GET | `/layer2/chunking-embedding/readiness` | api/chunking.py |
| GET | `/layer2/chunking-embedding/progress` | api/chunking.py |
| GET | `/layer2/chunking-embedding/summary` | api/chunking.py |
| GET | `/layer2/chunking-embedding/documents` | api/chunking.py |
| GET | `/layer2/chunking-embedding/chunk-sets/{chunk_set_id}` | api/chunking.py |
| GET | `/layer2/chunking-embedding/chunks/{chunk_id}` | api/chunking.py |
| GET | `/layer2/chunking-embedding/search` | api/chunking.py |
| POST | `/layer2/chunking-embedding/actions/start` | api/chunking.py |
| POST | `/layer2/chunking-embedding/actions/build-index` | api/chunking.py |
| GET | `/layer2/quality-review/readiness` | api/quality.py |
| POST | `/layer2/quality-review/actions/start` | api/quality.py |
| GET | `/layer2/quality-review/reports` | api/quality.py |
| GET | `/layer2/quality-review/reports/{report_id}` | api/quality.py |
| GET | `/layer2/quality-review/reports/{report_id}/documents/{asset_id}` | api/quality.py |
| GET | `/layer2/quality-review/manifests/{manifest_id}` | api/quality.py |
| GET | `/layer2/quality-review/review-items` | api/quality.py |
| GET | `/layer2/quality-review/review-items/{requirement_id}` | api/quality.py |
| POST | `/layer2/quality-review/review-items/{requirement_id}/decision` | api/quality.py |
| POST | `/layer2/quality-review/review-items/{requirement_id}/reconcile` | api/quality.py |
| GET | `/layer2/entity-resolution/progress` | api/entity_resolution.py |
| POST | `/layer2/entity-resolution/actions/start` | api/entity_resolution.py |
| POST | `/layer2/entity-resolution/policies` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/policies/{policy_id}/versions` | api/entity_resolution.py |
| POST | `/layer2/entity-resolution/policies/{policy_id}/versions/{policy_version}/activate` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/assignments` | api/entity_resolution.py |
| POST | `/layer2/entity-resolution/assignments` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/promotions` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/gold-fixtures` | api/entity_resolution.py |
| POST | `/layer2/entity-resolution/gold-fixtures` | api/entity_resolution.py |
| POST | `/layer2/entity-resolution/promotions` | api/entity_resolution.py |
| POST | `/layer2/entity-resolution/evaluations` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/{collection}` | api/entity_resolution.py |
| GET | `/layer2/entity-resolution/candidates/{candidate_id}` | api/entity_resolution.py |
| GET | `/layer2/runs` | api/runs.py |
| GET | `/layer2/runs/{run_id}` | api/runs.py |
| GET | `/layer2/runs/{run_id}/steps` | api/runs.py |
| GET | `/layer2/runs/{run_id}/assets` | api/runs.py |
| GET | `/layer2/runs/{run_id}/outputs` | api/runs.py |
| GET | `/layer2/runs/{run_id}/outputs/{artifact_id}/normalized-outputs` | api/runs.py |
| GET | `/layer2/runs/{run_id}/outputs/{artifact_id}/normalized-summary` | api/runs.py |
| POST | `/layer2/manifests/{manifest_id}/actions/process` | api/runs.py |
| POST | `/layer2/runs/{run_id}/actions/{action}` | api/runs.py |
| DELETE | `/layer2/runs/{run_id}` | api/runs.py |
| GET | `/layer2/entities` | api/runs.py |
| GET | `/layer2/entities/{entity_id}/versions` | api/runs.py |
| GET | `/layer2/entities/{entity_id}` | api/runs.py |
| GET | `/connectors/{connector_key}` | api/sources.py |
| GET | `/sources` | api/sources.py |
| POST | `/sources` | api/sources.py |
| GET | `/sources/{source_id}` | api/sources.py |
| POST | `/sources/{source_id}/actions/{kind}` | api/sources.py |
| GET | `/runs/{run_id}` | api/sources.py |
| GET | `/runs` | api/sources.py |
| POST | `/runs/{run_id}/actions/cancel` | api/sources.py |
| POST | `/runs/{run_id}/actions/retry` | api/sources.py |
| GET | `/assets` | api/sources.py |
| GET | `/assets/{asset_id}` | api/sources.py |
| GET | `/candidates` | api/sources.py |
| GET | `/candidates/{candidate_id}` | api/sources.py |
| POST | `/candidates/{candidate_id}/assets/{asset_id}/review` | api/sources.py |
| POST | `/candidates/{candidate_id}/actions/{action}` | api/sources.py |
| GET | `/sources/{source_id}/manifests` | api/sources.py |
| GET | `/manifests/{manifest_id}/handoff` | api/sources.py |
| GET | `/audit` | api/governance.py |
| GET | `/catalog/manifests` | api/governance.py |
| POST | `/layer3/lineage` | api/governance.py |
| GET | `/governance/access-policies` | api/governance.py |
| GET | `/knowledge/capabilities` | api/governance.py |
| POST | `/knowledge/query` | api/governance.py |
| GET | `/{capability:path}` | api/governance.py |
| POST | `/{capability:path}` | api/governance.py |

## 5. Công nghệ

- FastAPI
- `hashlib.scrypt`, `hmac` (thư viện chuẩn) cho mật khẩu và token phiên — không thêm thư viện
- Cache trong tiến trình, dữ liệu dẫn xuất bất biến lưu ở `.runtime/layer2/l5-derived/`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_MANAGEMENT_IDENTITY_MODE` | `development_headers` (mặc định), `local_token` hoặc `accounts` (launcher đặt) |
| `DATA_PLATFORM_MANAGEMENT_ACCESS_FILE` | Tệp tài khoản + ma trận quyền (mặc định `.runtime/management/access-control.json`) |
| `DATA_PLATFORM_MANAGEMENT_SESSION_SECRET_FILE` | Khóa ký token phiên (tự tạo nếu thiếu) |
| `DATA_PLATFORM_MANAGEMENT_SESSION_TTL_MINUTES` | Thời hạn phiên (mặc định 480) |
| `DATA_PLATFORM_MANAGEMENT_V1_PRINCIPAL_ID/ROLES/ORGANIZATION_IDS` | Dùng ở chế độ token |
| `DATA_PLATFORM_DEV_TOKEN_FILE` | Token cục bộ |
| `DATA_PLATFORM_BIND_HOST/API_PORT` | Địa chỉ API |

## 7. Quyết định thiết kế

- **Gateway chiếu dữ liệu:** trình duyệt chỉ thấy định danh, phiên bản, checksum, mã lỗi. - **Layer 4 qua cầu nối:** token Layer 4 không đến trình duyệt. - **API v2 lease-based đã gỡ** (01/12), giao diện dùng v1. - **Tài khoản ở tệp, không ở database:** không thêm migration; tệp ghi nguyên tử, khóa lạc quan theo `revision`. - **Token không trạng thái:** chỉ mang username + `session_version`; vai và quyền đọc lại mỗi request nên thay đổi có hiệu lực ngay, tắt tài khoản hay đặt lại mật khẩu vô hiệu mọi phiên. - **Không có đăng ký:** tài khoản do `src/scripts/seed_management_accounts.py` tạo và quản trị viên quản lý.

## 8. Phụ thuộc

- Dùng: port công khai L1–L4, foundation. - Được dùng bởi: web app (L5-M02…M07).
