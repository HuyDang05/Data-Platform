# Thiết kế kỹ thuật: L3-M04 — Metadata, Evidence & Lineage Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m04_metadata_lineage`](../../src/data_platform/layer3_storage/m04_metadata_lineage) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
public/v1  contracts đọc head/lineage, status, resync
application coordinator, register, route, verify, finalize, resync, resolve_sources
domain      routing, receipt, head, lineage
infrastructure db (layer3_catalog), signing cursor
workers     layer3.m04.v1 + outbox relay, heads
```

## 2. Cấu trúc mã nguồn

```text
layer3_storage/m04_metadata_lineage/
  (gốc)                              composition
  application/commands/              advance_head, apply_lifecycle, claim_job, coordinate, finalize_receipt, manifest_sync, publish_heads, rebuild, record_page, register_manifest, resolve_sources, resync_manifest
  application/queries/               read_lineage, read_status, resolve_head, resolve_serving_head
  domain/                            checkpoints, errors, jobs, lineage, manifests, membership, operations, receipts, reference_receipts, references, routing
  infrastructure/                    audit, authority, route_authority
  infrastructure/adapters/           m01_curated, m02_vector, m03_graph, m08_manifest, store_common
  infrastructure/db/                 coordination, cursors, lineage_nodes, models, repositories, runtime, source_references
  ports/                             audit, coordination, manifest_reader, persistence, source_evidence, source_provenance, store_writers
  public/v1/                         common, head, intake, lifecycle, lineage, receipt, reference_validation, resync, route, status, visibility
  workers/                           registration, tasks
```

## 3. Luồng xử lý chính

```text
Đọc manifest chính xác → claim job (fence) → định tuyến → kho ghi trang → đọc lại xác minh
→ checkpoint → receipt COMPLETED/PARTIAL → visibility ở kho → CAS head
```

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- PostgreSQL schema `layer3_catalog` (head `l3m04_0002`)
- Celery queue `layer3.m04.v1` + beat
- Con trỏ lineage ký HMAC

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_ENABLE_LAYER3_CATALOG_RUNTIME` | Bật |
| `DATA_PLATFORM_LAYER3_CATALOG_CURSOR_SECRET_FILE` | Khóa ký con trỏ |
| `DATA_PLATFORM_LAYER3_CONTROL_WORKER_PROCESSES` | Số worker điều phối |

## 7. Quyết định thiết kế

- **Một thẩm quyền duy nhất cho receipt/head:** các kho không tự công bố. - **Event chỉ là gợi ý:** nguồn sự thật là đọc manifest M08. - **Xác minh bằng đọc lại** trước khi tiến head.

## 8. Phụ thuộc

- Dùng: M08, public port M01–M03, reader an toàn L2, provenance L1. - Được dùng bởi: Layer 4, Layer 5.
