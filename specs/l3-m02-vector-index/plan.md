# Thiết kế kỹ thuật: L3-M02 — Vector Index

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m02_vector_index`](../../src/data_platform/layer3_storage/m02_vector_index) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
public/v1   write / search / visibility ports
application WriteVectorPage, ReconcileArtifact, ApplyVectorVisibility, SearchDense, SearchLexical
domain      định danh, chunk/citation, dense, lexical, root L3-M02-VECTOR-ROOT-1
infrastructure db (repositories, exact dense, HNSW, lexical, capability probe), adapters M07/M04
workers     layer3.m02.vector-materialization.v1
```

## 2. Cấu trúc mã nguồn

```text
layer3_storage/m02_vector_index/
  (gốc)                              composition
  application/                       apply_visibility, describe_profiles, materialize_page, materialize_route, project_hits, read_chunk_content, reconcile_artifact, search_common, search_dense, search_lexical
  domain/                            canonicalization, chunks, dense, errors, identities, lexical, materialization, membership, search
  infrastructure/                    audit
  infrastructure/adapters/           m04_metadata, m04_visibility, m07_materialization
  infrastructure/db/                 capabilities, dense_exact, dense_hnsw, lexical_search, membership, models, repositories, runtime
  ports/                             audit, materialization_reader, metadata_authority, repositories, search
  public/v1/                         common, content, profiles, search, visibility, write
  workers/                           registration, tasks
```

## 3. Luồng xử lý chính

Đọc trang M07 → kiểm từng mục → receipt M04 → commit nội dung + receipt trang → reconcile → `VERIFIED` → visibility.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- PostgreSQL + pgvector (HNSW m mặc định, `ef_construction=64`), `sparsevec` khi pgvector ≥ 0.7
- Migration `l3m02_0001…0004`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_ENABLE_LAYER3_VECTOR_RUNTIME` | Bật module |
| `layer3_vector_pool_size`, `…_page_limit`, `…_writer_role`, `…_reader_role`, `…_hnsw_parity_gate_passed`, `…_hnsw_ef_search` | Tinh chỉnh |

## 7. Quyết định thiết kế

- **Hai tập kết quả A/B riêng:** hợp nhất là chính sách phục vụ của Layer 4.
- **Term weights là chuẩn, `sparse_projection` là dẫn xuất.**
- **Exact là oracle:** tìm xấp xỉ chỉ bật khi chứng minh tương đương.

## 8. Phụ thuộc

- Dùng: L2-M07, L3-M04. - Được dùng bởi: L4-M04.
