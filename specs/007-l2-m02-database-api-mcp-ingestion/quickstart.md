# Hướng dẫn chạy và kiểm chứng: L2-M02 — Database, API & MCP Ingestion

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2/database_api_mcp_ingestion`](../../src/data_platform/layer2/database_api_mcp_ingestion) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

Mở **Processing run details** của nguồn MongoDB: các bước `:read` ở trạng thái `SUCCEEDED` với số đầu ra.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer2/contract/database_api_mcp_ingestion --no-cov -q
uv run pytest tests/layer2/integration/database_api_mcp_ingestion --no-cov -q
uv run pytest tests/layer2/performance/database_api_mcp_ingestion --no-cov -q
uv run pytest tests/layer2/security/database_api_mcp_ingestion --no-cov -q
uv run pytest tests/layer2/unit/database_api_mcp_ingestion --no-cov -q
```

## 4. Mã lỗi thường gặp

| Mã | Ý nghĩa / cách xử lý |
| --- | --- |
| `L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED` | Loại nguồn chưa có route. |
| `L2-M02-CONTENT-CHECKSUM-MISMATCH` | Nội dung lưu bị hỏng; điều tra object store. |
| `L2-M02-STALE-FENCE` | Worker cũ ghi sau khi đã có lần thử mới; bỏ qua. |
