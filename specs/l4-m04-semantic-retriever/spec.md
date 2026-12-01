# Đặc tả module: L4-M04 — Semantic / Vector Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m04_semantic_retriever`](../../src/data_platform/layer4_access/m04_semantic_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L4-M04 thực hiện truy xuất **từ vựng, vector dày hoặc hybrid** đã được kế hoạch và cấp quyền, trên L3-M02.

## 2. Phạm vi

**Module thực hiện:**

- Chuẩn bị truy vấn qua port (vector hoặc trọng số từ, dùng L2-M07 công khai).
- Gọi hai đường lexical và dense độc lập; **hợp nhất RRF `k=60` đúng một lần** ở đây.
- Kiểm định danh tổ chức, chính sách, snapshot, profile, rank, bằng chứng trước khi trả.

**Ngoài phạm vi:**

- Không lập kế hoạch, quyết định chính sách, sở hữu DB, nạp văn bản chunk hay ghép câu trả lời.

## 3. Kịch bản sử dụng

Câu hỏi về chính sách đổi trả → mode `HYBRID` → top-k lexical và dense → RRF → ứng viên có con trỏ bằng chứng.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Mode tường minh không tự hạ cấp.
- **FR-02** — Thiếu capability trả `NOT_READY`, không chuẩn bị hay tìm.
- **FR-03** — Retry hữu hạn, chỉ lỗi tạm thời, trong deadline gốc.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Kết quả chỉ là con trỏ, không chứa văn bản, vector, trọng số.
- **NFR-02** — Telemetry chỉ có mã, số đếm, checksum, độ trễ giới hạn.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Bước kế hoạch semantic |
| Ra | Ứng viên có artifact/evidence identity |

## 7. Hạn chế hiện tại

- Chất lượng phụ thuộc profile M07; số đo A/B/C xem spec L2-M07.
