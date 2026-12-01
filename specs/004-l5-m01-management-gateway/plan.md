# Thiết kế kỹ thuật: L5-M01 — Management Gateway

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer5/management_gateway`](../../src/data_platform/layer5/management_gateway) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
api.py (router)
  → application / *_view / *_runtime (facade theo layer)
  → port công khai của L1–L4
identity.py (middleware) · read_cache.py, run_read_cache.py, derived_cache.py · knowledge_proxy.py
```
`bootstrap.py` lắp facade và mount router.

## 2. Cấu trúc mã nguồn

```text
layer5/management_gateway/
  (gốc)                        api, application, audit_view, chunking_view, contracts, derived_cache, domain, entity_explorer, governance_view, identity, knowledge_proxy, layer2_capabilities, layer2_runtime, lineage_trace, normalized_output_preview, quality_view, read_cache, run_read_cache, semantic_profiles, upstream_source_preview, wave_a
```

## 3. Luồng xử lý chính

Request → middleware danh tính → kiểm vai → facade → port layer → chiếu an toàn → phản hồi.

## 4. Giao diện lập trình

Tiền tố: `/api/management/v1`

| Phương thức | Đường dẫn | File |
| --- | --- | --- |
| GET | `/dashboard` | api.py |
| GET | `/connectors` | api.py |
| GET | `/layer2/capabilities` | api.py |
| GET | `/layer3/status` | api.py |
| POST | `/layer3/resync` | api.py |
| POST | `/layer2/m07/chunks/read` | api.py |
| POST | `/layer2/m07/citations/resolve` | api.py |
| POST | `/layer2/m07/embeddings/status` | api.py |
| GET | `/layer2/overview` | api.py |
| GET | `/layer2/semantics` | api.py |
| GET | `/layer2/chunks` | api.py |
| GET | `/layer2/platform-health` | api.py |
| GET | `/layer2/artifacts` | api.py |
| POST | `/layer2/operations/reconciliation` | api.py |
| POST | `/layer2/operations/backups` | api.py |
| POST | `/layer2/operations/backups/{backup_id}/restore-drill` | api.py |
| GET | `/layer2/normalization/policies` | api.py |
| POST | `/layer2/normalization/policies` | api.py |
| POST | `/layer2/normalization/policies/{kind}/{policy_id}/versions/{version}/activate` | api.py |
| GET | `/layer2/normalization/assignments` | api.py |
| POST | `/layer2/normalization/assignments` | api.py |
| GET | `/layer2/normalization/schema-baselines` | api.py |
| GET | `/layer2/normalization/observations` | api.py |
| GET | `/layer2/normalization/duplicate-groups` | api.py |
| POST | `/layer2/normalization/schema-baselines/{baseline_id}/actions/{action}` | api.py |
| GET | `/layer2/entity-resolution/policies` | api.py |
| GET | `/layer2/entity-resolution/readiness` | api.py |
| GET | `/layer2/entity-resolution/explorer/summary` | api.py |
| GET | `/layer2/entity-resolution/explorer/entities` | api.py |
| GET | `/layer2/entity-resolution/explorer/entities/{entity_id}` | api.py |
| GET | `/layer2/entity-resolution/explorer/reviews` | api.py |
| POST | `/layer2/entity-resolution/reviews/{review_requirement_id}/decision` | api.py |
| GET | `/layer2/semantic-enrichment/readiness` | api.py |
| GET | `/layer2/semantic-enrichment/progress` | api.py |
| GET | `/layer2/semantic-enrichment/summary` | api.py |
| GET | `/layer2/semantic-enrichment/artifacts` | api.py |
| GET | `/layer2/semantic-enrichment/profiles/search` | api.py |
| GET | `/layer2/semantic-enrichment/profiles/entities/{entity_id}` | api.py |
| GET | `/layer2/semantic-enrichment/profiles/documents/{asset_id}` | api.py |
| POST | `/layer2/semantic-enrichment/actions/start` | api.py |
| GET | `/layer2/chunking-embedding/readiness` | api.py |
| GET | `/layer2/chunking-embedding/progress` | api.py |
| GET | `/layer2/chunking-embedding/summary` | api.py |
| GET | `/layer2/chunking-embedding/documents` | api.py |
| GET | `/layer2/chunking-embedding/chunk-sets/{chunk_set_id}` | api.py |
| GET | `/layer2/chunking-embedding/chunks/{chunk_id}` | api.py |
| GET | `/layer2/chunking-embedding/search` | api.py |
| POST | `/layer2/chunking-embedding/actions/start` | api.py |
| POST | `/layer2/chunking-embedding/actions/build-index` | api.py |
| GET | `/layer2/quality-review/readiness` | api.py |
| POST | `/layer2/quality-review/actions/start` | api.py |
| GET | `/layer2/quality-review/reports` | api.py |
| GET | `/layer2/quality-review/reports/{report_id}` | api.py |
| GET | `/layer2/quality-review/reports/{report_id}/documents/{asset_id}` | api.py |
| GET | `/layer2/quality-review/manifests/{manifest_id}` | api.py |
| GET | `/layer2/quality-review/review-items` | api.py |
| GET | `/layer2/quality-review/review-items/{requirement_id}` | api.py |
| POST | `/layer2/quality-review/review-items/{requirement_id}/decision` | api.py |
| POST | `/layer2/quality-review/review-items/{requirement_id}/reconcile` | api.py |
| GET | `/layer2/entity-resolution/progress` | api.py |
| POST | `/layer2/entity-resolution/actions/start` | api.py |
| POST | `/layer2/entity-resolution/policies` | api.py |
| GET | `/layer2/entity-resolution/policies/{policy_id}/versions` | api.py |
| POST | `/layer2/entity-resolution/policies/{policy_id}/versions/{policy_version}/activate` | api.py |
| GET | `/layer2/entity-resolution/assignments` | api.py |
| POST | `/layer2/entity-resolution/assignments` | api.py |
| GET | `/layer2/entity-resolution/promotions` | api.py |
| GET | `/layer2/entity-resolution/gold-fixtures` | api.py |
| POST | `/layer2/entity-resolution/gold-fixtures` | api.py |
| POST | `/layer2/entity-resolution/promotions` | api.py |
| POST | `/layer2/entity-resolution/evaluations` | api.py |
| GET | `/layer2/entity-resolution/{collection}` | api.py |
| GET | `/layer2/entity-resolution/candidates/{candidate_id}` | api.py |
| GET | `/layer2/runs` | api.py |
| GET | `/layer2/runs/{run_id}` | api.py |
| GET | `/layer2/runs/{run_id}/steps` | api.py |
| GET | `/layer2/runs/{run_id}/assets` | api.py |
| GET | `/layer2/runs/{run_id}/outputs` | api.py |
| GET | `/layer2/runs/{run_id}/outputs/{artifact_id}/normalized-outputs` | api.py |
| GET | `/layer2/runs/{run_id}/outputs/{artifact_id}/normalized-summary` | api.py |
| POST | `/layer2/manifests/{manifest_id}/actions/process` | api.py |
| POST | `/layer2/runs/{run_id}/actions/{action}` | api.py |
| DELETE | `/layer2/runs/{run_id}` | api.py |
| GET | `/layer2/entities` | api.py |
| GET | `/layer2/entities/{entity_id}/versions` | api.py |
| GET | `/layer2/entities/{entity_id}` | api.py |
| GET | `/connectors/{connector_key}` | api.py |
| GET | `/sources` | api.py |
| POST | `/sources` | api.py |
| GET | `/sources/{source_id}` | api.py |
| POST | `/sources/{source_id}/actions/{kind}` | api.py |
| GET | `/runs/{run_id}` | api.py |
| GET | `/runs` | api.py |
| POST | `/runs/{run_id}/actions/cancel` | api.py |
| POST | `/runs/{run_id}/actions/retry` | api.py |
| GET | `/assets` | api.py |
| GET | `/assets/{asset_id}` | api.py |
| GET | `/candidates` | api.py |
| GET | `/candidates/{candidate_id}` | api.py |
| POST | `/candidates/{candidate_id}/assets/{asset_id}/review` | api.py |
| POST | `/candidates/{candidate_id}/actions/{action}` | api.py |
| GET | `/sources/{source_id}/manifests` | api.py |
| GET | `/manifests/{manifest_id}/handoff` | api.py |
| GET | `/audit` | api.py |
| GET | `/catalog/manifests` | api.py |
| POST | `/layer3/lineage` | api.py |
| GET | `/governance/access-policies` | api.py |
| GET | `/knowledge/capabilities` | api.py |
| POST | `/knowledge/query` | api.py |
| GET | `/{capability:path}` | api.py |
| POST | `/{capability:path}` | api.py |

## 5. Công nghệ

- FastAPI
- Cache trong tiến trình, dữ liệu dẫn xuất bất biến lưu ở `.runtime/layer2/l5-derived/`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_MANAGEMENT_IDENTITY_MODE` | `development_headers` hoặc `local_token` |
| `DATA_PLATFORM_MANAGEMENT_V1_PRINCIPAL_ID/ROLES/ORGANIZATION_IDS` | Dùng ở chế độ token |
| `DATA_PLATFORM_DEV_TOKEN_FILE` | Token cục bộ |
| `DATA_PLATFORM_BIND_HOST/API_PORT` | Địa chỉ API |

## 7. Quyết định thiết kế

- **Gateway chiếu dữ liệu:** trình duyệt chỉ thấy định danh, phiên bản, checksum, mã lỗi. - **Layer 4 qua cầu nối:** token Layer 4 không đến trình duyệt. - **API v2 lease-based đã gỡ** (01/12), giao diện dùng v1.

## 8. Phụ thuộc

- Dùng: port công khai L1–L4, foundation. - Được dùng bởi: web app (L5-M02…M07).
