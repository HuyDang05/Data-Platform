# Hướng dẫn chạy và kiểm chứng: L1-M01 — Source Registry & Connection Configuration

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1/source_registry`](../../src/data_platform/layer1/source_registry) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

Trên Control Plane: **Sources → Create source** (`/sources/new`), sau đó xem **Source details**
(`/sources/:sourceId`). Gateway gọi các lệnh của module này; API trực tiếp là `/api/v1/sources`
(xem `/docs`).

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer1/architecture --no-cov -q
uv run pytest tests/layer1/contract/source_registry --no-cov -q
uv run pytest tests/layer1/integration/source_registry --no-cov -q
uv run pytest tests/layer1/security/source_registry --no-cov -q
uv run pytest tests/layer1/unit/source_registry --no-cov -q
```

## 4. Mã lỗi thường gặp

| Mã | Ý nghĩa / cách xử lý |
| --- | --- |
| `L1-SOURCE-KEY-DUPLICATE` | Trùng `source_key` trong tổ chức. |
| `L1-SECRET-IN-CONFIG` | Cấu hình chứa bí mật; đưa vào ô credential thay vì endpoint/scope. |
| `L1-VERSION-CONFLICT` | ETag cũ; tải lại rồi thử lại. |
| `L1-PUBLISH-PRECONDITION-FAILED` | Chưa validate/discover thành công cho đúng phiên bản. |
| `L1-IDEMPOTENCY-CONFLICT` | Cùng idempotency key nhưng nội dung khác. |
