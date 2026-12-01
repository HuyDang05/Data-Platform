# Đặc tả module: L4-M05 — Knowledge Graph Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m05_graph_retriever`](../../src/data_platform/layer4_access/m05_graph_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L4-M05 thực hiện **một bước đồ thị** có giới hạn trên L3-M03, giữ nguyên chiều cạnh lưu và ánh xạ thành ứng viên bằng chứng.

## 2. Phạm vi

**Module thực hiện:**

- Kiểm tính nhất quán yêu cầu và gate trước khi duyệt.
- Dịch sang yêu cầu công khai của L3-M03, nhận topology nguyên tử.
- Giữ source/target gốc; hướng duyệt là giá trị `FORWARD`/`REVERSE` riêng.

**Ngoài phạm vi:**

- Không truy vấn Neo4j trực tiếp, không phân giải tên, không nạp bằng chứng hay ghép câu trả lời.

## 3. Kịch bản sử dụng

“khách QH-CUST-000026 có đơn nào” → NEIGHBORS/PATH → node và cạnh `PLACED`.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — CURRENT cần head/receipt/projection chính xác; PINNED cần manifest, lý do và quyền.
- **FR-02** — Thiếu nghĩa vụ/bằng chứng binding → đóng, không gọi graph.
- **FR-03** — Thiếu con trỏ bằng chứng cạnh giữ `EDGE_POINTER_MISSING`, không tự bịa.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Request-scoped, không cache, không job nền.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Bước graph đã được cấp quyền |
| Ra | Node/cạnh ứng viên bằng chứng |

## 7. Hạn chế hiện tại

- Độ sâu và số kết quả bị chặn bởi L3-M03 (1–3, 1–100).
