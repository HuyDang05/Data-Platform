# Mô hình dữ liệu: L5-M02 — Management Web Application (Control Plane, các màn L5-M02…M07)

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`frontend/management-web-app/src`](../../frontend/management-web-app/src) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không có DB. Tiện ích cục bộ lưu ở localStorage.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 4. Quy tắc toàn vẹn

- Không lưu bí mật trong trình duyệt ngoài token cục bộ do người dùng tự nhập.
