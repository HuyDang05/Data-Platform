# Đặc tả module: L3-M01 — Curated Data Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m01_curated_store`](../../src/data_platform/layer3_storage/m01_curated_store) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L3-M01 là **kho dữ liệu đã tuyển chọn** (PostgreSQL, schema `layer3_curated`): vật chất hóa bản ghi
chuẩn hóa, thực thể và quan hệ, văn bản tài liệu và kết quả M06 đã chấp nhận theo manifest M08, rồi
phục vụ đọc có kiểm soát cho Layer 4.

## 2. Phạm vi

**Module thực hiện:**

- Ghi trang dữ liệu có kiểm tra receipt tham chiếu, root chuẩn tắc và định danh bất biến.
- Quản lý membership/current projection bằng CAS, giữ lịch sử.
- Đọc bounded theo current hoặc pinned, con trỏ ký (HMAC), phân trang keyset.
- Lookup key cho Layer 4 tìm theo định danh (mã khách, đơn, ticket…).

**Ngoài phạm vi:**

- Không có raw store; không ghi vector/graph/catalog.
- Không có HTTP nghiệp vụ; không join schema của module khác.

## 3. Kịch bản sử dụng

Sau khi M08 phát hành manifest, L3-M04 định tuyến nhóm `NORMALIZED_*`, `ENTITY_RESOLUTION`,
`SEMANTIC_ARTIFACTS` sang L3-M01; worker ghi từng trang, M04 đọc lại kiểm tra, ghi receipt rồi chuyển
head. Layer 4 đọc thực thể khách hàng theo mã.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Trang trùng khớp định danh/checksum/root trả kết quả replay an toàn; khác checksum là xung đột toàn vẹn.
- **FR-02** — Visibility chỉ đổi theo lệnh từ completed receipt (`ApplyVisibility`).
- **FR-03** — Đọc có timeout câu lệnh (`layer3_curated_statement_timeout_seconds`) trên PostgreSQL.
- **FR-04** — Executor đa trang có hạn 60 s cho nhóm `NORMALIZED_*`/`ENTITY_RESOLUTION`, 20 s cho ngữ nghĩa.
- **FR-05** — Phân trang bằng cursor `(object_identity, object_version)`; cursor kiểu offset cũ bị từ chối.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Dữ liệu bất biến theo version; không xóa membership lịch sử.
- **NFR-02** — Phân quyền theo tenant, role, purpose, scope, classification trước khi đọc.
- **NFR-03** — Tắt theo mặc định; chỉ bật khi có cờ và phụ thuộc L3-M04.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Lệnh materialization từ L3-M04; đọc nội dung qua public reader M04/M05/M06 |
| Ra | `CuratedWritePortV1`, `CuratedReadPortV1`, `CuratedVisibilityPortV1` (DRAFT); đọc cho Layer 4 |

## 7. Hạn chế hiện tại

- Chưa có bằng chứng PostgreSQL cách ly và khối lượng lớn theo checkpoint chính thức.
- Khi resume còn đọc lại một phần từ Layer 2 (cần cursor nguồn trong checkpoint).
