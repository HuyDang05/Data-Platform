# Hướng dẫn chạy và kiểm chứng: L1-M03 — Connection Validation & Source Discovery

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1/validation_discovery`](../../src/data_platform/layer1/validation_discovery) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

**Source details** → **Validate** → **Discover**; theo dõi tại **Validation & Discovery**
(`/sources/runs`); **Approvals & Publishing** (`/sources/approvals`).

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer1/architecture --no-cov -q
uv run pytest tests/layer1/contract/validation_discovery --no-cov -q
uv run pytest tests/layer1/integration/validation_discovery --no-cov -q
uv run pytest tests/layer1/performance/validation_discovery --no-cov -q
uv run pytest tests/layer1/unit/validation_discovery --no-cov -q
```

## 4. Mã lỗi thường gặp

| Mã | Ý nghĩa / cách xử lý |
| --- | --- |
| `L1-M03-PUBLICATION-REJECTED` | Không qua cổng phát hành (thiếu validate/discover, quá hạn 900 s, thay đổi phá vỡ). |
| `L1-M03-REFERENCE-UNAVAILABLE` | Reference đã hết hạn/thu hồi. |
| `L1-M03-BUDGET-EXCEEDED` | Vượt ngân sách discovery. |
