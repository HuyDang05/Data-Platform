# Thiết kế kỹ thuật: L4-M03 — Structured Data Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m03_structured_retriever`](../../src/data_platform/layer4_access/m03_structured_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
public/v1 → application (execute one step) → port đọc L3-M01
```

## 2. Cấu trúc mã nguồn

```text
layer4_access/m03_structured_retriever/
  (gốc)                              composition
  application/                       ports, retrieve_structured
  domain/                            capabilities, errors, execution, hits, values
  infrastructure/                    l3_curated, m02_step, m08_context
  public/v1/                         common, retrieval
```

## 3. Luồng xử lý chính

Kiểm gate → đọc L3-M01 → kiểm phản hồi → map sang hit.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- Python thuần, port inject

## 6. Cấu hình

Bật qua composition của wiring khi L3-M01 sẵn sàng.

## 7. Quyết định thiết kế

- **Bước đơn, không retry:** điều phối nằm ở M01.

## 8. Phụ thuộc

- Dùng: L3-M01. - Được dùng bởi: M01.
