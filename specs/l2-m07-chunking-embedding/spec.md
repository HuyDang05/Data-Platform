# Đặc tả module: L2-M07 — Chunking & Embedding

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m07_chunking_embedding`](../../src/data_platform/layer2_processing/m07_chunking_embedding) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L2-M07 chia nội dung chuẩn hóa (tùy chọn kèm kết quả ngữ nghĩa đã chấp nhận) thành **chunk bất biến**
có bản đồ trích dẫn, rồi tạo **tập embedding** từ vựng (BM25) và vector dày (`bge-m3`) phục vụ tìm
kiếm ở Layer 3/4.

## 2. Phạm vi

**Module thực hiện:**

- Chia chunk xác định theo dòng nguồn, đóng gói 200/500/700 token, overlap cùng tài liệu, che email/điện thoại.
- Tạo tiêu đề `SEMANTIC_TEXT` chỉ từ kết quả M06 đã chấp nhận, trích là `GENERATED_LABEL`.
- Profile A `LEXICAL` (BM25, đồng nghĩa nghiệp vụ, alias định danh); profile B `REAL_MODEL` (`BAAI/bge-m3`, 1024 chiều, CPU).
- Tìm kiếm minh họa A, B, C (hợp nhất RRF) trên kho nhỏ.
- Reader V2 cho Layer 3 vật chất hóa.

**Ngoài phạm vi:**

- Không sở hữu vector index (L3-M02).
- Không quyết định review hay phát hành (M08).

## 3. Kịch bản sử dụng

Mở M07 cho tài liệu → mỗi tài liệu một chunk set → **Build index** tạo tập embedding cho cả kho →
thử tìm kiếm tại **Chunks & Search**. Bộ dữ liệu: 120/120 PDF, 391 chunk, từ vựng 3 693 từ.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Chỉ chạy cho tài liệu (`DOCUMENTS_ONLY`); bản ghi có nút `:embedding` `DISABLED`.
- **FR-02** — Dòng giá trị thấp bị loại kèm lý do; dòng quá dài tách ở ranh giới an toàn.
- **FR-03** — Mỗi chunk có bản đồ trích dẫn code-point về dòng nguồn.
- **FR-04** — Chunk set định địa chỉ theo nội dung đầu vào: chạy lại cùng đầu vào cho đúng tập cũ.
- **FR-05** — Thiếu file model hoặc runtime sai thì chỉ chạy profile A và hiển thị lý do.
- **FR-06** — Mỗi file model được kiểm SHA-256 trước khi nạp; văn bản vượt giới hạn bị từ chối, không cắt.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Vector và bảng thuật ngữ không bao giờ đi qua gateway.
- **NFR-02** — Tập vector của phiên bản runtime khác không trộn lẫn (fingerprint khác).
- **NFR-03** — Idempotent theo effect key.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | M04 `ChunkingInputPageV2`; M06 view `ACCEPTED_ONLY` |
| Ra | Chunk set, embedding set; `ChunkEmbeddingMaterializationReaderV2` (consumer `L3-M02`); `ChunkEmbeddingReaderV1` |

## 7. Hạn chế hiện tại

- Trên bộ 26 câu hỏi: A R@1 0,85 / R@5 0,92 / MRR 0,88; B 0,62 / 0,73 / 0,67; C (RRF k=60) 0,85 / 1,00 / 0,90 (đo ngày 18/11).
- Embedding CPU chậm khi nạp model lần đầu (~13 s).
