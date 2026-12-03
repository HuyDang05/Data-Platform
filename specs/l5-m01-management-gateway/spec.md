# Đặc tả module: L5-M01 — Management Gateway

> **Tài liệu as-built**, cập nhật 2026-12-03 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer5_management/m01_management_gateway`](../../src/data_platform/layer5_management/m01_management_gateway) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L5-M01 là **cổng API an toàn cho trình duyệt** (`/api/management/v1`). Mọi thao tác và dữ liệu hiển
thị trên console đi qua đây; trình duyệt không bao giờ chạm trực tiếp vào database, vault hay Layer 3.

## 2. Phạm vi

**Module thực hiện:**

- Chiếu dữ liệu và lệnh cho nguồn/connector/discovery/phê duyệt (Layer 1).
- Giám sát và điều khiển pipeline, đầu ra M04–M08, review, quality (Layer 2).
- Trạng thái, catalog, lineage, resync (Layer 3).
- Cầu nối truy vấn tri thức tới Layer 4, chính sách và audit.
- Danh tính: đăng nhập bằng tài khoản nội bộ và ma trận quyền theo vai do quản trị viên chỉnh; cache đọc, che dữ liệu nhạy cảm.

**Ngoài phạm vi:**

- Không trả credential, bản ghi thô, nội dung file hay vector.
- Không truy cập thẳng schema của module khác; chỉ qua port công khai.
- Không có đăng ký tài khoản (nền tảng nội bộ), không có OIDC/SSO.

## 3. Kịch bản sử dụng

Người dùng đăng nhập (`POST /auth/login`) và nhận token phiên; console gọi `GET /api/management/v1/layer2/runs` để hiển thị run; người vận hành mở giai đoạn bằng `POST …/actions/start`. Quản trị viên khóa lệnh *Start stages* cho vai Operator trong Access Control → lần gọi kế tiếp của Operator bị từ chối `403 FEATURE_LOCKED` và console vô hiệu nút đó.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Danh tính mặc định `development_headers` (`X-Organization-ID`, `X-Principal-ID`, `X-Roles`) — chỉ an toàn vì API bind 127.0.0.1.
- **FR-02** — Chế độ `local_token`: bắt buộc bearer token, principal do server đặt, `X-Roles` chỉ thu hẹp `management_v1_roles`.
- **FR-03** — Mọi lệnh ghi cần vai phù hợp, lệnh lặp dùng idempotency key.
- **FR-04** — Cache đọc nặng: tươi 3 s, stale-while-revalidate tới 30 s, xóa khi có lệnh ghi; làm ấm lúc khởi động.
- **FR-05** — Lỗi trả `application/problem+json` có mã an toàn và correlation ID.
- **FR-06** — Chế độ `accounts`: đăng nhập bằng tài khoản nội bộ (`/auth/login`, không có đăng ký), mật khẩu băm scrypt, token phiên ký HMAC (mặc định 8 giờ). Tài khoản sở hữu principal, vai và organization; header danh tính của trình duyệt bị thay thế. Sai mật khẩu 5 lần → khóa 60 s. Chỉ `/auth/config` và `/auth/login` công khai.
- **FR-07** — Ma trận quyền: mỗi màn hình (`screen.*`) và lệnh (`action.*`) được cấp theo vai; `PLATFORM_ADMIN`/`ADMINISTRATOR` luôn có tất cả và không chỉnh được. Mặc định tái hiện kiểm tra vai cũ. Middleware đối chiếu route với tính năng (`access/features.py`): lệnh không được cấp → `403 FEATURE_LOCKED`; lệnh được cấp → kiểm tra vai tĩnh `_actor` của handler được bỏ qua.
- **FR-08** — Chỉ quản trị viên dùng `/access-control`: sửa ma trận (khóa lạc quan theo `revision`, xung đột → 409), đổi vai, bật/tắt tài khoản, đặt lại mật khẩu (kết thúc mọi phiên của tài khoản). Không tự hạ quyền/tự khóa, luôn còn ít nhất một quản trị viên.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Quy tắc đọc: **không gọi layer khác khi đang giữ unit of work** (dùng chung connection pool; nguyên nhân lỗi 500/503 đã sửa).
- **NFR-02** — Mỗi màn hình có thể gọi khoảng 10 request đồng thời; API được cấp pool riêng 8 + 8.
- **NFR-03** — Không có hiệu ứng khi chỉ tải trang.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | HTTP từ React app |
| Ra | JSON an toàn; lệnh tới L1–L4 |

## 7. Hạn chế hiện tại

- Chưa có OIDC/SSO; tài khoản lưu ở tệp cục bộ `.runtime/management/access-control.json`.
- Khóa màn hình là khóa ở console; gateway chỉ chặn endpoint riêng của màn (Audit Log, Policies, Lineage), các API đọc dùng chung vẫn đọc được.
- Thay đổi ở Access Control không ghi vào audit explorer (chỉ lưu `updated_by`/`revision` trong tệp).
- Bootstrap mở tệp tài khoản lúc khởi động: tạo tài khoản lần đầu xong cần khởi động lại API.
- Một số cảnh báo/thông báo được tổng hợp ở trình duyệt bằng polling vì chưa có kho cảnh báo.
