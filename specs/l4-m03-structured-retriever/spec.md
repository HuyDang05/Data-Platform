# Đặc tả module: L4-M03 — Structured Data Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m03_structured_retriever`](../../src/data_platform/layer4_access/m03_structured_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L4-M03 thực hiện **một bước truy xuất có cấu trúc** đã được lập kế hoạch, đọc kho tuyển chọn L3-M01 và ánh xạ không mất thông tin sang evidence hit.

## 2. Phạm vi

**Module thực hiện:**

- Một lời gọi, một trang, tối đa 100 hit.
- Kiểm context/capability trước (không gọi kho nếu thiếu).
- Xác thực nguyên tử phản hồi và từng phần tử.

**Ngoài phạm vi:**

- Không HTTP, worker, lưu trữ, retry, quyền, phân giải snapshot hay sinh câu trả lời.

## 3. Kịch bản sử dụng

Hỏi thông tin khách hàng theo mã → đọc thực thể và sự thật trong L3-M01 → hit có bằng chứng.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Thiếu gate của producer → kết quả an toàn “chưa sẵn sàng” với 0 lần đọc.
- **FR-02** — Bước bắt buộc lỗi có kiểu; bước tùy chọn chỉ cảnh báo.
- **FR-03** — Không dùng cursor.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Stateless, bounded.
- **NFR-02** — Bộ lọc áp trước giới hạn.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Bước kế hoạch + ngữ cảnh |
| Ra | Evidence hit có định danh, checksum, nguồn |

## 7. Hạn chế hiện tại

- Tối đa 100 hit mỗi bước, một trang.
