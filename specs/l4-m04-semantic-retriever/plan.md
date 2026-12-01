# Thiết kế kỹ thuật: L4-M04 — Semantic / Vector Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m04_semantic_retriever`](../../src/data_platform/layer4_access/m04_semantic_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
query preparation port (L2-M07) + vector search port (L3-M02) → RRF → ứng viên
```

## 2. Cấu trúc mã nguồn

```text
layer4_access/m04_semantic_retriever/
  (gốc)                              composition
  application/                       ports, retrieve_semantic
  domain/                            bindings, candidates, errors, execution, fusion, values
  infrastructure/                    l3_vector, m02_plan, query_preparation
  public/v1/                         common, retrieval
```

## 3. Luồng xử lý chính

Chuẩn bị → lexical ∥ dense → kiểm định danh → RRF → trả.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- RRF k=60
- pgvector qua L3-M02

## 6. Cấu hình

Bật khi L3-M02 và chuẩn bị truy vấn L2-M07 sẵn sàng.

## 7. Quyết định thiết kế

- **Hợp nhất ở Layer 4** để mỗi profile đo được riêng.

## 8. Phụ thuộc

- Dùng: L3-M02, L2-M07 (query prep), L3-M04 (projection). - Được dùng bởi: M01.
