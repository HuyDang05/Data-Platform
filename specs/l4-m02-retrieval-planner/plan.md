# Thiết kế kỹ thuật: L4-M02 — Retrieval Planner & Router

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m02_retrieval_planner`](../../src/data_platform/layer4_access/m02_retrieval_planner) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
wiring/understanding.py → planning.py → retrieval_planner (domain, public/v1)
```

## 2. Cấu trúc mã nguồn

```text
layer4_access/m02_retrieval_planner/
  (gốc)                              composition
  application/                       plan_retrieval, ports
  domain/                            budgets, canonicalization, capabilities, errors, filters, plans, rules, steps, values
  infrastructure/                    authorized_context, capability_profile, snapshot_context
  public/v1/                         common, planning
```

## 3. Luồng xử lý chính

Đọc câu hỏi → intent + định danh → kiểm capability → DAG bước truy xuất.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- Python thuần, Unicode folding, regex

## 6. Cấu hình

Không có biến riêng.

## 7. Quyết định thiết kế

- **Luật thay mô hình:** tái lập, giải thích được, không gửi dữ liệu ra ngoài. - **Không hạ cấp âm thầm.**

## 8. Phụ thuộc

- Dùng: M06 (snapshot), M08 (quyền). - Được dùng bởi: M01.
