# Thiết kế kỹ thuật: L2-M07 — Chunking & Embedding

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m07_chunking_embedding`](../../src/data_platform/layer2_processing/m07_chunking_embedding) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
application   ExecuteChunkStep, chunk_builder, semantic_text, BuildEmbeddingSets
domain        lexical (BM25 + đồng nghĩa), policies, root ordering
infrastructure embedding/sentence_transformer.py (DenseEncoderPort), kho SQL, object store
public/v2     reader vật chất hóa cho Layer 3
```

## 2. Cấu trúc mã nguồn

```text
layer2_processing/m07_chunking_embedding/
  (gốc)                              composition
  application/                       authorization, chunk_builder, dense, models, semantic_text
  application/commands/              build_embedding_sets, build_next_partition, execute_chunk_step, plan_chunk_set, validate_chunks
  application/queries/               prepare_query, read_artifacts, read_lineage, read_materialization, read_results, search_chunks
  domain/                            canonicalization, chunks, citations, embeddings, errors, lexical, overlap, packing, policies, sessions, spans, splitting, structure, units, vectors
  infrastructure/                    cache, materialization_reader, policy_catalog, profile_registry, upstream
  infrastructure/db/                 models, repositories, store, unit_of_work
  infrastructure/embedding/          fake, sentence_transformer
  infrastructure/tokenizer/          fake, pinned_runtime, segmenter, unicode_word
  ports/                             artifacts, cache, embedding, persistence, pipeline, security, tokenizer
  public/v1/                         batches, chunks, common, embeddings, pipeline, policies, reader, registry, runtime, service, vectors
  public/v2/                         chunks, common, embeddings, lexical, query_preparation, reader, review
```

## 3. Luồng xử lý chính

```text
effect key? → đọc M04 (+M06) → tiêu đề ngữ nghĩa → chunk → phân tích từ vựng
           → (dense nếu có model) → niêm phong chunk set → đổi con trỏ current
Sau bước cuối: BuildEmbeddingSets (LEXICAL cả kho; DENSE ghép từ shard)
```

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- `sentence-transformers 6.2.0`, `torch 2.15.0+cpu`, `transformers 5.22.1`, `tokenizers 0.23.3`
- PostgreSQL `layer2_processing.m07_*`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_M07_DENSE_PROFILE` | `bge-m3` (mặc định) hoặc `none` |
| `DATA_PLATFORM_M07_MODEL_ROOT` | Thư mục model (mặc định `.runtime/models`) |

Tải model: [README mục 5.5](../../README.md#55-install-the-dense-embedding-model-optional-recommended).

## 7. Quyết định thiết kế

- **Hai profile trên cùng chunk set:** so sánh công bằng A/B/C.
- **Ghim model theo checksum và runtime:** chỉ profile tái lập mới được tính là thật.
- **Tách từ trung lập với model:** ranh giới chunk không phụ thuộc embedder.

## 8. Phụ thuộc

- Dùng: M04, M06, M01. - Được dùng bởi: M08, L3-M02, L4-M04 (qua L3), màn tìm kiếm minh họa.
