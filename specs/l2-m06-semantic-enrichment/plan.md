# Thiết kế kỹ thuật: L2-M06 — Semantic Enrichment & Relation Extraction

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m06_semantic_enrichment`](../../src/data_platform/layer2_processing/m06_semantic_enrichment) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
application  ExecuteSemanticStep, model_assist (phân xử, kiểm trích dẫn), ApplySemanticReviewOutcome
domain       luật, SEMCONF-1, disposition
infrastructure model/ (gemini.py), runtime SQL, object/payload store
```
Một bước cho mỗi tài sản, do `SemanticEnrichmentStepExecutor` điều khiển, cổng `m06_activation = MANUAL`.

## 2. Cấu trúc mã nguồn

```text
layer2_processing/m06_semantic_enrichment/
  (gốc)                              composition
  application/                       model_assist, models, rule_engine
  application/commands/              apply_review, consume_step, execute_step, resolve_input, seal_batch
  application/queries/               read_semantics
  domain/                            artifacts, canonicalization, confidence, errors, identifiers, sessions, subjects
  infrastructure/                    policy_registry, upstream
  infrastructure/db/                 models, repositories, unit_of_work
  infrastructure/model/              bounded_runner, gemini, http_adapter
  ports/                             model, persistence, policies, runtime, upstream
  public/v1/                         artifacts, batches, common, reader, registry, runtime, service
```

## 3. Luồng xử lý chính

```text
M04 + M05 → luật tất định/heuristic → (tài liệu chưa rõ?) Gemini → kiểm trích dẫn
          → phân xử theo tầng → disposition → batch → báo M01
```

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- Gemini API qua HTTPS (tùy chọn)
- Cache và ngân sách trong PostgreSQL
- Bảng `layer2_processing.m06_*`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_M06_MODEL_PROVIDER` / `_NAME` / `_API_KEY_FILE` | Bật mô hình |
| `DATA_PLATFORM_M06_MODEL_REQUESTS_PER_MINUTE`, `_DAILY_REQUEST_LIMIT`, `_MAX_CALLS_PER_STEP`, `_TIMEOUT_SECONDS` | Hạn mức |

Kiểm tra cấu hình: `uv run python src/scripts/m06_model_check.py` (tốn một request).

## 7. Quyết định thiết kế

- **Luật trước, mô hình sau:** giảm chi phí và giữ kết quả tất định khi có thể.
- **Bắt buộc trích dẫn thật:** chống bịa (hallucination).
- **Mô hình không tự được chấp nhận:** kết quả chỉ-mô-hình luôn qua người.

## 8. Phụ thuộc

- Dùng: M04, M05, chính sách trong registry. - Được dùng bởi: M07 (tiêu đề ngữ nghĩa), M08, L3-M01.
