# Đặc tả module: L1-M02 — Connector & Protocol Adapters

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1_integration/m02_connector_adapters`](../../src/data_platform/layer1_integration/m02_connector_adapters) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L1-M02 cung cấp **catalog connector** và **adapter giao thức**: kiểm tra kết nối, khám phá metadata
kỹ thuật, và đọc dữ liệu đã được phát hành cho Layer 2 qua reader công khai. Đây là nơi duy nhất
trong hệ thống nói chuyện trực tiếp với MongoDB và Google Drive.

## 2. Phạm vi

**Module thực hiện:**

- Catalog 15 connector với phạm vi (`THESIS_CORE`/`CATALOG_ONLY`), trạng thái runtime và hành động được phép.
- Mô tả adapter, kiểm tra tương thích (compatibility report) và chọn adapter theo ghim phiên bản.
- Adapter MongoDB (PyMongo) và Google Drive (service account): validate, discover, đọc.
- Reader dữ liệu đã phát hành: đọc bản ghi MongoDB theo trang; đọc file Drive kèm kiểm tra phiên bản.
- Chuẩn hóa lỗi nhà cung cấp thành mã lỗi an toàn.

**Ngoài phạm vi:**

- Không lưu dữ liệu đọc được; không phân loại hay hiểu nội dung.
- Không quyết định phát hành (việc của L1-M03).

## 3. Kịch bản sử dụng

1. Console hỏi catalog: chỉ connector `AVAILABLE` mới có hành động `CREATE_SOURCE`.
2. Worker validate chạy adapter để lấy fact kết nối/quyền.
3. Worker discover duyệt database→collection (MongoDB) hoặc folder→file (Drive).
4. Layer 2 (M02/M03) mở reader bằng read reference còn hạn để đọc đúng tài sản đã phát hành.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — MongoDB: `AVAILABLE`; Google Drive: bật khi runtime được composition (hồ sơ development/test); DynamoDB, Cassandra, S3, SharePoint: `BETA` (chỉ xem); các connector còn lại `CATALOG_ONLY`.
- **FR-02** — Đánh giá một hành động theo definition, binding tương thích và loại dữ liệu; trả quyết định kèm lý do.
- **FR-03** — Discovery MongoDB: database, collection, validator, index (không lấy mẫu bản ghi).
- **FR-04** — Discovery Drive: drive/folder/file metadata và tóm tắt quyền; không tải nội dung.
- **FR-05** — Đọc bản ghi có giới hạn trang, kích thước bản ghi và byte mỗi trang.
- **FR-06** — Đọc file có kiểm tra range, và chỉ cho phép tài sản nằm trong phạm vi đã phát hành.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Adapter chỉ-đọc: không có thao tác ghi lên nguồn.
- **NFR-02** — Mọi truy cập đọc phải gắn với reference còn `ACTIVE`; hết hạn hoặc bị thu hồi thì từ chối.
- **NFR-03** — Lỗi nhà cung cấp không lộ chuỗi kết nối hay credential.
- **NFR-04** — Timeout và ngân sách hữu hạn cho mọi lệnh gọi mạng.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Cấu hình vận hành từ L1-M01, credential từ vault, yêu cầu reader từ Layer 2 |
| Ra | `TechnicalValidationV1`, `TechnicalDiscoveryV1`, trang bản ghi/byte file, `NormalizedAdapterErrorV1` |

## 7. Hạn chế hiện tại

- Chưa chạy được adapter cho DynamoDB, Cassandra, S3, SharePoint trên môi trường thật (BETA).
- Chưa có adapter REST/MCP/PostgreSQL ở mức runtime.
