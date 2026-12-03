# Đặc tả module: L2-M08 — Quality Validation, Review & Publication

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m08_quality_review`](../../src/data_platform/layer2_processing/m08_quality_review) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L2-M08 là **cổng chất lượng** cuối Layer 2: đánh giá đầu ra chính xác của một run đã xong, phát hành
phần được chấp nhận thành **manifest bất biến gồm tham chiếu chính xác**, và chuyển quyết định review
của con người về module sở hữu (M06).

## 2. Phạm vi

**Module thực hiện:**

- Đánh giá theo *đơn vị* (một tài liệu hoặc một collection bản ghi) bằng 18 luật tất định `thesis-m08-rules-v1`.
- Tạo yêu cầu review cho mọi kết quả M06 `REVIEW_REQUIRED`.
- Phát hành manifest, đổi head bằng CAS, đánh dấu bản trước `SUPERSEDED`, outbox, audit, chỉ mục đối tượng đã phát hành.
- Nhận APPROVE/REJECT và đối soát hiệu ứng ở M06.
- Ghi tiến độ để console theo dõi.

**Ngoài phạm vi:**

- Không phục vụ truy xuất (Layer 3/4).
- EDIT/REWORK, thu hồi, legal hold, retention, LLM critic: ngoài phạm vi khóa luận.

## 3. Kịch bản sử dụng

**Stage Orchestration ④** → M08 cho run MongoDB trước, rồi run file. Run MongoDB `PASS`, manifest
`COMPLETE` (21 170 tham chiếu). Run file `REVIEW_REQUIRED`, manifest `PARTIAL` (1 390 tham chiếu,
332 omission `REVIEW_PENDING`) — số liệu chạy thật ngày 20/11. Sau khi review, chạy lại M08 để phát
hành phiên bản kế tiếp.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Đầu vào bị chặn: `RUN_OUTPUT_SET` là digest mọi đầu ra tiền nhiệm; M08 tự dẫn lại từ run (QR-002).
- **FR-02** — Đọc chỉ qua reader công khai (`layer2_processing/wiring/quality_inputs.py`); lỗi đọc tạm thời được thử lại, đọc thất bại thành luật thất bại.
- **FR-03** — Luật theo đơn vị: QR-001 schema, 002 binding, 003 evidence, 004 support, 005 tham chiếu M05, 006 thời gian, 007 PII, 008 độ phủ, 009 vector, 010 lineage, 013 độ tin cậy, 014 giá trị, 015 hiệu ứng review, 017 chéo nguồn, 018 tính lại giá trị dẫn xuất; theo run: 002, 011, 012; QR-016 sau khi ghép manifest.
- **FR-04** — Cổng đơn vị: luật chặn `NEVER` thất bại hoặc điểm < 8000 → `FAIL`; còn review M06 → `REVIEW_REQUIRED`; ngược lại `PASS`.
- **FR-05** — Nhóm manifest: `NORMALIZED_TEXT`/`NORMALIZED_RECORDS`, `ENTITY_RESOLUTION`, `SEMANTIC_ARTIFACTS`, `CHUNK_SETS`, `EMBEDDING_SETS`.
- **FR-06** — Lý do bỏ qua: `REVIEW_PENDING`, `UNIT_QUALITY_FAILED`, `CROSS_SOURCE_PENDING`, `DEPENDENCY_QUALITY_FAILED`.
- **FR-07** — Cùng đầu vào cho cùng phiên bản manifest.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Luật là hàm thuần, tất định.
- **NFR-02** — Một transaction ghi toàn bộ report, manifest, head, outbox, audit.
- **NFR-03** — Quyết định review dùng claim + lease, mỗi quyết định có biên nhận.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Reader công khai M01, M04, M05, M06, M07 |
| Ra | Manifest `FINAL_MANIFEST` (tham chiếu chính xác + omission) → Layer 3; báo cáo; yêu cầu review; hiệu ứng tới M06 |

## 7. Hạn chế hiện tại

- Luồng *duyệt review → chạy lại M08 → manifest v2 → Layer 3 → Layer 4* đã đạt kiểm thử hệ thống TC-SYS-004 trên hạ tầng thử dùng một lần (Layer 4 CURRENT trả lời từ v2), chưa chạy trên bộ dữ liệu phát triển; truy vấn PINNED vào v1 đã bị thay thế bị từ chối (`L4_SNAPSHOT_UNAVAILABLE`).
- Thời gian đọc ≈ 8 phút (MongoDB), 4–5 phút (file).
