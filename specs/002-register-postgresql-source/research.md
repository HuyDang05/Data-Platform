# Phase 0 Research — F001 PostgreSQL Source Discovery

**Date**: 2026-09-13

**Status**: Complete — không còn technical unknown cần giải quyết

Tài liệu này chốt cách triển khai nhỏ nhất để đạt [spec.md](./spec.md), dựa trên code F000,
Constitution v1.0.0 và dependency đã khóa trong repository. F001 không thêm Airbyte,
workflow engine, secret manager hay observability platform.

## R01 — Boundary và khả năng tái sử dụng F000

**Decision**: Tạo module thật `data_platform.layer1` với các phần `domain`, `application`,
`infrastructure`, `contracts`, `api`, `workers`. Layer 1 sở hữu source, scope, operation run,
asset và metadata version. `bootstrap.py` lắp Layer 1 vào FastAPI/Celery/operational engine
đã có; Layer 1 không import ORM, repository, worker hay use case nội bộ của `foundation`.
Các primitive access context/audit thực sự có hai consumer được nâng thành public shared
contract hoặc được bootstrap inject qua port nhỏ.

**Rationale**: F000 đã cung cấp process shell, DB engine, broker, error/log/redaction và local
access. Tái dùng capability qua composition giữ tốc độ mà không biến Foundation thành owner
của nghiệp vụ Layer 1.

**Alternatives considered**:

- Đặt F001 vào `foundation`: nhanh lúc đầu nhưng sai data/module ownership.
- Tạo service/worker image riêng: không có load/security boundary biện minh chi phí vận hành.
- Import trực tiếp `foundation.infrastructure`: vi phạm dependency direction và làm test khó cô lập.

## R02 — PostgreSQL connector

**Decision**: Dùng `psycopg[binary] 3.3.5` đồng bộ trực tiếp trong Celery worker. Mỗi test
hoặc discovery tạo connection ngắn hạn từ configuration đã pin và credential resolve runtime;
không dùng pool cho source động. SQLAlchemy tiếp tục chỉ phục vụ operational persistence.

**Rationale**: Dependency đã có; worker hiện là synchronous. Catalog SQL trực tiếp giữ được
PostgreSQL datatype, composite-key order và FK ngoài scope rõ hơn reflection.

**Alternatives considered**:

- SQLAlchemy Inspector: thêm abstraction nhưng che bớt PostgreSQL-specific metadata.
- Chỉ `information_schema`: portable nhưng giản lược array/UDT và constraint semantics.
- `pg_dump`/`psql` subprocess hoặc Airbyte: tăng dependency và vượt vertical slice.

## R03 — Transaction đọc source

**Decision**: Mỗi discovery chạy mọi catalog query trong một transaction
`REPEATABLE READ, READ ONLY`; connection test dùng connection/probe ngắn hạn, read-only.
Connection được đóng trước normalization và ghi operational DB. Không query row của user
table và không lấy explicit table lock.

