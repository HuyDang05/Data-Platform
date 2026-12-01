# Hướng dẫn chạy và kiểm chứng: L2-M03 — Document Content Extraction

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2/document_extraction`](../../src/data_platform/layer2/document_extraction) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

**Processing run details** của nguồn Drive: bước `:read` `SUCCEEDED`; tài liệu xuất hiện ở **360° Profile** (`/outputs/documents/:assetId`).

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer2/contract/document_extraction --no-cov -q
uv run pytest tests/layer2/integration/document_extraction --no-cov -q
uv run pytest tests/layer2/performance/document_extraction --no-cov -q
uv run pytest tests/layer2/security/document_extraction --no-cov -q
uv run pytest tests/layer2/unit/document_extraction --no-cov -q
```
