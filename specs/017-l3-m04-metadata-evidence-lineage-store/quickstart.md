# Hướng dẫn chạy và kiểm chứng: L3-M04 — Metadata, Evidence & Lineage Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3/metadata_lineage`](../../src/data_platform/layer3/metadata_lineage) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

**Data Catalog** (`/catalog`), **Manifest** (`/catalog/manifests/:id`), **Lineage** (`/catalog/lineage`), **Knowledge Store Sync** (`/catalog/storage`).

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer3/architecture/metadata_lineage --no-cov -q
uv run pytest tests/layer3/contract/metadata_lineage --no-cov -q
uv run pytest tests/layer3/integration/metadata_lineage --no-cov -q
uv run pytest tests/layer3/security/metadata_lineage --no-cov -q
uv run pytest tests/layer3/unit/metadata_lineage --no-cov -q
```
