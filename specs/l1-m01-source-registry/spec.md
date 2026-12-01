# Đặc tả module: L1-M01 — Source Registry & Connection Configuration

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1_integration/m01_source_registry`](../../src/data_platform/layer1_integration/m01_source_registry) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L1-M01 là **sổ đăng ký nguồn dữ liệu** của toàn nền tảng. Mọi luồng bắt đầu từ đây: một nguồn
(MongoDB Atlas, Google Drive…) được đăng ký, mang cấu hình kết nối có phiên bản, và chỉ khi cấu
hình đã được kiểm tra (L1-M03) thì mới được phát hành để Layer 2 đọc dữ liệu.

## 2. Phạm vi

**Module thực hiện:**

- Quản lý định danh nguồn: `source_key` duy nhất trong tổ chức, loại nguồn, chủ sở hữu kỹ thuật/nghiệp vụ.
- Quản lý phiên bản cấu hình (endpoint, phạm vi, tham chiếu credential, TLS, chính sách discovery, adapter được ghim).
- Lưu credential trong vault mã hóa; cơ sở dữ liệu chỉ giữ `credential_ref_id`.
- Vòng đời nguồn (kích hoạt, vô hiệu hóa, lưu trữ có xác nhận) và nhật ký audit.
- Idempotency cho mọi lệnh ghi, khóa lạc quan bằng ETag/`row_version`, outbox sự kiện.

**Ngoài phạm vi:**

- Không kết nối thật tới nhà cung cấp (việc của L1-M02/M03).
- Không đọc bản ghi nghiệp vụ hay nội dung file.

## 3. Kịch bản sử dụng

1. Người vận hành tạo nguồn MongoDB: nhập `source_key`, tên hiển thị, chủ sở hữu, SRV host, database
   và tài khoản đọc. Mật khẩu đi thẳng vào vault; nguồn ở trạng thái `DRAFT`.
2. Sau khi L1-M03 validate và discover thành công, cấu hình chuyển `DRAFT → VALIDATED` rồi
   `PUBLISHED`; bản phát hành trước đó thành `SUPERSEDED`.
3. Nguồn không còn dùng: `DISABLE` (kèm lý do) rồi `ARCHIVE` sau khi lấy token xác nhận.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Đăng ký, đọc, liệt kê, cập nhật metadata nguồn; `source_key` trùng trả `L1-SOURCE-KEY-DUPLICATE`.
- **FR-02** — Tạo phiên bản cấu hình mới ở trạng thái `DRAFT`, đánh số tăng dần và băm chuẩn hóa (`canonical_hash`).
- **FR-03** — Kiểm tra hình dạng endpoint/scope theo đúng loại nguồn; từ chối mọi cấu hình chứa bí mật (`L1-SECRET-IN-CONFIG`).
- **FR-04** — Ghim adapter (khóa, phiên bản major) vào cấu hình để kết quả validate/discover tái lập được.
- **FR-05** — Phát hành phiên bản cấu hình chỉ khi đã có fact validate và discover tương ứng (`L1-PUBLISH-PRECONDITION-FAILED`).
- **FR-06** — Vô hiệu hóa và lưu trữ nguồn; lưu trữ cần token xác nhận dùng một lần.
- **FR-07** — Nhận chiếu (projection) sức khỏe quan sát được và kết quả thu hồi reference từ L1-M03.
- **FR-08** — Ghi audit cho mọi thao tác thay đổi, gồm hash trước/sau và lý do.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Bí mật không bao giờ xuất hiện trong DB, API response, log hay audit.
- **NFR-02** — Mọi lệnh ghi idempotent theo `(organization_id, command_kind, idempotency_key)`.
- **NFR-03** — Cách ly theo `organization_id` trên mọi truy vấn.
- **NFR-04** — Sự kiện phát ra qua transactional outbox cùng transaction với thay đổi trạng thái.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Lệnh quản lý từ gateway Layer 5 hoặc API `/api/v1/sources`; fact validate/discover/publication từ L1-M03 |
| Ra | Cấu hình đã phát hành (`OperationalSourceConfigV1`) cho M02/M03; sự kiện `layer1.source.status-changed.v1`; audit |

## 7. Hạn chế hiện tại

- Chỉ MongoDB và Google Drive có runtime chạy được; các loại nguồn khác chỉ hiển thị trong catalog.
- Vault là file mã hóa cục bộ (khóa nằm cạnh dữ liệu trong `.secrets/`), chưa tích hợp KMS.
- Danh tính người gọi ở môi trường phát triển lấy từ header, chưa có OIDC.