**Rationale**: PostgreSQL `REPEATABLE READ` cho các statement trong transaction dùng cùng
snapshot, còn read-only chặn DML/DDL trong transaction. Psycopg cho phép đặt transaction
characteristics trước transaction block. Điều này đủ nhất quán cho metadata demo mà không
tăng contention. Xem [PostgreSQL SET TRANSACTION](https://www.postgresql.org/docs/17/sql-set-transaction.html)
và [Psycopg transaction management](https://www.psycopg.org/psycopg3/docs/basic/transactions.html).

**Alternatives considered**:

- `READ COMMITTED`: mỗi statement có thể thấy snapshot khác.
- `SERIALIZABLE` hoặc khóa table: không thêm giá trị cho catalog read-only, tăng retry/blocking.
- Giữ source transaction trong lúc persist: kéo dài lock/lifetime và trộn hai DB boundary.

## R04 — Catalog collection

**Decision**: Dùng ba nhóm query có parameter binding:

1. Relation inventory từ `pg_class` + `pg_namespace`, lấy ordinary/partitioned table và view,
   comment cùng privilege flags; loại system/temp schemas.
2. Column/type/default/comment từ `pg_attribute`, `pg_type`, `pg_attrdef`, `format_type`,
   `pg_get_expr` và `col_description` cho selected relation OIDs.
3. PK/FK từ `pg_constraint`; dùng `generate_subscripts` để ghép `conkey`/`confkey` theo cùng
   ordinal, giữ đúng composite-key pairing.

OID chỉ là join key trong một observation, không là asset identity hay fingerprint. Query
inventory trước, áp dụng scope lên raw names, rồi chỉ lấy column/constraint chi tiết cho OID
được chọn. FK query lọc source relation nhưng vẫn đọc target identity để biểu diễn external
reference. Xem [PostgreSQL system catalogs](https://www.postgresql.org/docs/17/catalogs.html),
[pg_attribute](https://www.postgresql.org/docs/17/catalog-pg-attribute.html),
[pg_constraint](https://www.postgresql.org/docs/17/catalog-pg-constraint.html) và
[comment/type functions](https://www.postgresql.org/docs/17/functions-info.html).

**Rationale**: Ba query bounded đủ cho fixture, dễ kiểm thử, giữ exact identifier/datatype và
không cần generic introspection engine.

**Alternatives considered**:

- Một query join khổng lồ: nhân bản row column × constraint và khó giữ composite order.
- Query riêng từng table: N+1 round-trip không cần thiết.
- Tự nội suy identifier/pattern vào SQL: không cần và tạo injection risk.

## R05 — Identity, scope và permission

**Decision**:

- External identity là tuple cấu trúc `(database, schema, object)`, giữ nguyên case/ký tự;
  chuỗi fully-qualified chỉ để hiển thị.
- Host được trim/lowercase/bỏ trailing dot; port explicit (default 5432); database giữ đúng
  identifier. SHA-256 của canonical tuple tạo logical endpoint fingerprint.
- Scope dùng exact/glob `*` và `?`, case-sensitive trên catalog names; backslash escape ký tự
  glob. Rule có object type `TABLE|VIEW`; deny luôn thắng allow.
- Inventory kiểm `USAGE` schema và `SELECT` toàn relation. Object được allow nhưng thiếu
  quyền làm run `PERMISSION_ERROR`, không âm thầm tạo asset thiếu cột.

**Rationale**: PostgreSQL catalog name là nguồn truth cho quoted identifier. Structured identity
tránh nhập nhằng khi name chứa dấu chấm/quote. Grammar nhỏ đủ cho fixture và dễ deterministic.

**Alternatives considered**:

- Lowercase toàn bộ object names: làm sai quoted identifiers.
- Regex tùy ý: khó escape, validate và giải thích cho user.
- Bỏ qua object thiếu quyền: tạo snapshot có vẻ thành công nhưng không đầy đủ.

## R06 — Canonical datatype, fingerprint và diff

**Decision**: Giữ nguyên rendered source datatype và structured declared/base type. Map về
family nhỏ: `BOOLEAN`, `INTEGER`, `NUMBER`, `STRING`, `DATE`, `TIME`, `DATETIME`, `JSON`,
`BINARY`, `UUID`, `ARRAY`, `ENUM`, `OTHER`. Domain dùng base type để map nhưng vẫn giữ
declared domain/UDT identity.

Fingerprint là SHA-256 canonical JSON của object type, structured identity, ordered fields
(name, ordinal, source/canonical type, nullability), ordered PK và FK semantics. Comments,
default expressions, timestamps, PostgreSQL OIDs và constraint names không tham gia fingerprint;
comment/default được lưu khi một version core được tạo, còn thay đổi chỉ ở hai trường này không
tạo version mới trong F001. Diff tối thiểu đúng sáu loại trong spec. Chỉ so fingerprint với
current version: chuỗi A→B→A tạo version 3; rerun A→A không tạo version mới.

**Rationale**: Tập fingerprint tập trung vào schema semantics mà downstream cần và loại
metadata dễ nhiễu. Canonical sorting làm thứ tự catalog không ảnh hưởng.

**Alternatives considered**:

- Hash raw rows: OID/order/comment formatting tạo drift giả.
- Unique `(asset, fingerprint)` toàn lịch sử: làm mất lịch sử A→B→A.
- Bỏ source datatype: mất thông tin cho UDT/array/domain.

## R07 — Operational data model và migration

**Decision**: Layer 1 dùng schema `layer1_catalog`, metadata/ORM base riêng và Alembic
version table `public.alembic_version_layer1`, revision đầu `f001_0001`. Chỉ dùng bảy table:
registered sources, immutable configurations/scopes, operation requests/runs, stable assets và
immutable metadata versions. Fields, PK/FK, relationships và diff là closed canonical JSONB
trong version; một discovery run `SUCCEEDED` chính là logical published snapshot.

**Rationale**: Giữ ownership/migration namespace rõ nhưng giảm schema/migration/repository
work. Contract/domain validation bảo đảm cấu trúc nested metadata; current version và
last-observed run trên DataAsset đủ cho read model và provenance F001.

**Alternatives considered**:

- Tách field/relationship/snapshot thành table: enforce chi tiết hơn nhưng tăng đáng kể số
  migration, join và transaction step khi F001 chưa cần query riêng từng field.
- Dùng `platform_core` Base/version table: sai owner và làm migration coupling với F000.
- Object store: không có payload lớn hay dependency đã cần.

## R08 — Run idempotency, concurrency và dispatch

**Decision**: Cả connection test và discovery chỉ có một active run mỗi source/operation;
request cạnh tranh nhận active run. `operation_requests` bind scoped idempotency key tới run;
cùng key/same fingerprint trả run, cùng key/different fingerprint trả
`IDEMPOTENCY_CONFLICT`. Partial unique index trên active run là race guard.

Run được commit `QUEUED/PENDING` trước khi Layer 1 publisher gửi message reference-only với
transport task ID = run ID. Publish ack cập nhật dispatch state. Same-key retry có thể publish
lại pending/unconfirmed intent trong deadline; worker claim/CAS và terminal state làm duplicate
delivery vô hại. Đây là layer1-specific implementation, không import smoke repository/use case.

**Rationale**: Một active run tránh health update out-of-order và duplicate discovery.
Durable intent + client replay là cơ chế nhỏ nhất xử lý DB/broker gap trong PoC.

**Alternatives considered**:

- Chạy mọi request song song: health và current snapshot có thể bị run cũ ghi đè.
- Chỉ unique key trên runs: không giữ alias khi different-key request nhận active run.
- Full outbox dispatcher/scheduler: đáng cân nhắc khi có recurring/production workload, ngoài F001.

## R09 — Atomic canonical publication

**Decision**: Collection/normalization hoàn tất ngoài operational transaction. Một transaction
publish sẽ lock source/run; kiểm execution token và pinned versions; upsert stable assets;
insert changed immutable versions; cập nhật observed/`NOT_OBSERVED`, source latest discovery
và mark run `SUCCEEDED` với snapshot summary. Lỗi rollback toàn bộ, sau đó transaction nhỏ
riêng mark run `FAILED`. Asset chỉ bị `NOT_OBSERVED` nếu identity vẫn được allow bởi pinned
scope nhưng vắng trong complete result.

**Rationale**: Không có partial snapshot, failed run không phá current result. Redelivery sau
commit thấy terminal run/unique snapshot và no-op; crash trước commit rollback an toàn.

**Alternatives considered**:

- Commit từng asset: lộ snapshot dở dang.
- Xóa/rebuild mọi asset: đổi stable identity và mất history.
- Đánh `NOT_OBSERVED` sau run lỗi hoặc scope loại object: nhầm lỗi/quyền với source deletion.

## R10 — Credential, error và telemetry tối thiểu

**Decision**: F001 định nghĩa `CredentialResolver` port; local adapter chỉ resolve allowlisted
reference của CRM demo từ secret file F000. Public body cho phép đúng `ssl_mode` trong
connection options, không nhận arbitrary nested map. Queue/DB response không chứa password,
DSN hoặc resolved credential. Psycopg SQLSTATE được map về safe domain codes; log allowlist
chỉ mang tenant/source/run/operation/state/duration/correlation/error code.

Connection/test I/O và run có deadline hữu hạn; auth/config/permission không retry, transient
connectivity có tối đa một retry trong run budget. Con số cụ thể là config plan-level, không là
SLO sản phẩm. Audit tối thiểu dùng public shared contract/adapter đã có, không tạo dashboard.

**Rationale**: Giữ bất biến Constitution nhưng không kéo Vault/Keycloak/OTel/runbook vào F001.

**Alternatives considered**:

- Lưu username/password trong source config: vi phạm credential reference.
- Arbitrary options: khó chứng minh recursive secret rejection.
- Raw database errors: có thể lộ topology/credential và không ổn định.

## R11 — API, queue và compatibility

**Decision**: OpenAPI 3.1 cho source/run/asset HTTP API và JSON Schema 2020-12 cho một
discriminated Layer 1 operation message. Exact `schema_version=1.0`, closed request/message
objects, existing bearer/environment/tenant/correlation headers, `Idempotency-Key` cho
operation submit. Cross-tenant ID trả 404. Queue chỉ mang run/source/version/context/checksum,
worker tải config/scope bằng tenant-preserving lookup rồi resolve credential.

**Rationale**: Theo convention F000, contract-first và reference-only queue. Một queue schema
cho hai operation đủ vì cùng lifecycle và consumer.

**Alternatives considered**:

- Queue mang config/scope/credential: stale, lớn và rò secret.
- API generic connector: chưa có source loại thứ hai để biện minh abstraction public.
- Breaking sửa F000 contract: F001 thêm paths/schema, không đổi semantics F000.

## R12 — Fixture, verification và ngân sách

**Decision**: Một fixture SQL versioned tạo `customer`, `product`, `orders`, `order_item`,
`audit_log` và một view, có composite FK/key, nullable/numeric/time/boolean/JSONB/comment.
Gold metadata là JSON canonical versioned; drift SQL thêm `customer.loyalty_tier`, remove
scenario tách riêng. Unit test fake connector cho scope/state/fingerprint/diff; integration dùng
CRM PostgreSQL thật; E2E chứng minh happy path, unchanged rerun và drift.

PoC target tối đa 100 relations/2,000 columns trong một source fixture; connection test deadline
30 giây, discovery deadline 120 giây, source connect/statement timeout không vượt deadline,
execution tối đa 2 attempts cho transient error. Không đặt throughput/SLO production.

**Rationale**: Target đủ rộng hơn fixture nhưng vẫn cho phép fetch-all ba query và fault test
kết thúc hữu hạn. Gold expectation làm kết quả định lượng, không phụ thuộc manual inspection.

**Alternatives considered**:

- Benchmark production: không có workload/scale requirement.
- Chỉ manual demo: không chứng minh canonical correctness/idempotency.
- Sinh data record lớn: F001 chỉ kiểm metadata.

## Resolution Summary

Không còn unknown hoặc gate cần user quyết định. ProcessingPlan không được tạo vì F001 chưa
kích hoạt handoff sang Layer 2 và không tuyên bố Layer 1 hoàn chỉnh; discovery provenance là
Evidence tối thiểu đi cùng DataAsset/MetadataVersion. Khi feature Layer 2 cần handoff,
ProcessingPlan phải được đặc tả/công bố trước consumer integration.
