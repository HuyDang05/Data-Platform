# Hướng dẫn chạy và kiểm chứng: L5-M02 — Management Web Application (Control Plane, các màn L5-M02…M07)

> **Tài liệu as-built**, cập nhật 2026-12-03 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/frontend/management-web-app/src`](../../src/frontend/management-web-app/src) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python src/scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

`uv run python src/scripts/dev_management.py` rồi mở `http://127.0.0.1:5173` → trang đăng nhập (tài khoản tạo bằng `src/scripts/seed_management_accounts.py --apply`). Đăng nhập `reviewer`: các mục menu ngoài quyền có ổ khóa; đăng nhập `admin`: có thêm **Access Control**.

## 3. Chạy kiểm thử tự động

```powershell
cd src/frontend/management-web-app
npm run typecheck
npm run lint
npm run test
npm run test:a11y
npm run build
```
