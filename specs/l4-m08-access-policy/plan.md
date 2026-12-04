# Thiết kế kỹ thuật: L4-M08 — Access Policy Enforcement

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m08_access_policy`](../../src/data_platform/layer4_access/m08_access_policy) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
src/config/layer4/access-policy.json → FilePolicyCatalog → PRE / per-hit / POST / revalidate
```

## 2. Cấu trúc mã nguồn

```text
layer4_access/m08_access_policy/
  (gốc)                              composition
  application/                       authorize_hits, enforce_post, evaluate_capabilities, ports, pre_authorize, revalidate_authority
  domain/                            capabilities, decisions, filters, fingerprints, grants, hits, policies, redaction, revalidation, values
  infrastructure/                    file_policy_catalog, in_memory_policy_catalog
  public/v1/                         audit, authorization, capability, common, hit, policy, post, revalidation
```

## 3. Luồng xử lý chính

PRE → (truy xuất) → quyết định từng hit → che/loại → kiểm lại → RELEASE.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- File JSON hợp đồng `data-platform.l4.m08.access-policy-file.v1`

## 6. Cấu hình

Tệp `src/config/layer4/access-policy.json`. Đồng bộ scope:

```powershell
uv run python src/scripts/sync_layer4_policy_scopes.py          # xem trước
uv run python src/scripts/sync_layer4_policy_scopes.py --apply  # ghi và tăng revision, rồi restart
```

## 7. Quyết định thiết kế

- **Scope chính xác, không wildcard:** chủ đích để chạy mới phải được cấp quyền lại. - **Che ở POST**, không dựa vào client.

## 8. Phụ thuộc

- Dùng: identity server. - Được dùng bởi: M01.
