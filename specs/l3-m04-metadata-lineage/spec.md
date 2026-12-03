# Đặc tả module: L3-M04 — Metadata, Evidence & Lineage Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m04_metadata_lineage`](../../src/data_platform/layer3_storage/m04_metadata_lineage) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L3-M04 là **thẩm quyền catalog** của Layer 3: đăng ký manifest M08 đã phát hành, điều phối ba kho
(M01/M02/M03), kiểm tra hiệu ứng bền của chúng, ghi receipt + lineage và tiến head. Không phải kho
vật chất hóa thứ năm, không sở hữu payload nghiệp vụ.

## 2. Phạm vi

**Module thực hiện:**

- Đồng bộ định kỳ và đăng ký manifest bằng đọc chính xác `(tổ chức, manifest, version, checksum)`.
- Định tuyến nhóm sang kho, đọc lại xác minh count/root, ghi receipt.
- Chuyển head bằng CAS; resync VERIFY_ONLY/REPAIR/REBUILD_TEST.
- Con trỏ bằng chứng, lineage, phân giải nguồn Layer 1.
- Đọc head/lineage cho Layer 4; status/resync cho Layer 5.

**Ngoài phạm vi:**

- Không lưu vector, văn bản nguồn hay payload che.
- Không để Layer 5 duyệt bảng catalog.

## 3. Kịch bản sử dụng

Beat đồng bộ phát hiện manifest mới → đăng ký → định tuyến → các kho ghi → M04 xác minh → receipt `COMPLETED` → head CURRENT. Console xem **Data Catalog**, **Manifest**, **Lineage**, **Knowledge Store Sync**.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Định tuyến: `NORMALIZED_*` → M01; `ENTITY_RESOLUTION` → M01 + M03; `SEMANTIC_ARTIFACTS` → M01; `CHUNK_SETS`/`EMBEDDING_SETS` → M02; mọi nhóm đều đăng ký ở M04.
- **FR-02** — Manifest `PARTIAL` hợp lệ vẫn được phát hành.
- **FR-03** — Kho chưa composition thì route giữ `QUEUED`, không giả thành công.
- **FR-04** — Claim `FOR UPDATE SKIP LOCKED`, lease có revision/fence.
- **FR-05** — Commit không rõ kết quả được phục hồi bằng đọc lại, không retry mù.
- **FR-06** — Task `layer3.m04.resolve-sources.v1` (mỗi 5 phút) phân giải tham chiếu nguồn qua provenance Layer 1.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Ack sau khi transaction catalog commit.
- **NFR-02** — Resync cần `Idempotency-Key`.
- **NFR-03** — Không bịa lineage: thiếu bằng chứng trả `L3-M04-REBUILD-NOT-POSSIBLE`.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Manifest M08 (reader/cursor feed); kết quả route từ M01–M03 |
| Ra | `HeadRead*V1`, `LineageRead*V1` (L4); `GET /api/management/v1/layer3/status`, `POST …/resync` (L5) |

## 7. Hạn chế hiện tại

- Chưa tính số liệu độ trễ publish→receipt (trường để null).
- Pointer bằng chứng của chunk chưa có vị trí trang.
- Luồng *duyệt review → chạy lại M08 → manifest v2 → Layer 3 → Layer 4* đã đạt kiểm thử hệ thống TC-SYS-004 trên hạ tầng thử dùng một lần (Layer 4 CURRENT trả lời từ v2), chưa chạy trên bộ dữ liệu phát triển; truy vấn PINNED vào v1 đã bị thay thế bị từ chối (`L4_SNAPSHOT_UNAVAILABLE`).
