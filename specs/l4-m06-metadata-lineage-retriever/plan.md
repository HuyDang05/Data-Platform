# Thiết kế kỹ thuật: L4-M06 — Metadata & Lineage Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m06_metadata_lineage_retriever`](../../src/data_platform/layer4_access/m06_metadata_lineage_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
ports (authority, catalog, lineage, revalidation) → adapters L3-M04
```

## 2. Cấu trúc mã nguồn

```text
layer4_access/m06_metadata_lineage_retriever/
  (gốc)                              composition
  application/                       ports, read_catalog, resolve_snapshot, revalidate_snapshot, trace_lineage
  domain/                            bindings, capabilities, catalog, completeness, errors, execution, lineage, references, values
  infrastructure/                    l3_catalog, l3_head, l3_lineage, l3_m04, m01_binding, m02_step, m08_context
  public/v1/                         authority, common, execution, result
```

## 3. Luồng xử lý chính

Phân giải snapshot → truy xuất → đánh giá đầy đủ → kiểm lại.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- Port L3-M04

## 6. Cấu hình

Bật khi L3-M04 sẵn sàng.

## 7. Quyết định thiết kế

- **Không suy đoán “latest”:** mọi snapshot phải được xác thực.

## 8. Phụ thuộc

- Dùng: L3-M04. - Được dùng bởi: M01, M02, M08.
