# Thiết kế kỹ thuật: L2-M05 — Entity Resolution & Record Linkage

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m05_entity_resolution`](../../src/data_platform/layer2_processing/m05_entity_resolution) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
application   ConsumeStep → ResolveInput → GenerateCandidates → ScoreCandidates
              → ApplyDecisions → SealBatch; DecideEntityReview
domain        decision zones, features, survivorship, relations, aliases
infrastructure index/sql.py (blocking), reader_v2_durable.py, kho SQL + object store
```

## 2. Cấu trúc mã nguồn

```text
layer2_processing/m05_entity_resolution/
  (gốc)                              composition
  application/                       authorization, models, runtime_engine, status
  application/commands/              apply_decisions, apply_review, consume_step, decide_review, freeze_work, generate_candidates, recover_resolution, resolve_input, score_candidates, seal_batch
  application/queries/               evaluate_policy, read_resolution_page, read_resolution_v2
  domain/                            bindings, blocking, canonicalization, checkpoints, conflicts, decisions, entities, errors, evaluation, features, relations, scoring, sessions, supersession, survivorship, transitions
  infrastructure/                    gold_evaluator, policy_catalog, reader_v2_durable, upstream_reader
  infrastructure/content/            local, object_store
  infrastructure/db/                 models, repositories, unit_of_work
  infrastructure/index/              keys, local, sql
  ports/                             assist, audit, content, evaluation, index, messaging, persistence, policies, review, runtime, upstream
  public/v1/                         candidates, checkpoints, common, decisions, entities, evaluation, members, policies, reader, registry, review_decisions, runtime
  public/v2/                         entities, members, reader, review
```

## 3. Luồng xử lý chính

```text
M04 outputs → blocking keys → ứng viên → đặc trưng/xung đột → vùng quyết định
            → AUTO_LINK: canonical + relation │ NEEDS_REVIEW: hàng đợi │ NO_LINK
            → niêm phong batch → báo M01
```

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- Hàng đợi `layer2.m05.entity-resolution.v1` (1 worker)
- PostgreSQL `layer2_processing.m05_*` (`l2m05_0001`, `l2w3_0001`, `l2w5_0001`)
- Object store mã hóa cho batch/snapshot

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_ENTITY_RESOLUTION_WORKER_PROCESSES` | Giữ = 1 |

## 7. Quyết định thiết kế

- **Ưu tiên tất định:** liên kết sai nguy hiểm hơn bỏ sót; điểm số chỉ để gợi ý review đến khi có bằng chứng đánh giá.
- **Một worker:** chấp nhận chậm để đúng.
- **Cohort đa nguồn:** để một lượt thấy cả bản ghi và đề cập.

## 8. Phụ thuộc

- Dùng: M04, M01. - Được dùng bởi: M06, M08, Layer 3 (M01/M03).
