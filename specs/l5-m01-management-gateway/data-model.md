# Mô hình dữ liệu: L5-M01 — Management Gateway

> **Tài liệu as-built**, cập nhật 2026-12-03 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer5_management/m01_management_gateway`](../../src/data_platform/layer5_management/m01_management_gateway) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không sở hữu bảng. Ở chế độ `accounts`, module sở hữu một tệp JSON tài khoản và quyền (mục 5).

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `IdentityMode` | `development_headers`, `local_token`, `accounts` |
| Vai tài khoản | `PLATFORM_ADMIN`, `OPERATOR`, `DATA_STEWARD`, `APPROVER`, `REVIEWER`, `AUDITOR` |
| Loại tính năng | `screen.<khóa menu>`, `action.<khóa lệnh>` (danh mục ở `access/features.py`) |

## 4. Quy tắc toàn vẹn

- Không trả bí mật hoặc nội dung.
- Cách ly theo organization.
- Tệp tài khoản chỉ chứa băm mật khẩu; luôn còn ít nhất một quản trị viên đang bật.

## 5. Tệp tài khoản và quyền (`management_access_file`)

| Trường | Ý nghĩa |
| --- | --- |
| `schema_version` | 1 |
| `revision`, `updated_at`, `updated_by` | Tăng mỗi lần ghi; dùng cho khóa lạc quan của trang Access Control |
| `role_features` | Ánh xạ vai → danh sách khóa tính năng (5 vai chỉnh được; vai quản trị luôn có tất cả) |
| `accounts[]` | `username`, `display_name`, `role`, `organization_id`, `enabled`, `password_hash` (`scrypt$n$r$p$salt$hash`), `session_version`, `updated_at` |

Token phiên: `dps1.<payload base64url>.<HMAC-SHA256>`; payload gồm `sub`, `sv` (`session_version`), `iat`, `exp`.
