# Đặc tả module: L2-M02 — Database, API & MCP Ingestion

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2/database_api_mcp_ingestion`](../../src/data_platform/layer2/database_api_mcp_ingestion) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L2-M02 nạp bản ghi có cấu trúc của một tài sản đã phát hành thành các **raw envelope bất biến, gắn
checksum**. Đây là cửa vào duy nhất cho dữ liệu MongoDB của hệ thống.

## 2. Phạm vi

**Module thực hiện:**

- Đọc collection theo trang keyset qua reader công khai của Layer 1.
- Mã hóa BSON → JSON chuẩn tắc, gắn định danh `_id` và checksum cho mỗi bản ghi.
- Lưu nội dung đã mã hóa vào object store; metadata, checkpoint, drift vào PostgreSQL.
- Phục hồi từ checkpoint, không ghi đè batch đã commit.

**Ngoài phạm vi:**

- Không parse file, không chuẩn hóa giá trị, không diễn giải nghiệp vụ.
- PostgreSQL, REST/OpenAPI, MCP: **đã đặt ranh giới nhưng chưa hiện thực**; trả `L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED` trước khi gọi nhà cung cấp.

## 3. Kịch bản sử dụng

M01 gửi lệnh `INGEST_RECORDS` cho mỗi collection. Worker M02 đọc từng batch, commit, gia hạn lease,
niêm phong collection và báo tham chiếu đầu ra. Nếu worker chết giữa chừng, lần chạy lại tiếp tục từ
checkpoint cuối.

Bộ dữ liệu khóa luận: 10 collection, 57 360 bản ghi (`carts`, `channel_customers`, `order_events`,
`orders`, `payments`, `product_listings`, `promotions`, `return_requests`, `shipments`, `tickets`).

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Khử trùng lặp lệnh và mở phiên ingestion có fence (`ConsumeStep`).
- **FR-02** — Mỗi batch tối đa 500 bản ghi (chính sách cho phép 1–1000).
- **FR-03** — Mỗi bản ghi thành `RawEnvelopeV1` với định danh ổn định và checksum nội dung.
- **FR-04** — Ghi nhận schema drift: `FIELD_ADDED`, `FIELD_REMOVED`, `TYPE_CHANGED`, `MIXED_SHAPE`.
- **FR-05** — Niêm phong collection và công bố tham chiếu collection/batch; reader chỉ đọc dữ liệu đã commit.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Ghi nội dung và metadata trong cùng một đơn vị công việc; không có batch nửa vời.
- **NFR-02** — Credential được phân giải bên trong Layer 1, M02 không thấy.
- **NFR-03** — Adapter lưu cục bộ bị hồ sơ production từ chối.
- **NFR-04** — Checksum không khớp → từ chối đọc.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Lệnh M01; `StructuredAssetReadRequestV2` → `StructuredBatchV2` từ Layer 1 |
| Ra | `RawEnvelopeBatchReferenceV1`, `RawEnvelopeCollectionReferenceV1`, reader `read_raw_batch`/`read_raw_collection` (M04 dùng) |

## 7. Hạn chế hiện tại

- Chỉ route MongoDB hoạt động.
- Nạp toàn collection theo manifest; chưa có change data capture.
