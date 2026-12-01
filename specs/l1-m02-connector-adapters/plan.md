# Thiết kế kỹ thuật: L1-M02 — Connector & Protocol Adapters

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1_integration/m02_connector_adapters`](../../src/data_platform/layer1_integration/m02_connector_adapters) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
contracts/v1  ← ngôn ngữ chung (descriptor, discovery, validation, reader, errors)
application   ← catalog service, resolve/select adapter, runtime registry, open reader
domain        ← catalog, compatibility, descriptors, Drive traversal
infrastructure← mongodb.py, google_drive.py, asset_readers.py, runtime_factories.py
```

## 2. Cấu trúc mã nguồn

```text
layer1_integration/m02_connector_adapters/
  (gốc)                              composition
  application/                       assess_compatibility, catalog, descriptor_reader, models, open_reader, ports, resolve_adapter, runtime_registry, select_adapter
  contracts/v1/                      catalog, common, compatibility, descriptors, discovery, errors, operations, reader, validation
  domain/                            catalog, compatibility, descriptors, drive_traversal, errors, reader, registry, technical_metadata
  infrastructure/                    asset_readers, current_asset_authorization, google_drive, mongodb, provider_adapters, runtime_factories
```

## 3. Luồng xử lý chính

**Mở reader:** Layer 2 gửi yêu cầu kèm reference → kiểm reference còn hạn và đúng tổ chức →
kiểm quyền với trạng thái tài sản hiện tại → factory dựng adapter đúng ghim → trả trang dữ liệu.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- PyMongo 4
- google-api-python-client + google-auth (service account)
- Pydantic contracts `StrictContract`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME` | Bật runtime Google Drive (CI/production mặc định tắt) |

Thiết lập phía nhà cung cấp: [MongoDB Atlas](../../docs/runbooks/mongodb-atlas-ui-onboarding.md),
[Google Drive](../../docs/runbooks/google-drive-setup.md).

## 7. Quyết định thiết kế

- **Catalog tách khỏi runtime:** hiển thị connector không đồng nghĩa dùng được; tránh hứa quá khả năng.
- **Ghim adapter và compatibility report:** thay đổi adapter không âm thầm đổi kết quả của nguồn đã phát hành.
- **Reader công khai thay vì chia sẻ credential cho Layer 2:** Layer 2 không bao giờ thấy chuỗi kết nối.

## 8. Phụ thuộc

- Dùng: vault của L1-M01, reference của L1-M03.
- Được dùng bởi: L1-M03 (validate/discover), L2-M02 và L2-M03 (đọc dữ liệu).
