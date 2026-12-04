# Hướng dẫn chạy và kiểm chứng: L5-M01 — Management Gateway

> **Tài liệu as-built**, cập nhật 2026-12-03 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer5_management/m01_management_gateway`](../../src/data_platform/layer5_management/m01_management_gateway) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python src/scripts/seed_management_accounts.py --apply   # một lần: tạo tài khoản, in mật khẩu
uv run python src/scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

1. `GET /api/management/v1/auth/config` → `{"mode": "accounts", "sign_in_required": true, …}`.
2. Mở console `http://127.0.0.1:5173` → trang đăng nhập; đăng nhập `operator`.
3. Đăng nhập `admin` → **Access Control**, bỏ *Control processing runs* của Operator, **Save**.
4. Quay lại phiên `operator`: trong 15 s các nút điều khiển run bị vô hiệu; gọi API trực tiếp trả `403 FEATURE_LOCKED`.
5. OpenAPI ở `http://127.0.0.1:8000/docs` (route quản lý cần header `Authorization: Bearer <token>`).

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer5_management/m01_management_gateway --no-cov -q
```

## 4. Mã lỗi thường gặp

| Mã | Ý nghĩa / cách xử lý |
| --- | --- |
| `MANAGEMENT_FORBIDDEN` | Thiếu vai cho thao tác (hoặc không phải quản trị viên ở `/access-control`). |
| `AUTHENTICATION_REQUIRED` | Chưa đăng nhập, token hết hạn hoặc phiên đã bị thu hồi. |
| `INVALID_CREDENTIALS` | Sai tên đăng nhập hoặc mật khẩu (thông báo chung). |
| `ACCOUNT_TEMPORARILY_LOCKED` | Sai 5 lần; chờ 60 s. |
| `FEATURE_LOCKED` | Quản trị viên chưa cấp tính năng cho vai này. |
| `ACCOUNTS_NOT_PROVISIONED` | Chưa tạo tài khoản; chạy `seed_management_accounts.py --apply` rồi khởi động lại. |
| `ACCESS_REVISION_CONFLICT` | Quyền đã đổi sau khi tải trang Access Control; tải lại rồi lưu. |
| `MANAGEMENT_NOT_COMPOSED` | Phần runtime tương ứng chưa bật. |
| `L4_RUNTIME_DISABLED` | Layer 4 chưa bật. |
