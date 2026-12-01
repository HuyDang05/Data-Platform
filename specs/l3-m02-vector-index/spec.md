# Đặc tả module: L3-M02 — Vector Index

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m02_vector_index`](../../src/data_platform/layer3_storage/m02_vector_index) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L3-M02 lưu đúng các nhóm `CHUNK_SETS` và `EMBEDDING_SETS` của manifest M08 (PostgreSQL + pgvector,
schema `layer3_vector`) và phục vụ Layer 4 tìm top-k **từ vựng** và **vector dày** tách biệt.

## 2. Phạm vi

**Module thực hiện:**

- Đọc qua reader V2 của L2-M07 với route chính xác.
- Kiểm checksum, citation map, vector 1024 float32 chuẩn hóa, trọng số từ vựng.
- Tìm dense `EXACT`/HNSW và lexical; lọc tenant, scope, classification.
- Reconcile artifact và đổi current theo lệnh M04.

**Ngoài phạm vi:**

- Không chunk, mask, embed, tokenize, tính lại IDF, rerank hay RRF (Layer 4 hợp nhất).
- Không có HTTP nghiệp vụ; không cấp receipt hay chọn head.

## 3. Kịch bản sử dụng

Manifest file được định tuyến sang M02; worker ghi trang (100–500 mục), reconcile root khớp M07 thì `VERIFIED`, sau đó M04 chuyển head; Layer 4 tìm theo câu hỏi đã chuẩn bị (vector hoặc trọng số từ).

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Cùng identity/version khác checksum → `L3-M02-INTEGRITY-CONFLICT`, không ghi đè.
- **FR-02** — Artifact chỉ `VERIFIED` khi đủ trang, đúng số lượng, root chủ sở hữu tái lập được.
- **FR-03** — Dense: `EXACT` (oracle, luôn là fallback), `HNSW_STRICT_ITERATIVE`, `HNSW_BOUNDED_WITH_EXACT_FALLBACK`.
- **FR-04** — Chỉ dùng tìm xấp xỉ khi cổng parity HNSW đạt và người gọi không yêu cầu `EXACT`.
- **FR-05** — Tìm kiếm yêu cầu vai reader và scope; CONFIDENTIAL/RESTRICTED cần scope `pii`.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Bảng nội dung bất biến, writer chỉ INSERT; reader chỉ SELECT + audit.
- **NFR-02** — Resume từ checkpoint M04, replay trang cuối là `UNCHANGED`.
- **NFR-03** — Mọi từ chối trả cùng hình dạng, không lộ payload.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | `ChunkEmbeddingMaterializationReaderV2` (M07); lệnh/receipt từ L3-M04 |
| Ra | `VectorWritePortV1`, `VectorSearchPortV1`, `VectorVisibilityPortV1` (DRAFT) cho Layer 4 |

## 7. Hạn chế hiện tại

- Chưa nghiệm thu pgvector/HNSW trên môi trường cách ly (recall, plan, độ trễ).
- Cần extension `vector`; không nằm trong `OrderedMigrationRunner` (phải chạy `migrate-layer3`).
