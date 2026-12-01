# Thiết kế kỹ thuật: L4-M05 — Knowledge Graph Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m05_graph_retriever`](../../src/data_platform/layer4_access/m05_graph_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
public/v1 → application → port L3-M03
```

## 2. Cấu trúc mã nguồn

```text
layer4_access/m05_graph_retriever/
  (gốc)                              composition
  application/                       ports, retrieve_graph
  domain/                            bindings, candidates, capabilities, errors, execution, topology, values
  infrastructure/                    l3_graph, m02_plan, m08_context
  public/v1/                         common, retrieval
```

## 3. Luồng xử lý chính

Gate → dịch yêu cầu → đọc L3-M03 → admission topology → ứng viên.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- Port L3-M03

## 6. Cấu hình

Bật khi L3-M03 sẵn sàng.

## 7. Quyết định thiết kế

- **Không đảo chiều cạnh** để giữ đúng ngữ nghĩa quan hệ.

## 8. Phụ thuộc

- Dùng: L3-M03. - Được dùng bởi: M01.
