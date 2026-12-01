# Thiết kế kỹ thuật: L2-M03 — Document Content Extraction

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m03_document_extraction`](../../src/data_platform/layer2_processing/m03_document_extraction) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
application    MaterializeFile → RouteFile → ExtractNextUnit → SealDocument
domain         policy (giới hạn), tài liệu/phần tử/trích dẫn
infrastructure parsers/ (pdf, docx, text, process_runner), kho SQL, object store
```

## 2. Cấu trúc mã nguồn

```text
layer2_processing/m03_document_extraction/
  (gốc)                              composition
  application/                       authorization, models, status
  application/commands/              consume_step, extract_next_unit, materialize_file, recover_extraction, route_file, seal_document
  application/queries/               read_extraction_page, resolve_extraction_batch_reference
  domain/                            bindings, canonicalization, checkpoints, citations, documents, errors, identifiers, observations, parser_units, policy, raw_files, sessions
  infrastructure/                    layer1_reader, parser_registry, policy_catalog, recovery
  infrastructure/content/            artifacts, local
  infrastructure/db/                 models, projections, repositories, unit_of_work
  infrastructure/parsers/            common, docx, pdf, process_runner, text
  ports/                             audit, content, file_reader, messaging, parsers, persistence, runtime
  public/v1/                         capabilities, checkpoints, citations, common, documents, reader
```

## 3. Luồng xử lý chính

Tải → xác minh checksum → định tuyến → parse (subprocess, nhiều đơn vị + checkpoint) → niêm phong → báo M01.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- `pypdf==6.21.2`, `python-docx==1.2.0`
- Hàng đợi `layer2.m03.document-extraction.v1` (2 worker)
- PostgreSQL `layer2_processing.m03_*`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_DOCUMENT_EXTRACTION_WORKER_PROCESSES` | Số worker M03 (mặc định 2) |
| `DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME` | Runtime Drive ở Layer 1 |

## 7. Quyết định thiết kế

- **Subprocess cho parser:** thư viện parse là bề mặt tấn công, cách ly để giới hạn thời gian và bộ nhớ.
- **Trích dẫn theo vị trí gốc:** mọi chunk/claim sau này truy về trang hoặc đoạn thật.
- **Không dùng mô hình ở bước trích xuất:** kết quả tái lập được.

## 8. Phụ thuộc

- Dùng: reader file Layer 1, M01. - Được dùng bởi: M04.
