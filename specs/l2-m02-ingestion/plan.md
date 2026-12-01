# Thiết kế kỹ thuật: L2-M02 — Database, API & MCP Ingestion

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m02_ingestion`](../../src/data_platform/layer2_processing/m02_ingestion) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
public/v1       envelope, batch/collection reference, checkpoint, drift, readers
application     ConsumeStep, IngestNextBatch, CommitBatch, TerminalizeCollection, RecoverIngestion
domain          bson_values, drift, binding
infrastructure  layer1_reader.py, bson_codec.py, kho SQL và object store
```

## 2. Cấu trúc mã nguồn

```text
layer2_processing/m02_ingestion/
  (gốc)                              composition
  application/                       models, status
  application/commands/              commit_batch, consume_step, ingest_next_batch, recover_ingestion, terminalize_collection
  application/queries/               read_raw_batch, read_raw_collection, resolve_raw_batch_reference, resolve_raw_collection_reference
  domain/                            batches, bindings, bson_values, canonicalization, checkpoints, drift, errors, identifiers, observations, policy, sessions
  infrastructure/                    bson_codec, layer1_reader, policy_catalog
  infrastructure/content/            local
  infrastructure/db/                 models, projections, repositories, unit_of_work
  ports/                             asset_reader, persistence, raw_content, runtime
  public/v1/                         capabilities, checkpoints, common, drift, envelopes, reader
```

## 3. Luồng xử lý chính

```text
lệnh M01 → ConsumeStep → [đọc trang → envelope → CommitBatch → heartbeat]* → Terminalize → báo M01
```

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- PyMongo/BSON (qua Layer 1)
- Hàng đợi `layer2.m02.nosql-ingestion.v1`
- Object store mã hóa; PostgreSQL `layer2_processing.m02_*`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_LAYER2_CONTENT_ROOT` | Thư mục object store phát triển (`.runtime/layer2`) |
| `DATA_PLATFORM_NOSQL_INGESTION_WORKER_PROCESSES` | Số worker M02 (mặc định 1) |

## 7. Quyết định thiết kế

- **Giữ raw envelope bất biến:** mọi bước sau truy ngược được đúng bản ghi nguồn (lineage, tái xử lý).
- **Keyset pagination + checkpoint:** an toàn khi khởi động lại, không đọc lặp.
- **Fail sớm cho route chưa hiện thực:** không giả lập dữ liệu.

## 8. Phụ thuộc

- Dùng: reader Layer 1, M01. - Được dùng bởi: M04.
