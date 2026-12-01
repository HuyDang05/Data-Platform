# Thiết kế kỹ thuật: L2-M04 — Data Cleaning & Normalization

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m04_cleaning_normalization`](../../src/data_platform/layer2_processing/m04_cleaning_normalization) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
application    ConsumeStep → ResolveInput → NormalizeNextUnit → SealBatch
domain         engine, normalizers (kiểu dữ liệu), duplicates, observations
infrastructure commerce_mappings.py, normalizers/, kho SQL, object store
public/v1,v2   đầu ra cho module khác
```

## 2. Cấu trúc mã nguồn

```text
layer2_processing/m04_cleaning_normalization/
  (gốc)                              composition
  application/                       authorization, models
  application/commands/              consume_step, normalize_next_unit, recover_normalization, resolve_input, seal_batch
  application/queries/               read_chunking_input_v2, read_curated_batch_v2, read_normalized_page, resolve_normalization_batch_reference
  domain/                            bindings, canonicalization, checkpoints, duplicates, engine, errors, lineage, mapping, normalizers, schema_drift, sessions, values
  infrastructure/                    commerce_mappings, policy_catalog
  infrastructure/content/            local
  infrastructure/db/                 models, policy_registry, projections, repositories, unit_of_work
  ports/                             audit, content, messaging, persistence, policies, runtime, upstream
  public/v1/                         checkpoints, common, lineage, observations, outputs, policies, reader, registry, values
  public/v2/                         evidence, outputs, reader
```

## 3. Luồng xử lý chính

Lệnh M01 → phân giải tham chiếu chính xác → chuẩn hóa từng đơn vị (checkpoint) → niêm phong → báo M01.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- `phonenumbers`
- Hàng đợi `layer2.m04.normalization.v1`, `layer2.m04.recovery.v1`
- PostgreSQL `layer2_processing.m04_*` và bảng lineage (`l2c_0001`, `l2c_0002`)

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_M04_WORKER_PROCESSES` | Số worker M04 |
| `DATA_PLATFORM_LAYER2_CONTENT_ROOT` | Object store phát triển |

## 7. Quyết định thiết kế

- **Trạng thái trường tường minh:** phân biệt thiếu, null và rỗng để M08 đánh giá đúng chất lượng.
- **Không bù giá trị:** tránh tạo dữ liệu giả.
- **Chính sách ghim checksum:** thay đổi quy tắc là thay đổi phiên bản có thể truy vết.

## 8. Phụ thuộc

- Dùng: M02, M03, M01. - Được dùng bởi: M05, M06, M07, M08, Layer 3 (đọc qua manifest).
