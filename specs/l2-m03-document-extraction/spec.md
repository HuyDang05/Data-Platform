# Đặc tả module: L2-M03 — Document Content Extraction

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m03_document_extraction`](../../src/data_platform/layer2_processing/m03_document_extraction) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L2-M03 trích xuất nội dung file Google Drive đã phát hành thành **phiên bản tài liệu bất biến** gồm
các phần tử có thứ tự và trích dẫn ổn định — nền tảng cho truy xuất có dẫn chứng.

## 2. Phạm vi

**Module thực hiện:**

- Đọc file qua reader file bất biến v2 của Layer 1, xác minh phiên bản, `modifiedTime`, MD5, SHA-256.
- Định tuyến theo MIME khai báo và chữ ký file thực.
- Parse PDF (`pypdf`), DOCX (`python-docx`), TXT UTF-8 trong tiến trình con có giới hạn.
- Niêm phong `DocumentVersionV1` với `DocumentElementV1` và `CitationLocatorV1`.

**Ngoài phạm vi:**

- Không OCR, ảnh, tài liệu Google-native, CSV, SharePoint, S3.
- Không dùng LLM; nội dung kiểu lệnh (prompt injection) chỉ là dữ liệu.

## 3. Kịch bản sử dụng

M01 gửi bước đọc cho từng file → M03 tải, xác minh checksum, parse trong tiến trình con, niêm phong
tài liệu, báo tham chiếu extraction batch. File hỏng hoặc quá giới hạn bị cách ly (`QUARANTINED`)
mà không làm sập worker. Bộ dữ liệu khóa luận: 120 PDF.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Xác minh định danh file và checksum trước khi parse.
- **FR-02** — Định tuyến theo MIME **và** chữ ký; không khớp thì từ chối.
- **FR-03** — Giới hạn: file ≤ 100 MiB, đơn vị ≤ 8 MiB/500 phần tử, parser timeout 30 s, PDF ≤ 10 000 trang.
- **FR-04** — DOCX có chống zip bomb (kích thước giải nén, tỉ lệ nén, số entry, độ sâu đường dẫn).
- **FR-05** — Trích dẫn: PDF theo trang; DOCX theo đoạn hoặc ô bảng.
- **FR-06** — Chỉ công bố tài liệu hoàn chỉnh.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Parser chạy cách ly trong subprocess để lỗi/treo không ảnh hưởng worker.
- **NFR-02** — Nội dung được mã hóa trong object store.
- **NFR-03** — Kết quả xác định (deterministic) cho cùng đầu vào và phiên bản parser; ghi provenance parser.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Lệnh M01; file reader v2 của Layer 1 |
| Ra | Reader gốc đã niêm phong: `read_extraction_page`, `resolve_extraction_batch_reference` (M04 dùng) |

## 7. Hạn chế hiện tại

- PDF dạng ảnh quét không có chữ sẽ không trích được (chưa OCR).
