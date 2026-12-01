# Đặc tả module: L1-M03 — Connection Validation & Source Discovery

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1_integration/m03_validation_discovery`](../../src/data_platform/layer1_integration/m03_validation_discovery) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L1-M03 xác nhận một cấu hình **kết nối được** và **khám phá được**, tạo bản đề xuất (candidate) để
con người duyệt, rồi phát hành **source manifest** — điểm bàn giao chính thức sang Layer 2.

## 2. Phạm vi

**Module thực hiện:**

- Chạy validate nhiều bước: cú pháp cấu hình, phân giải bí mật, DNS/mạng, TLS, xác thực, phân quyền, năng lực giao thức.
- Chạy discovery bền vững theo trang, có checkpoint, ngân sách và tiếp tục khi dở dang.
- Phân loại điều kiện tài sản (`ELIGIBLE`/`NEEDS_REVIEW`/`OUT_OF_SCOPE`) và loại thay đổi so với manifest trước.
- Quy trình duyệt candidate; phát hành nguyên tử manifest, read reference và sự kiện.
- Quản lý vòng đời read reference (hạn 24 giờ, thu hồi).

**Ngoài phạm vi:**

- Không đọc bản ghi hay nội dung file.
- Không tự phát hành: phát hành luôn cần hành động rõ ràng của người vận hành.

## 3. Kịch bản sử dụng

1. **Validate** một cấu hình `DRAFT` → run `QUEUED → RUNNING → SUCCEEDED/FAILED`.
2. **Discover** (chỉ sau validate thành công) → danh sách tài sản và candidate.
3. Trên **Approvals & Publishing**, xác nhận hoặc loại các tài sản `NEEDS_REVIEW`, rồi **Publish manifest**.
4. Layer 2 nhận sự kiện `layer1.source-manifest.published.v1` và tự chạy M02/M03 → M04.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Mỗi lần chạy chụp lại cấu hình (config hash, adapter snapshot, policy, ngân sách).
- **FR-02** — Ngân sách mặc định: 3 lần thử, 10 000 trang, 1 000 000 mục, 1 GiB, 900 giây.
- **FR-03** — Discovery ghi biên nhận từng trang và checkpoint để chạy lại không nhân đôi dữ liệu.
- **FR-04** — Cổng phát hành: validate và discover thành công, candidate `READY`, snapshot khớp, adapter còn bật.
- **FR-05** — Candidate quá 900 giây không được phát hành; thay đổi `BREAKING` phải xác nhận; `NO_CHANGE` không tạo manifest mới.
- **FR-06** — Manifest chỉ chứa tài sản `ELIGIBLE`; cấu trúc > 10 MiB được lưu thành artefact bất biến.
- **FR-07** — Reference đọc hết hạn sau 24 giờ; có thể cấp lại bằng lệnh xử lý manifest.
- **FR-08** — Cung cấp provenance của tài sản đã phát hành cho lineage Layer 3.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Công việc dài chạy trên Celery worker; khóa lease ngăn hai worker cùng xử lý một run.
- **NFR-02** — Inbox/outbox đảm bảo xử lý sự kiện ít-nhất-một-lần mà không nhân đôi hiệu ứng.
- **NFR-03** — Chỉ lưu metadata; nội dung bị cấm bị từ chối (`L1-M03-PROHIBITED-CONTENT`).
- **NFR-04** — Tải lại trang không khởi động công việc nào.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Lệnh validate/discover/publish; fact từ adapter L1-M02 |
| Ra | `SourceManifestV1`, `ConnectorReadReferenceV1`, sự kiện `layer1.*.v1` trong `EventEnvelopeV1` |

## 7. Hạn chế hiện tại

- Chưa chạy nghiệm thu chính thức với nhà cung cấp thật trong môi trường cách ly.
- Reference hết hạn 24 h theo thiết kế; chạy muộn cần cấp lại.
