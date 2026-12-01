# Đặc tả module: L2-M04 — Data Cleaning & Normalization

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m04_cleaning_normalization`](../../src/data_platform/layer2_processing/m04_cleaning_normalization) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L2-M04 biến raw envelope (M02) và extraction (M03) thành **đầu ra chuẩn hóa gắn bằng chứng** theo
chính sách được ghim bằng checksum. Đây là bước bảo đảm chất lượng dữ liệu trước khi liên kết thực
thể.

## 2. Phạm vi

**Module thực hiện:**

- Bản ghi: mỗi trường có trạng thái đóng và giá trị chuẩn theo kiểu (mã, email, điện thoại, thời điểm, tiền, số, boolean, enum, mảng, cấu trúc).
- Tài liệu: phần tử chuẩn hóa có thứ tự đọc, đường dẫn tiêu đề, phân loại bảo mật, trích dẫn về M03.
- Quan sát schema drift, nhóm trùng lặp, cạnh lineage và sự kiện biến đổi.
- Quản lý chính sách/assignment chuẩn hóa.

**Ngoài phạm vi:**

- Không dùng LLM, không suy đoán hay bù giá trị thiếu.
- Không hợp nhất thực thể giữa các nguồn (M05). Không ghi Layer 3.

## 3. Kịch bản sử dụng

Sau khi M02/M03 xong, M04 tự chạy: đọc tham chiếu chính xác, áp chính sách của collection (ví dụ
`orders`, `tickets`, `channel_customers`), niêm phong batch. Console xem tóm tắt ở tab Output của
Processing run details; chính sách xem ở **Policies**.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Trạng thái trường: `VALID`, `MISSING`, `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED`.
- **FR-02** — Một chính sách mapping (phiên bản 1.0) cho mỗi collection trong 10 collection thương mại.
- **FR-03** — Phần tử tài liệu: `HEADING`, `PARAGRAPH`, `LIST_ITEM`, `TABLE_ROW`, `CELL`, `CODE_BLOCK`, `JSON_BLOCK`…
- **FR-04** — Phân loại `PUBLIC`/`INTERNAL`/`CONFIDENTIAL`/`RESTRICTED`.
- **FR-05** — Batch niêm phong, đọc theo trang có checksum qua `public/v1` và `public/v2`.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Xác định: cùng đầu vào + cùng chính sách → cùng đầu ra.
- **NFR-02** — Mỗi giá trị truy được về bản ghi/phần tử gốc qua lineage.
- **NFR-03** — Nội dung nằm trong object store mã hóa; DB chỉ giữ con trỏ đã kiểm checksum.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Reader công khai của M02/M03 |
| Ra | `read_normalized_page` (v1; M05, M06, M08), `ChunkingInputPageV2` và `resolve_evidence_v2` (v2; M06, M07, M08) |

## 7. Hạn chế hiện tại

- Chính sách commerce gắn với bộ dữ liệu khóa luận; collection mới cần viết mapping.
- Chính sách chỉ đọc trên console.
