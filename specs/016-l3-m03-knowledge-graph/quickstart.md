# Hướng dẫn chạy và kiểm chứng: L3-M03 — Knowledge Graph Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3/knowledge_graph`](../../src/data_platform/layer3/knowledge_graph) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

Knowledge Query mode `GRAPH` với mã khách hàng.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer3/contract/knowledge_graph --no-cov -q
uv run pytest tests/layer3/integration/knowledge_graph --no-cov -q
uv run pytest tests/layer3/architecture --no-cov -q
```
