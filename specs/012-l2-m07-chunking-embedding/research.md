<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Thiết kế ban đầu ghi *chưa hiện thực*; nay đã hiện thực và chạy thật trên 120 PDF.
> - Chốt hai profile: BM25 (A) trước, `bge-m3` (B) sau; chỉ tài liệu được chunk.
> - Thêm reader V2 cho Layer 3 và tiêu đề từ kết quả M06 đã chấp nhận.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research decisions — L2-M07 Chunking & Embedding

Các quyết định dưới đây được chốt từ D1, D2 và repository hiện tại. Không còn planning
clarification chưa giải quyết; model/tokenizer/secret/profile cụ thể là operator configuration fail-closed.

## R-01 — Tokenizer và embedding runtime boundary

**Decision**: Domain/application phụ thuộc `TokenizerPort` và `EmbeddingProviderPort`. Core không
thêm ML dependency nặng. Adapter chỉ được chọn bởi immutable published profile chứa exact artifact
digest/revision, tokenizer, dimension, limits, runtime/device và execution kind. Baseline thật là
local; external route mặc định tắt.

**Rationale**: Repository chưa pin ML runtime/model, còn D2 cấm đoán/download latest hoặc tự chuyển
paid provider. Port giữ business logic xác định và cho operator chốt runtime mà không nhiễm domain.

**Alternatives considered**:

- Thêm `transformers`/`torch` ngay: loại vì chưa có model/runtime được duyệt và làm rộng lock/deploy.
- Dùng characters/4 hoặc whitespace tokens: loại vì limit áp trên exact prepared tokenizer input.
- External SaaS mặc định: loại vì privacy/access policy và local baseline.

## R-02 — Deterministic chunk algorithm

**Decision**: Partition theo document/record/section/access, tạo typed atomic units, rồi greedy pack
theo source order hướng tới 500 với min mềm 200 và hard max 700. Mandatory dependencies có thể vượt
target tới hard max. Safe split dùng versioned sentence/token-character hoặc syntax boundary. Overlap
là cited suffix riêng ≤64, bị bỏ trước primary. Render/mask/tokenize repack tối đa hai passes.

**Rationale**: Hiện thực trực tiếp D2 steps 01–08, tái lập được, giữ cấu trúc và có termination rõ.

**Alternatives considered**:

- Recursive/random splitter: loại vì order/identity/boundary không ổn định.
- Trộn section/customer/ACL để đủ min: loại vì citation/access semantics.
- Truncate primary: loại vì làm mất evidence âm thầm.

## R-03 — Chunk identity và incremental reuse

**Decision**: Tách reusable `chunk_key` khỏi exact-version `artifact_id`. Affected set là changed
section/access partition cộng overlap/dependency neighbors. Chỉ reuse ngoài set khi content/profile/
ACL khớp và vẫn tạo citation binding cho source version mới. Không chứng minh stable anchor thì full
rechunk kèm `reuse_unavailable_reason`.

**Rationale**: Giải quyết xung đột BR03/AC03 mà không hứa một edit chỉ đổi một chunk hoặc artifact ID
giữ nguyên qua source versions.

**Alternatives considered**:

- Đưa whole document version vào reusable key: loại vì ngăn reuse hợp lệ.
- Giữ artifact ID qua source versions: loại vì citation không còn exact immutable binding.
- Global ordinal làm key: loại vì upstream insertion gây churn lớn.

## R-04 — Citation/source map

**Decision**: Ordered rendered code-point ranges có kind `SOURCE`, `GENERATED_SEPARATOR`,
`GENERATED_LABEL`, `MASK_TOKEN`. Source/mask resolve qua exact normalized spans và authorized evidence
ports. Khi upstream không có span, granularity trung thực là element.

**Rationale**: Hỗ trợ Unicode/masking/generated context mà không giả evidence hoặc DOCX page/box.

**Alternatives considered**:

- Byte/UTF-16/token offsets: loại vì D2 khóa Unicode code points.
- Label/separator là source: loại vì generated context không phải evidence.
- Mở parser/private raw store: loại bởi public-contract boundary.

