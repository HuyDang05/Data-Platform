# Đặc tả module: L4-M08 — Access Policy Enforcement

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m08_access_policy`](../../src/data_platform/layer4_access/m08_access_policy) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L4-M08 **thực thi chính sách truy cập**: quyết định trước truy xuất (PRE), cổng capability, quyết định theo từng hit, che/loại sau (POST) và kiểm lại cuối.

## 2. Phạm vi

**Module thực hiện:**

- `FilePolicyCatalog` đọc `src/config/layer4/access-policy.json`: purpose, scope cấp, mode, classification, obligation che, ánh xạ vai → kho.
- Che email (`full-mask-v1`) và điện thoại (`last4-v1`).
- Ngữ cảnh truy vấn được cấp quyền, bất biến.

**Ngoài phạm vi:**

- Không có DB/migration; không viết chính sách.

## 3. Kịch bản sử dụng

`support_agent` hỏi thông tin khách: kết quả có che email/điện thoại; scope không được cấp → `L4_ACCESS_DENIED`.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Scope so khớp **chính xác** (`run-lineage:<root>`), không wildcard; chạy mới phải đồng bộ bằng `src/scripts/sync_layer4_policy_scopes.py`.
- **FR-02** — Vai: `support_agent`, `analyst`, `data_steward` (chỉ data_steward có quyền PII).
- **FR-03** — Chiều không hỗ trợ thất bại trước khi producer thực hiện I/O.
- **FR-04** — Không kết quả POST nào được release khi chưa `RELEASE`.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Fail closed.
- **NFR-02** — Chính sách có `revision` và checksum.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Identity, purpose, mode, scope; hit |
| Ra | Quyết định PRE/POST, ngữ cảnh, nghĩa vụ che |

## 7. Hạn chế hiện tại

- Chính sách là file đọc lúc khởi động API; đổi phải restart.
- Chưa có UI soạn chính sách (Policy Center chỉ đọc).
