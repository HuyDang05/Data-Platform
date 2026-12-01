# Mô hình dữ liệu: L5-M01 — Management Gateway

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer5_management/m01_management_gateway`](../../src/data_platform/layer5_management/m01_management_gateway) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không sở hữu bảng.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `IdentityMode` | `development_headers`, `local_token` |

## 4. Quy tắc toàn vẹn

- Không trả bí mật hoặc nội dung.
- Cách ly theo organization.
