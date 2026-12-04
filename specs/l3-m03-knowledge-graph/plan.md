# Thiết kế kỹ thuật: L3-M03 — Knowledge Graph Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m03_knowledge_graph`](../../src/data_platform/layer3_storage/m03_knowledge_graph) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
public/v1 ports/contract → application materialize_route, read → domain relations/membership/integrity
infrastructure Neo4jRuntime + Cypher cố định │ src/migrations/layer3/graph (forward-only)
```

## 2. Cấu trúc mã nguồn

```text
layer3_storage/m03_knowledge_graph/
  (gốc)                              composition
  application/                       apply_visibility, authorization, materialize_page, materialize_route, read_neighbors, read_path, reconcile_artifact
  domain/                            errors, identities, integrity, mappings, membership, queries, relations
  infrastructure/                    audit
  infrastructure/adapters/           m04_metadata, m04_visibility, m05_entities, m05_graph_pages, m06_semantics
  infrastructure/neo4j/              capabilities, driver, migration_files, migrations, queries, repositories
  ports/                             audit, graph, materialization_readers, metadata_authority
  public/v1/                         common, mappings, materialization, read, visibility, write
  workers/                           registration, tasks
```

## 3. Luồng xử lý chính

Route → đọc batch M05 đã niêm phong → dựng chỉ mục đầu mút → ghi trang + receipt → xác nhận với M04.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- `neo4j==6.4.1`
- Migration `src/migrations/layer3/graph/` (liệt kê trong `manifest.json`)
- Queue `layer3.m03.routes.v1`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_ENABLE_LAYER3_GRAPH_RUNTIME` | Bật |
| `DATA_PLATFORM_LAYER3_GRAPH_URI/USERNAME/PASSWORD_FILE/DATABASE` | Kết nối Neo4j |

## 7. Quyết định thiết kế

- **Chỉ truy vấn tham số hóa cố định:** không cho Cypher tự do, tránh injection và tải mất kiểm soát. - **Chỉ lưu định danh và kiểu quan hệ:** thuộc tính lấy từ L3-M01.

## 8. Phụ thuộc

- Dùng: L2-M05/M06, L3-M04. - Được dùng bởi: L4-M05.
