# Đặc tả module: L2-M05 — Entity Resolution & Record Linkage

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m05_entity_resolution`](../../src/data_platform/layer2_processing/m05_entity_resolution) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L2-M05 xác định bản ghi chuẩn hóa và các đề cập trong tài liệu nào là **cùng một thực thể thật**,
dựng thực thể chuẩn (canonical) và quan hệ có kiểu, kèm bằng chứng cho mọi quyết định. Đây là nơi tạo
**liên kết chéo nguồn** giữa MongoDB và PDF.

## 2. Phạm vi

**Module thực hiện:**

- Thực thể: `CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`, `DOCUMENT_MENTION`.
- Quan hệ: `PLACED`, `RAISED_BY`, `CONCERNS_ORDER`, `MENTIONS`, `COREFERS_WITH`, `MENTIONS_POLICY`.
- Trích đề cập trong tài liệu: mã khách/đơn/ticket, email, điện thoại, tham chiếu chính sách; alias mã (`QH-ORD-YYYY-NNNNNN`).
- Sinh ứng viên bằng blocking, chấm điểm, quyết định theo vùng, survivorship, snapshot và merge/split.
- Hàng đợi review và quản lý chính sách, gold set, đánh giá, promotion.

**Ngoài phạm vi:**

- Không gán ý nghĩa nghiệp vụ (M06).
- Không có đường quyết định bằng LLM.
- Không đọc nguồn trực tiếp, chỉ đọc đầu ra công khai của M04.

## 3. Kịch bản sử dụng

Trên **Stage Orchestration**, chọn run MongoDB và run Drive cùng lúc → M05 chạy một lượt có thứ tự.
Mã đơn hàng trong PDF liên kết tất định với đơn hàng MongoDB; trùng email/điện thoại đi vào hàng
đợi review.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Xung đột `FATAL` → `NO_LINK`.
- **FR-02** — Tầng tất định: cùng định danh tin cậy hoặc tham chiếu kiểu chính xác, không có xung đột cần xem → `AUTO_LINK`; có → `NEEDS_REVIEW`.
- **FR-03** — Còn lại chấm điểm: dưới 7000 bp → `NO_LINK`; tự liên kết theo điểm (9000 bp) **đang tắt** (`auto_link_enabled = false`) nên đi review.
- **FR-04** — Blocking index chung toàn tổ chức nên liên kết được chéo nguồn.
- **FR-05** — Cặp chưa quyết định không tạo quan hệ.
- **FR-06** — Chạy lại tôn trọng quyết định của con người.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Phải chạy **đúng một worker**: hai consumer song song sẽ đua lookup/add trên index và sót cặp khác nguồn.
- **NFR-02** — Mọi quyết định có bằng chứng và provenance.
- **NFR-03** — Batch đầu ra đầy đủ và gắn checksum.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | `read_normalized_page` / `ChunkingInputPageV2` của M04 |
| Ra | `public/v1` (candidates, decisions, entities, relations, evaluation, reader); `public/v2` reader bền (batch, thực thể, thành viên, lân cận 1 hop, tra chính xác, review) cho M06, M08, L3 |

## 7. Hạn chế hiện tại

- Chưa promote phân đoạn nào cho tự liên kết theo điểm; cần đánh giá gold set giữ riêng.
- Throughput bị giới hạn bởi yêu cầu một worker.
