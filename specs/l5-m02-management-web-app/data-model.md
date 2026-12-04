# Mô hình dữ liệu: L5-M02 — Management Web Application (Control Plane, các màn L5-M02…M07)

> **Tài liệu as-built**, cập nhật 2026-12-03 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/frontend/management-web-app/src`](../../src/frontend/management-web-app/src) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không có DB. Tiện ích cục bộ và phiên đăng nhập (username, vai, organization, token phiên) lưu ở localStorage (`dp.control-plane.session.v1`); hồ sơ quyền chỉ giữ trong bộ nhớ và đọc lại từ `/auth/me`.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 4. Quy tắc toàn vẹn

- Không lưu bí mật trong trình duyệt ngoài token phiên đăng nhập (hoặc token cục bộ do người dùng tự nhập ở chế độ `local_token`); mật khẩu không bao giờ được lưu. Đăng xuất xóa token và toàn bộ cache truy vấn.
