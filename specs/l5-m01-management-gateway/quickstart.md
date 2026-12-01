# Hướng dẫn chạy và kiểm chứng: L5-M01 — Management Gateway

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer5_management/m01_management_gateway`](../../src/data_platform/layer5_management/m01_management_gateway) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

Mở `http://127.0.0.1:8000/docs`; `GET /api/management/v1/layer2/capabilities`.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer5_management/m01_management_gateway --no-cov -q
```

## 4. Mã lỗi thường gặp

| Mã | Ý nghĩa / cách xử lý |
| --- | --- |
| `MANAGEMENT_FORBIDDEN` | Thiếu vai cho thao tác. |
| `MANAGEMENT_NOT_COMPOSED` | Phần runtime tương ứng chưa bật. |
| `L4_RUNTIME_DISABLED` | Layer 4 chưa bật. |
