# Đặc tả module: L3-M03 — Knowledge Graph Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m03_knowledge_graph`](../../src/data_platform/layer3_storage/m03_knowledge_graph) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L3-M03 lưu **đồ thị thực thể – quan hệ** (Neo4j AuraDB) dựng từ nhóm `ENTITY_RESOLUTION` của manifest,
phục vụ câu hỏi quan hệ của Layer 4.

## 2. Phạm vi

**Module thực hiện:**

- Vật chất hóa node (Customer, Order, TicketComplaint, DocumentMention) và quan hệ có hướng.
- Sổ migration, biên nhận trang bất biến, membership theo manifest, current theo scope.
- Đọc NEIGHBORS và PATH tham số hóa cố định.

**Ngoài phạm vi:**

- Không công bố thuộc tính thô, payload, PII hay ID nội bộ Neo4j.
- Không thay đổi trạng thái M08.

## 3. Kịch bản sử dụng

M04 định tuyến nhóm thực thể → M03 ghi trang + receipt trong một transaction → M04 đọc lại root → chuyển current. Layer 4 hỏi “khách X liên quan đơn nào” (PATH/NEIGHBORS).

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Quan hệ cho phép: `PLACED`, `RAISED_BY`, `CONCERNS_ORDER`, `MENTIONS`, `COREFERS_WITH`, `MENTIONS_POLICY`.
- **FR-02** — Truy vấn giới hạn độ sâu 1–3, limit 1–100, theo tenant và snapshot, thứ tự xác định.
- **FR-03** — Thiếu đầu mút hoặc đầu mút trùng trong batch → lỗi đóng (fail closed).
- **FR-04** — Đọc `CURRENT` hoặc `PINNED`; con trỏ ký.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Một driver mỗi tiến trình, mỗi thao tác một session.
- **NFR-02** — Credential từ file.
- **NFR-03** — Migration chỉ tiến, idempotent, không xóa dữ liệu thật.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Route + lệnh visibility từ L3-M04; reader public L2-M05/M06 |
| Ra | `GraphReadPortV1`, kết quả `GraphReadResultV1` cho L4-M05 |

## 7. Hạn chế hiện tại

- Chưa có checkpoint bảo mật/phục hồi/hiệu năng trên môi trường cách ly.
- Phụ thuộc Neo4j AuraDB.
