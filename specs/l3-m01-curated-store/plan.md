# Thiết kế kỹ thuật: L3-M01 — Curated Data Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m01_curated_store`](../../src/data_platform/layer3_storage/m01_curated_store) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
public/v1  ports        →  application  WriteCuratedPage, ApplyVisibility
domain     canonicalization, lookup_keys, policy
infrastructure db (models, repositories, projection reader), adapters L2
worker     layer3.m01.routes.v1 / layer3.materialization.v1
```

## 2. Cấu trúc mã nguồn

```text
layer3_storage/m01_curated_store/
  (gốc)                              composition
  application/                       authorization, materialize_route
  application/commands/              apply_visibility, write_page
  application/queries/               read_documents, read_entities, read_facts, read_records
  domain/                            artifacts, classification, errors, fields, identities, integrity, lookup_keys, membership
  infrastructure/                    audit
  infrastructure/adapters/           layer2_pages, m04_metadata, m04_visibility
  infrastructure/db/                 bulk, cursors, lookup_index, models, projections, repositories, runtime
  ports/                             audit, reference_validation, repositories, route_sources
  public/v1/                         common, read, visibility, write
```

## 3. Luồng xử lý chính

L3-M04 route → đọc trang từ chủ sở hữu → `WriteCuratedPage` (kiểm receipt + root) → commit + checkpoint → M04 đọc lại → `ApplyVisibility`.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- PostgreSQL schema `layer3_curated`, Alembic `src/migrations/alembic-layer3-curated.ini` (head `l3m01_0004`)
- Celery
- Phân vai DB migrate/writer/reader

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_ENABLE_LAYER3_CURATED_RUNTIME` | Bật module |
| `DATA_PLATFORM_LAYER3_SYNC_ORGANIZATION_IDS` | Tổ chức được đồng bộ |

## 7. Quyết định thiết kế

- **Layer 3 chỉ lưu đầu ra đã công bố:** không có bản sao dữ liệu gốc, giảm rủi ro và trùng lặp.
- **Pull theo manifest M08** thay vì Layer 2 đẩy.
- **Keyset thay OFFSET:** đo trên Supabase ở độ sâu 20 000: ~30 ms so với ~225 ms.

## 8. Phụ thuộc

- Dùng: L3-M04, public reader M04–M06, M08. - Được dùng bởi: L4-M03 (structured), L4-M04 (văn bản), L4-M05.