## R-05 — Cache identity và corruption

**Decision**: Cache key bind organization, access partition, masking root, exact prepared-input hash
và full profile root. Hit phải authorize và kiểm payload/row checksum, dimension, finite values,
profile fingerprint. Entry hỏng bị quarantine→miss; concurrent writers dùng CAS winner.

**Rationale**: Ngăn same-text cross-tenant/ACL leak và reuse vector sai model.

**Alternatives considered**:

- Global text hash: loại vì tenant/privacy leak.
- Tin descriptor metadata mà không kiểm payload: loại vì không phát hiện corruption/drift.
- Loser overwrite winner: loại vì phá immutable/idempotent effect.

## R-06 — Batch và partial-response integrity

**Decision**: Batch giới hạn bởi min của 32 và profile/provider item/token/byte limits. Validate
expected IDs/fingerprint trước promote. Unknown/duplicate IDs, wrong fingerprint hoặc dimension làm
toàn response invalid. Response hợp lệ có item-level transient failure được stage valid items và chỉ
retry missing/transient IDs với stable keys.

**Rationale**: Giữ đúng item→vector binding nhưng vẫn phục hồi tiết kiệm từ legitimate partials.

**Alternatives considered**:

- Zip vector theo position: loại vì partial/out-of-order response.
- Retry toàn valid partial batch: loại vì duplicate cost/effect.
- Bù zero vector: loại vì false completeness.

## R-07 — Vector canonical representation

**Decision**: Kiểm finite/exact dimension/norm>1e-12, L2 normalize, convert little-endian float32,
kiểm norm tolerance≤1e-4, checksum canonical bytes. Matrix shard sort theo item ID, có sidecar row
binding/checksum; flush tại 256 rows hoặc 4 MiB.

**Rationale**: Checksum mô tả đúng stored bytes, không phụ thuộc JSON float formatting và giữ payload
bounded.

**Alternatives considered**:

- JSON float arrays: loại do format instability và kích thước.
- Hash float64 rồi lưu float32: loại vì checksum không mô tả payload.
- Vector trong event/status/DB metadata: loại bởi privacy/size/ownership.

## R-08 — Persistence và transaction boundary

**Decision**: Durable metadata ở `m07_*` theo existing Layer 2 migration lineage. Mỗi batch transaction
commit metadata/checkpoint/outbox cùng fence/CAS. Inference/object calls ở ngoài transaction và được
reconcile bằng stable request/effect keys.

**Rationale**: Tránh long transaction, đạt RPO=0 cho committed effects và không coi broker/cache/
process memory là authority.

**Alternatives considered**:

- Chỉ Celery/Redis checkpoint: loại bởi Constitution.
- Giữ transaction trong inference: loại vì timeout/lock/uncertain effect.
- Alembic base/schema riêng: loại vì repository có một Layer 2 lineage.

## R-09 — Fake, real và external execution

**Decision**: `TEST_FAKE` có fixed small dimension cho fixture và bị real/final gate từ chối.
`REAL_MODEL` local adapter ghi exact provenance/runtime/device và profile tolerance. External adapter
optional/off, cần current policy, endpoint/identity allowlist và masking attestation trước network.

**Rationale**: Cho phép phát triển deterministic mà không giả model quality/privacy readiness.

**Alternatives considered**:

- Fake thỏa M07 Done: loại theo evidence rules.
- Bitwise real-model equality mọi hardware: loại vì không đúng kỹ thuật.
- Old snapshot override current revoke: loại vì current deny phải chặn.

## R-10 — Intermediate và final publication

**Decision**: M07 sets chỉ `READY`/`COMMITTED` theo required-item rules rồi emit sealed refs cho M08.
M08 quyết định required/optional omissions, review/rework và final publication. M07 không ghi
publication state hay tự biến provider failure thành optional.

**Rationale**: Giữ ownership và ngăn intermediate durability thành serving authority.

**Alternatives considered**:

- Publish ngay sau vector staging: loại vì thiếu M08 quality/receipt.
- Dùng completed-module/capability boolean làm evidence: loại vì không bind run data.
