# Ranh giới kiến trúc Data Platform

Tài liệu này là quy ước mở rộng có thể kiểm tra bằng máy cho F000/AC-021. Hệ thống là một
modular monolith trong namespace `data_platform`; API và worker là các process role của cùng
một codebase, không phải service boundary độc lập.

## Đồ thị phụ thuộc hiện tại

```text
bootstrap.py (composition root)
├── foundation.api ──────────────┐
├── foundation.workers ──────────┼──> foundation.application
├── foundation.infrastructure ───┘          │
│                 │                         ├──> foundation.contracts
│                 └── implements ports <────┘
└───────────────────────────────────────────> shared

foundation.application ──> foundation.contracts ──> shared
shared.contracts/observability ──> shared.kernel
```

Hướng mũi tên là hướng được phép import. `bootstrap.py` là nơi duy nhất được lắp concrete
infrastructure vào application port. Route và worker chỉ gọi application use case/port cùng
public contract; chúng không import repository, ORM model, queue adapter hay settings adapter.

## Các rule được thực thi

Chạy `uv run --frozen python scripts/check_architecture.py`. Lệnh trả non-zero và in chính xác
file, dòng, mã rule và import vi phạm.

| Rule | Bất biến |
| --- | --- |
| `ARCH001_PARSEABLE_SOURCE` | Mọi Python source được kiểm tra phải parse được. |
| `ARCH002_FRAMEWORK_FREE_CORE` | `shared.kernel` và mọi `domain`/`application` không import framework/infrastructure SDK như FastAPI, SQLAlchemy, Celery, Redis hoặc Pydantic. |
| `ARCH003_COMPOSITION_ROOT_IS_ENTRYPOINT` | Module khác không import `data_platform.bootstrap`; composition root là entrypoint ngoài cùng. |
| `ARCH004_FOUNDATION_DEPENDENCY_DIRECTION` | Trong foundation: API/worker đi vào application/contracts; application không đi ra API/worker/infrastructure; infrastructure triển khai application port và không phụ thuộc inbound adapter. |
| `ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY` | Một owner `foundation`/`layerN` chỉ import owner khác qua package `contracts` công khai. Import ORM, repository, infrastructure hoặc internal domain xuyên layer bị cấm. |

Fixture kiến trúc nằm trong `tests/architecture/fixtures`. Vì fixture không nằm dưới source
tree, biến literal `__architecture_module__` khai báo module logic mà fixture mô phỏng; checker
đọc AST và không import hay thực thi fixture. Positive fixture chứng minh dependency hợp lệ,
negative fixture khóa mã rule và đường import phải bị từ chối.

## Ownership và public surface

- `data_platform.foundation` sở hữu bootstrap capability, health, migration, local access,
  diagnostic smoke state và audit foundation. Chỉ `data_platform.foundation.contracts` là
  surface ổn định cho owner khác.
- `data_platform.shared` sở hữu primitive thật sự dùng chung: ID, clock, base error,
  contract envelope và observability utility. Chỉ các tên trong `shared.contracts.__all__`
  là public contract; package này không nhận business rule của một feature.
- Mỗi `layerN` tương lai sở hữu domain, application workflow, schema/migration, adapter và
  worker/API của chính nó. Layer khác không ghi trực tiếp bảng hoặc gọi repository nội bộ.
- ORM model, repository, configuration implementation, Celery app/task và framework route
  không được re-export từ public contract package.

Một khái niệm chỉ được nhận vào `shared` khi ổn định, có owner duy trì rõ ràng và có ít nhất hai
consumer thực tế. Nếu chưa đạt cả ba điều kiện, nó ở lại module/layer sở hữu. Public contract
phải có version/compatibility policy và producer-consumer test trong cùng thay đổi.

## Đường mở rộng F001 và Layer 2–5

F001 thêm Layer 1 mà không di chuyển `src/data_platform`, `shared`, `foundation` hay
`bootstrap.py`:

1. Tạo `src/data_platform/layer1/` khi use case F001 đầu tiên tồn tại; không tạo trước package
   rỗng cho Layer 2–5.
2. Định nghĩa domain và public contract có version trước. Contract liên layer nằm tại
   `layer1/contracts`; internal entity không được dùng làm contract.
3. Định nghĩa application use case cùng port do Layer 1 sở hữu. Domain/application chỉ phụ
   thuộc standard library, shared primitive và public contract cần thiết.
4. Thêm infrastructure adapter và migration namespace/schema do Layer 1 sở hữu. Adapter
   triển khai port; layer khác không import adapter này.
5. Thêm API/worker adapter nếu use case cần, sau đó chỉ wiring concrete implementation tại
   `data_platform/bootstrap.py`.
6. Thêm positive/negative architecture fixture và contract/integration test tương ứng trước
   khi mở public surface.

Layer 2–5 đi theo cùng đường dẫn `src/data_platform/layerN/{domain,application,contracts,
infrastructure,api,workers}` nhưng chỉ tạo thư mục thực sự cần cho feature. Handoff giữa các
layer dùng public API, event, contract hoặc read model có version; không dùng cross-layer DB
join hay import nội bộ.

## Kết quả review zero-root-move cho F001

Review F000 xác nhận `src/data_platform` đã là namespace chung; `shared`, `foundation` và
`bootstrap.py` đúng vị trí lâu dài. F001 chỉ thêm sibling `layer1`, migration namespace và wiring
mới. Số lần cần đổi project root hoặc namespace hiện hữu là **0**. Source production tại checkpoint
F000 không chứa package placeholder `layer1`–`layer5`; kết quả này được kiểm tra tự động trong
`tests/architecture/test_boundaries.py` và ghi tại `artifacts/f000/us8-architecture.json`.
