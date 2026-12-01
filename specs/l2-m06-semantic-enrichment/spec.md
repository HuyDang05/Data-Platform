# Đặc tả module: L2-M06 — Semantic Enrichment & Relation Extraction

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m06_semantic_enrichment`](../../src/data_platform/layer2_processing/m06_semantic_enrichment) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L2-M06 biến sự thật sạch (đầu ra M04) và đồ thị M05 thành **kết quả mức nghiệp vụ**: loại tài liệu,
chủ đề, claim, quan hệ, số đếm, giá trị dẫn xuất, đánh giá SLA, tóm tắt. Mỗi kết quả kèm bằng chứng
chính xác, độ tin cậy SEMCONF-1 và trạng thái xử lý.

## 2. Phạm vi

**Module thực hiện:**

- Luật tất định: phép chiếu quan hệ M05, đếm quan hệ, tính toán theo chính sách ghim (điểm 10000, máy chấp nhận).
- Luật heuristic: từ khóa trên văn bản không tin cậy (loại, chủ đề, claim), điểm bị chặn dưới ngưỡng tự chấp nhận.
- Hỗ trợ mô hình tùy chọn (Gemini, `SINGLE_AGENT`) cho tài liệu mà luật không giải quyết được.
- Phân xử `CORROBORATED` / `MODEL_ONLY` / `CONFLICT`; áp quyết định review của M08.

**Ngoài phạm vi:**

- Không chia chunk, embed, phát hành manifest hay ghi Layer 3.
- Không tự đặt ý nghĩa trường ngoài chính sách trong registry.

## 3. Kịch bản sử dụng

Mở M06 từ **Stage Orchestration**. Bản ghi MongoDB cho `relation.placed`, `customer.order_count`,
`ticket.first_response_sla`…; tài liệu cho `document.type`, `document.topic.*`, `document.claim.*`,
`document.summary`. Kết quả cần người xem được đưa vào M08.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Mỗi kết quả có bằng chứng (bản ghi/phần tử M04, thực thể/quan hệ M05), điểm và disposition `ACCEPTED`/`REVIEW_REQUIRED`/`REJECTED`.
- **FR-02** — Chỉ gọi mô hình khi `m06_model_status()` là `CONFIGURED` và theo `call_when` (mặc định `UNCLASSIFIED`).
- **FR-03** — Mọi chủ đề/claim/loại do mô hình trả về phải trích nguyên văn đúng dòng được dẫn, nếu không bị loại.
- **FR-04** — `document.summary` chỉ do mô hình tạo và luôn phải review.
- **FR-05** — Có cache câu trả lời (`m06_invocations`), ngân sách theo bước/ngày và circuit breaker; luật vẫn chạy khi mô hình lỗi.
- **FR-06** — Review M08 tạo phiên bản n+1 bất biến và chuyển head; chạy lại trên đầu vào không đổi giữ quyết định.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Nội dung gửi mô hình là dữ liệu không tin cậy; câu trả lời phải kiểm chứng.
- **NFR-02** — Khóa API chỉ đọc từ file, không in ra log.
- **NFR-03** — Kết quả tất định lặp lại giống nhau.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Reader công khai M04 và M05 |
| Ra | `SemanticBatchReader` (`public/v1`): batch, trang theo view, thân/payload hàng loạt → M07, M08, L3 |

## 7. Hạn chế hiện tại

- Chất lượng heuristic phụ thuộc từ khóa tiếng Việt của bộ dữ liệu.
- Gói Gemini miễn phí giới hạn 5 req/phút, 200/ngày (cấu hình được); hết quota thì chỉ chạy luật.
