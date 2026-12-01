# Đặc tả module: L4-M06 — Metadata & Lineage Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m06_metadata_lineage_retriever`](../../src/data_platform/layer4_access/m06_metadata_lineage_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L4-M06 là **thẩm quyền snapshot** và truy vết lineage của Layer 4 trên catalog L3-M04.

## 2. Phạm vi

**Module thực hiện:**

- Xác định snapshot chính xác (CURRENT/PINNED).
- Catalog metadata lọc theo producer, lineage có kiểu, đánh giá độ đầy đủ theo claim, kiểm lại trước khi trả.

**Ngoài phạm vi:**

- Không sở hữu DB, manifest, receipt, lineage hay chính sách; không rơi về bảng producer.

## 3. Kịch bản sử dụng

Hỏi “dữ liệu này đến từ đâu” → TRACE từ thực thể về manifest, run, nguồn Layer 1.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — CURRENT cần completed-receipt; PINNED cần quyền lịch sử.
- **FR-02** — TRACE cần selector, node/cạnh có kiểu và bằng chứng vị trí.
- **FR-03** — Cursor/cache tắt.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Chẩn đoán không chứa nội dung, token, PII, SQL, DSN.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Yêu cầu snapshot/lineage |
| Ra | Snapshot, lineage, trạng thái đầy đủ |

## 7. Hạn chế hiện tại

- Lineage `PARTIAL` khi tham chiếu nguồn chưa phân giải (task L3-M04 chạy mỗi 5 phút).
- `data_platform.layer4_access.metadata_lineage` là shim đã deprecate.
