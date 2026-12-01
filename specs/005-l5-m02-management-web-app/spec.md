# Đặc tả module: L5-M02 — Management Web Application (Control Plane, các màn L5-M02…M07)

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`frontend/management-web-app/src`](../../frontend/management-web-app/src) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

Ứng dụng React **Control Plane**: giao diện duy nhất của nền tảng, 30 màn hình vận hành toàn pipeline.
Thư mục `005` mô tả toàn bộ web app (gồm các nhóm màn hình L5-M02 đến L5-M07).

## 2. Phạm vi

**Module thực hiện:**

- Nguồn & connector, phê duyệt, chạy validate/discovery.
- Pipeline: run, DAG, mở giai đoạn.
- Đầu ra: thực thể, hồ sơ 360, ngữ nghĩa, chunk & tìm kiếm.
- Chất lượng & review.
- Catalog, manifest, lineage, đồng bộ Layer 3, Knowledge Query.
- Giám sát, chính sách, audit, thiết lập.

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
- Chưa có kiểm thử trình duyệt đầu-cuối.
- Một số tiện ích (theme, lịch sử truy vấn) chỉ lưu trong trình duyệt.
