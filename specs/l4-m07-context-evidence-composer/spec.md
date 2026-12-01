# Đặc tả module: L4-M07 — Context & Evidence Composer

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m07_context_evidence_composer`](../../src/data_platform/layer4_access/m07_context_evidence_composer) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L4-M07 **ghép tất định** các kết quả đã qua PRE thành ngữ cảnh có bằng chứng và trích dẫn, đánh dấu rõ chỗ còn thiếu.

## 2. Phạm vi

**Module thực hiện:**

- Nhận kết quả M03–M06 qua adapter public V1 nghiêm ngặt.
- Công bố `compose-request.v1`, `composed-context.v1` (DRAFT).
- Mọi thiếu hụt (văn bản, bằng chứng cạnh, lineage, locator, chính sách) là gap tường minh.

**Ngoài phạm vi:**

- Không truy xuất, nạp văn bản, tính RRF, quyết định chính sách; **không sinh câu trả lời bằng mô hình**.

## 3. Kịch bản sử dụng

Kết quả graph + structured cho một khách được ghép: assertion, evidence, citation, gap.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Ngữ cảnh chưa an toàn cho client trước khi M08 POST và M01 serialize.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Tất định, request-local.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Hit đã PRE-authorized |
| Ra | Composed context có citation và gap |

## 7. Hạn chế hiện tại

- Trả bằng chứng và dữ liệu, không viết câu trả lời ngôn ngữ tự nhiên.
