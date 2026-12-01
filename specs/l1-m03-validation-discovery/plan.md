# Thiết kế kỹ thuật: L1-M03 — Connection Validation & Source Discovery

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1_integration/m03_validation_discovery`](../../src/data_platform/layer1_integration/m03_validation_discovery) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
application/commands  request_validation → execute_validation
                      request_discovery  → execute_discovery → build_candidate
                      publish_candidate  → manage_reference
domain                eligibility, classification, publication gates, references, runs
infrastructure/db     run store, checkpoints, receipts, artefacts, publication transaction
workers               layer1.m03.execute_validation / execute_discovery, bảo trì
```

## 2. Cấu trúc mã nguồn

```text
layer1_integration/m03_validation_discovery/
  application/                       authorization, durable_workflow, models
  application/commands/              build_candidate, cancel_discovery, cancel_validation, consume_revoke_intent, execute_discovery, execute_validation, manage_reference, publish_candidate, request_discovery, request_validation, resolve_reference, resume_discovery
  application/ports/                 artefacts, connectors, persistence, publication, runtime, security, source_registry
  contracts/v1/                      common, discovery, events, health, manifests, publication, references, runs, source_config
  contracts/v2/                      problems
  domain/                            asset_policy, canonicalization, classification, discovery, eligibility, errors, evidence, manifests, publication, references, runs, validation, values
  infrastructure/                    runtime
  infrastructure/artefacts/          sql_store, store
  infrastructure/db/                 artefact_repository, audit_repository, discovery_repository, drive_checkpoint_store, durable_run_store, mappers, models, outbox_repository, publication_transaction, receipts, run_repository, unit_of_work
  workers/                           maintenance_tasks, run_tasks
```

## 3. Luồng xử lý chính

```text
Validate → Discover (trang + checkpoint) → Candidate → Duyệt tài sản
        → decide_publication (cổng) → transaction nguyên tử:
          cấu hình M01 · manifest · reference · audit · outbox · receipt
```

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- Celery trên Redis
- PostgreSQL (bảng `m03_*`)
- JSON Schema cho sự kiện và manifest trong `contracts/`

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_BROKER_*` | Redis cho worker |
| `DATA_PLATFORM_WORKER_*_LIMIT_SECONDS` | Giới hạn thời gian tác vụ |

## 7. Quyết định thiết kế

- **Duyệt thủ công trước khi phát hành:** metadata không đủ để tự suy ra file nào là phi cấu trúc phù hợp.
- **Phát hành nguyên tử qua một transaction:** không có trạng thái nửa vời giữa cấu hình, manifest và sự kiện.
- **Reference có hạn:** nguyên tắc quyền tối thiểu cho Layer 2.

## 8. Phụ thuộc

- Dùng: L1-M01 (cấu hình, phát hành), L1-M02 (adapter).
- Được dùng bởi: L2-M01 (nhận manifest), L2-M02/M03 (reference), L3-M04 (provenance), gateway Layer 5.
