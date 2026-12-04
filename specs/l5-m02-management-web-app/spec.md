# Đặc tả module: L5-M02 — Management Web Application (Control Plane, các màn L5-M02…M07)

> **Tài liệu as-built**, cập nhật 2026-12-03 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/frontend/management-web-app/src`](../../src/frontend/management-web-app/src) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

Ứng dụng React **Control Plane**: giao diện duy nhất của nền tảng: trang đăng nhập và 31 màn hình vận hành toàn pipeline; mỗi vai chỉ mở được màn hình và lệnh mà quản trị viên đã cấp.
Thư mục này mô tả toàn bộ web app (gồm các nhóm màn hình L5-M02 đến L5-M07, trang đăng nhập và Access Control).

## 2. Phạm vi

**Module thực hiện:**

- Nguồn & connector, phê duyệt, chạy validate/discovery.
- Pipeline: run, DAG, mở giai đoạn.
- Đầu ra: thực thể, hồ sơ 360, ngữ nghĩa, chunk & tìm kiếm.
- Chất lượng & review.
- Catalog, manifest, lineage, đồng bộ Layer 3, Knowledge Query.
- Giám sát, chính sách, audit, thiết lập.
- Đăng nhập (không có đăng ký), khóa màn hình/lệnh theo vai, trang Access Control cho quản trị viên.

**Ngoài phạm vi:**

- Không đọc DB hay gọi Layer 4 trực tiếp.
- Không hiển thị credential, bản ghi thô, nội dung file hay vector.

## 3. Kịch bản sử dụng

Luồng đầy đủ xem [hướng dẫn người vận hành](../../docs/runbooks/management-user-guide.md).

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Chỉ tạo nguồn khi backend trả `CREATE_SOURCE` trong `allowed_actions`.
- **FR-02** — Mọi lệnh ghi cần xác nhận; tải lại trang không khởi động công việc.
- **FR-03** — Polling theo loại trang: chạy 5 s, M08 3 s, M05–M07 5–10 s, tĩnh 30 s, health 10 s; dừng khi tab ẩn hoặc trạng thái kết thúc.
- **FR-04** — Mỗi thẻ có trạng thái riêng (chưa cấu hình / bị cấm / lỗi kèm correlation ID).
- **FR-05** — Phím tắt review J/K/A/R/E.
- **FR-06** — Khi gateway ở chế độ `accounts` (`/auth/config`), mọi màn hình nằm sau `AuthGate`: chưa đăng nhập → `/login?next=…` (chỉ chuyển về đường dẫn nội bộ); token bị thu hồi/hết hạn → quay lại trang đăng nhập. Chế độ khác giữ danh tính header phát triển.
- **FR-07** — Hồ sơ quyền (`/auth/me`) đọc lại mỗi 15 s và ngay sau phản hồi `FEATURE_LOCKED`/`AUTHENTICATION_REQUIRED`. Mục menu không được cấp hiện ổ khóa và không mở được; mở bằng URL thấy trang "… is locked"; nút lệnh không được cấp bị vô hiệu (`can('<action>')`); command palette ẩn màn bị khóa.
- **FR-08** — Access Control (`/administration/access-control`, chỉ quản trị viên): bảng tính năng × vai (lưu phần thay đổi kèm `revision`, khôi phục mặc định), tab tài khoản (đổi vai, bật/tắt, đặt lại mật khẩu). Settings hiển thị quyền của chính người dùng và nút đăng xuất.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Mỗi màn là một chunk (lazy) để giảm tải ban đầu.
- **NFR-02** — Trạng thái dùng hình dạng + nhãn, không chỉ màu.
- **NFR-03** — Kiểm thử accessibility bằng axe (`npm run test:a11y`).

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Tương tác người dùng |
| Ra | Lời gọi `/api/management/v1` và `/health` (danh sách trong `shared/api/routes.ts`) |

## 7. Hạn chế hiện tại

- Số liệu lag Layer 3 hiện “—”.
- Chưa có kiểm thử trình duyệt đầu-cuối (Playwright).
- Khóa màn hình là khóa ở console; dữ liệu đọc dùng chung không bị gateway chặn (xem L5-M01).
- Token phiên lưu ở localStorage (chấp nhận được vì console chỉ chạy trên 127.0.0.1).
- Một số tiện ích (theme, lịch sử truy vấn) chỉ lưu trong trình duyệt.
