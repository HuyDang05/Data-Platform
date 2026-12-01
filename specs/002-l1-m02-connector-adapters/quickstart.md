# Hướng dẫn chạy và kiểm chứng: L1-M02 — Connector & Protocol Adapters

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1/connector_adapters`](../../src/data_platform/layer1/connector_adapters) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

**Connector** (`/sources/connectors`) hiển thị catalog và trạng thái. Tạo nguồn MongoDB/Drive rồi
chạy **Validate**, **Discover** để thấy adapter hoạt động.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer1/contract/connector_adapters --no-cov -q
uv run pytest tests/layer1/integration/connector_adapters --no-cov -q
uv run pytest tests/layer1/unit/connector_adapters --no-cov -q
```

## 4. Mã lỗi thường gặp

| Mã | Ý nghĩa / cách xử lý |
| --- | --- |
| `L1-CREDENTIAL-FAILED` | Sai tài khoản hoặc khóa service account. |
| `L1-PROVIDER-TIMEOUT` | Nhà cung cấp phản hồi quá hạn; kiểm tra mạng và IP allow-list. |
| `L1-CONNECTOR-CATALOG-ONLY` | Connector chỉ nằm trong catalog. |
| `L1-ASSET-REFERENCE-INACTIVE` | Reference đã hết hạn/thu hồi; xử lý lại manifest để cấp mới. |
