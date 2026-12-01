# Thiết kế kỹ thuật: L2-M08 — Quality Validation, Review & Publication

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m08_quality_review`](../../src/data_platform/layer2_processing/m08_quality_review) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
application   quality_rules (luật), run_quality (đánh giá + phát hành), durable_review
domain        task, lease, decision, manifest, gate, QUALITY-1
infrastructure db repositories (UoW), adapters/owners (đẩy outcome về M06)
public/v1     reader manifest cho Layer 3
```
Mã nền tổng quát theo spec (state machine, lease…) được luồng khóa luận tái sử dụng; cổng publication V3
và API management v2 đã gỡ ngày 01/12.

## 2. Cấu trúc mã nguồn

```text
layer2_processing/m08_quality_review/
  (gốc)                              composition
  application/                       durable_review, outcomes, owner_dispatcher, quality_rules, run_quality
  application/commands/              evaluate_artifact_set, finalize_publication, manage_review_lease, prepare_publication, reconcile_owner_effect, reconcile_publication, reevaluate_successor, submit_review_decision, verify_critic_findings
  application/queries/               list_layer3_manifests, read_layer3_manifest, read_publication, read_quality_review
  domain/                            artifacts, canonicalization, critic, decisions, effects, errors, lifecycle, manifests, partial, publication, quality, quality_rules, records, results, retention, reviews, revocation, rework, rules, scoring, wait_sets
  infrastructure/adapters/           owners
  infrastructure/db/                 codec, messaging_repositories, models, publication_repositories, quality_review_repositories, records, unit_of_work
  ports/                             owners, persistence, run_quality
  public/v1/                         common, events, manifests, publication_readers, quality, readers, review, reviews, run_quality, service
  public/v2/                         manifests, review_bridge
```

## 3. Luồng xử lý chính

```text
Start (REPLAY thêm nút run:quality) → đọc đầu ra → intake review → 18 luật → cổng đơn vị/run
      → phát hành manifest (một transaction) → output FINAL_MANIFEST
Review: APPROVE/REJECT → ApplySemanticReviewOutcome (M06 v n+1) → chạy lại M08
```

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- PostgreSQL `layer2_processing.m08_*`
- Gate điểm theo basis point (8000/9500)

## 6. Cấu hình

Không có biến riêng; M08 sẵn sàng khi runtime Layer 2 đủ M06/M07 (kiểm tại
`/api/management/v1/layer2/capabilities`).

## 7. Quyết định thiết kế

- **Manifest tham chiếu, không sao chép dữ liệu:** Layer 3 đọc đúng phiên bản từ module sở hữu.
- **Phát hành từng phần:** phần đạt chất lượng không bị chặn bởi phần đang chờ review.
- **Chạy bản ghi trước file:** đối tượng dùng chéo phải có trong manifest của run tạo ra nó.

## 8. Phụ thuộc

- Dùng: M01, M04–M07. - Được dùng bởi: Layer 3 (pull manifest), gateway Layer 5.
