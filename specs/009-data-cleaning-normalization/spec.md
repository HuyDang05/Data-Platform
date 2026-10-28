# Module Specification: L2-M04 — Data Cleaning & Normalization

**Tên tiếng Việt**: Module làm sạch và chuẩn hóa dữ liệu  
**Status**: DRAFT  
**Owner**: Layer 2 / L2-M04  
**Boundary**: Chuẩn hóa representation từ output đã commit của L2-M02 và L2-M03, đồng thời bảo toàn evidence và lineage  
**Date**: 2026-10-28

## Purpose and outcomes

L2-M04 chuyển dữ liệu đã ingest từ MongoDB và nội dung tài liệu đã trích xuất từ Google Drive về
các representation downstream có version, xác định và truy ngược được. Module áp dụng policy ánh
xạ và chuẩn hóa đã đăng ký; phân biệt rõ giá trị nguồn, representation chuẩn hóa, trạng thái null,
validation observation và mọi bước biến đổi.

Kết quả quan sát được là `NormalizedRecordV1` cho record có cấu trúc hoặc
`NormalizedArtifactV1` cho tài liệu, kèm `TransformationEventV1`, `TransformationLineageV1` và
`ValidationObservationV1`. Cùng input bất biến và cùng policy version phải luôn tạo cùng identity,
field state, lineage và checksum; replay hoặc duplicate delivery không tạo thêm business effect.

L2-M04 không sửa evidence nguồn, không bịa giá trị bị thiếu, không dùng LLM để tự điền, không hợp
nhất entity giữa các nguồn và không gán semantic/business meaning vượt quá mapping policy đã được
review.

## User scenarios and testing

### US-01 — Chuẩn hóa record MongoDB có lineage đầy đủ (Priority P1)

Một data steward muốn dữ liệu có cấu trúc từ M02 hội tụ về canonical field contract mà vẫn truy
ngược được từng field tới raw envelope và raw field path ban đầu.

**Acceptance scenarios**

1. **Given** một committed `RawEnvelopeV1` và mapping policy phù hợp, **when** M04 chuẩn hóa record,
   **then** module tạo đúng một `NormalizedRecordV1` có policy/version, deterministic checksum và
   lineage cho mọi field được phát ra.
2. **Given** field nguồn missing, explicit null, empty, unknown, invalid hoặc redacted, **when**
   mapping chạy, **then** sáu trạng thái được giữ riêng và không trạng thái nào bị đổi thành giá trị
   hợp lệ giả.
3. **Given** một field mới chưa có mapping, **when** record được xử lý, **then** raw field không bị
   silent drop; module tạo observation/review reference và giữ raw evidence.

### US-02 — Chuẩn hóa text và identifier mà không đổi identity ngoài policy (Priority P1)

Một consumer cần text, email, phone và mã khách hàng ở representation nhất quán nhưng không được
đánh mất leading zero, case có ý nghĩa hoặc bằng chứng locale/quốc gia.

**Acceptance scenarios**

1. **Given** policy chỉ định Unicode, whitespace và case mode, **when** cùng raw text được xử lý
   nhiều lần, **then** representation và transformation events giống hệt nhau.
2. **Given** email hợp lệ về cấu trúc, **when** policy email được áp dụng, **then** domain được
   canonicalize theo policy, local-part không bị đổi case ngoài rule rõ ràng và output không tuyên
   bố email có thể nhận thư.
3. **Given** số điện thoại thiếu country/region evidence hoặc mã khách hàng có leading zero,
   **when** normalization được yêu cầu, **then** module không đoán country code, không ép mã thành
   số và ghi trạng thái ambiguous/invalid phù hợp.

### US-03 — Chuẩn hóa thời gian, số, tiền tệ và đơn vị không suy đoán (Priority P1)

Một downstream consumer cần giá trị có kiểu ổn định nhưng chỉ khi input và policy cung cấp đủ
locale, timezone, currency hoặc unit evidence.

**Acceptance scenarios**

1. **Given** timestamp có offset hoặc timezone rõ ràng, **when** chuẩn hóa, **then** instant và
   timezone evidence ban đầu đều được bảo toàn trong lineage.
2. **Given** ngày `01/02/2026` không có locale rule, **when** mapping chạy, **then** module tạo
   `LOCALE_AMBIGUOUS` observation và không chọn ngày 1 tháng 2 hoặc 2 tháng 1.
3. **Given** decimal, currency hoặc unit có rule và conversion factor versioned rõ ràng, **when**
   chuẩn hóa, **then** scale, currency/unit nguồn, factor và rounding reason được ghi; nếu thiếu
   evidence thì không conversion hợp lệ giả nào được phát ra.

### US-04 — Chuẩn hóa tài liệu và giữ nguyên citation identity (Priority P1)

Một downstream consumer muốn text/table/cell ở representation đã chuẩn hóa nhưng phải lần ngược
được chính xác đến document version, element, page/block hoặc paragraph/table/cell nguồn.

**Acceptance scenarios**

1. **Given** committed `DocumentVersionV1` và ordered `DocumentElementV1`, **when** M04 xử lý,
   **then** `NormalizedArtifactV1` giữ document/element identity, reading order và
   `CitationLocatorV1` cho từng normalized element.
2. **Given** table và cell trong DOCX, **when** text trong cell được chuẩn hóa, **then** table/row/
   column/cell position và parent-child relationship không bị flatten hoặc tách khỏi citation.
3. **Given** extracted text và normalized text khác nhau, **when** output được đọc, **then** consumer
   phân biệt được observed extraction với normalized representation và thấy transformation reason.

### US-05 — Phát hiện drift và mapping chưa biết mà không mất dữ liệu (Priority P2)

Data steward cần biết field mới, field mất hoặc type đổi trước khi cập nhật policy, trong khi lịch sử
cũ vẫn bất biến.

**Acceptance scenarios**

1. **Given** field mới hoặc enum value chưa map, **when** normalization chạy, **then** module tạo
   observation có source path/type/policy context và review reference; không silently drop hoặc
   chọn giá trị gần giống.
2. **Given** expected field bị mất, **when** record được xử lý, **then** field có trạng thái
   `MISSING` và drift observation, không default từ record khác.
3. **Given** mapping policy version mới, **when** dữ liệu được replay theo policy mới, **then** output
   version mới được tạo; output và lineage của policy cũ không bị sửa hoặc ghi đè.

### US-06 — Replay, redelivery và duplicate assessment an toàn (Priority P1)

Worker có thể crash, nhận lại command hoặc cùng input reference nhiều lần. Data steward cũng có thể
yêu cầu đánh dấu duplicate candidate trong cùng một published source.

**Acceptance scenarios**

1. **Given** cùng input reference/checksum và policy version được giao 100 lần, **when** xử lý,
   **then** chỉ một semantic output effect tồn tại và mọi lần trả cùng receipt/checksum/lineage.
2. **Given** crash trước hoặc sau output/checkpoint commit, **when** resume, **then** kết quả cuối
   byte-for-byte tương đương, checkpoint không vượt output bền vững và lineage không bị đứt.
3. **Given** policy cho phép đánh giá duplicate trong một source binding, **when** hai record có
   duplicate key tương đương, **then** module chỉ ghi duplicate group/observation theo policy và giữ
   từng record/evidence; không merge entity, không chọn dữ liệu từ source khác.

## Scope

### In scope

- Consume versioned M01 step command cho normalization và immutable input references từ M02/M03.
- Đọc committed complete `RawEnvelopeV1` batches qua public M02 reader.
- Đọc committed complete `DocumentVersionV1`/`DocumentElementV1`/`CitationLocatorV1` batches qua
  public M03 reader.
- Tạo versioned `NormalizedRecordV1` hoặc `NormalizedArtifactV1`, transformation events/lineage,
  validation/drift observations, batch receipt/reference và normalization checkpoint.
- Versioned mapping policy cho source-field → canonical-field, enum mapping, null semantics,
  text/identifier/temporal/numeric/currency/unit normalization và document representation.
- Preserve raw value/evidence reference, original field/element path, source binding, upstream
  checksum, citation và complete provenance.
- Idempotent command/input/output handling, bounded batch processing, resume và append-only replay.
- Optional duplicate-candidate assessment chỉ trong cùng organization/source/asset và chỉ khi policy
  version chỉ định deterministic duplicate key.

### Out of scope

- Cross-source entity merge, record linkage, survivorship, golden record hoặc identity resolution;
  L2-M05 sở hữu các hành vi này.
- Semantic enrichment, relation extraction, business classification hoặc business meaning;
  L2-M06 sở hữu các hành vi này.
- LLM, generative model hoặc heuristic tự điền missing value, timezone, locale, country, currency,
  unit, enum hay identifier.
- Thay đổi raw document, raw envelope, extracted document, element, citation hoặc upstream history.
- OCR, image extraction, parser routing hoặc file verification; L2-M03 sở hữu các hành vi này.
- Đọc trực tiếp M02/M03 tables, repositories, content stores hoặc import internal types.
- Imputation thống kê, anomaly correction, PII redaction policy authoring hoặc legal retention
  decision. M04 chỉ bảo toàn `REDACTED` state khi evidence/policy đầu vào chỉ định.
- Quality approval/rejection workflow; L2-M08 sở hữu quyết định review và release.
- Ghi trực tiếp production catalog/search/vector store hoặc định nghĩa Layer 3 long-term schema.

## Public contracts

| Contract | Producer | Consumers | Version | Compatibility |
| --- | --- | --- | --- | --- |
| `ProcessingStepCommandV1` (M04 normalization operations) | L2-M01 | L2-M04 | DRAFT v1 | Unsupported major/operation fails closed; input references only |
| `RawEnvelopeBatchReferenceV1` / `RawEnvelopeBatchReaderV1` | L2-M02 | L2-M04 | M02 v1 baseline | Exact organization/source/asset/checksum binding; committed complete batches only |
| `DocumentExtractionBatchReferenceV1` / `DocumentExtractionBatchReaderV1` | L2-M03 | L2-M04 | M03 v1 baseline | Exact sealed-root/checksum binding; committed complete documents only |
| `NormalizationPolicyV1` / `MappingPolicyV1` | L2-M04 | L2-M04 workers and review tooling | DRAFT v1 | Immutable version; semantic change creates a new version |
| `NormalizedFieldV1` | L2-M04 | L2-M05/M06/M07/M08 | DRAFT v1 | Null-state and lineage semantics are closed; breaking meaning requires a new major |
| `NormalizedRecordV1` | L2-M04 | L2-M05/M06/M08 | DRAFT v1 | Immutable output version; append-only replay under new policy |
| `NormalizedArtifactV1` | L2-M04 | L2-M06/M07/M08 | DRAFT v1 | Preserves M03 document/element/citation identity and order |
| `TransformationEventV1` / `TransformationLineageV1` | L2-M04 | downstream lineage/audit/review consumers | DRAFT v1 | Event chain is append-only and checksum-bound |
| `ValidationObservationV1` | L2-M04 | L2-M08 and evidence consumers | DRAFT v1 | Additive observation codes only within registered minor versions |
| `NormalizationBatchReferenceV1` / `NormalizationBatchReaderV1` | L2-M04 | L2-M01 and downstream protocol consumers | DRAFT v1 | Reference/count/checksum/completeness only in orchestration messages |
| `NormalizationCheckpointV1` | L2-M04 | L2-M01 recovery and M04 resume | DRAFT v1 | Immutable predecessor chain bound to input and policy |
| `ProcessingStepStatusV1` | L2-M04 | L2-M01 | DRAFT v1 | Reference/checkpoint/evidence only; no raw or normalized body |

### Canonical output requirements

Every normalized output MUST include organization/run/step identity; upstream module and immutable
batch/artifact reference; source/config/manifest/reference/asset binding; upstream record/document/
element identity and checksum; normalization/mapping policy identity/version/checksum; canonical
output identity/checksum; completeness; transformation lineage root; validation observation
references; created time; and predecessor/replay identity when applicable.

Every `NormalizedFieldV1` MUST include canonical field identity/path, field state, optional
normalized value, raw source field/element reference, raw value representation or immutable raw
value checksum/reference, transformation reason, mapping rule identity, transformation-event
references and validation-observation references. A derived field MUST name all source fields and
the registered derivation rule; otherwise it is invalid output.

## Domain invariants

### Input, policy and output identity

- **L2-M04-BR01**: Input MUST be a registered `ProcessingStepCommandV1` targeted to L2-M04 with a
  supported normalization operation, current fence/deadline context and immutable M02 or M03 input
  reference. Unsupported command/major/operation MUST fail closed.
- **L2-M04-BR02**: Organization, run, step, source, config, manifest, reference, asset and upstream
  artifact binding MUST match across command, public reader request and returned input. Mismatch
  MUST produce zero normalized output.
- **L2-M04-BR03**: M04 MUST consume M02/M03 only through their versioned public readers. It MUST NOT
  import upstream internals, query upstream tables or construct private content-store locations.
- **L2-M04-BR04**: Only committed complete upstream batches/artifacts with exact checksum and
  supported contract major may be normalized. Partial, unsealed, checksum-mismatched or foreign
  input MUST NOT be exposed as successful normalization.
- **L2-M04-BR05**: Every run MUST bind one immutable normalization policy and one immutable mapping
  policy identity/version/checksum. Policy changes MUST NOT affect an active run or historical
  output.
- **L2-M04-BR06**: `RawEnvelopeV1` input MUST produce `NormalizedRecordV1`; M03 document input MUST
  produce `NormalizedArtifactV1`. A record and document MUST NOT be silently coerced into the other
  output kind.
- **L2-M04-BR07**: Normalized identities and checksums MUST derive from exact upstream identity/
  checksum, canonical field states/values, policy versions and lineage. Worker, timing, delivery
  order and storage sequence MUST NOT affect output identity.
- **L2-M04-BR08**: Output, transformation event, lineage, observation, receipt and checkpoint
  history MUST be append-only. A replay with a new policy creates a new output version and MUST NOT
  rewrite or relabel prior history.
- **L2-M04-BR09**: Raw evidence MUST remain recoverable through immutable upstream references and
  per-field source paths/checksums. A normalized value MUST never replace, mutate or become the sole
  surviving copy of raw evidence.

### Text and identifier normalization

- **L2-M04-BR10**: Every text mapping MUST declare a Unicode mode. Default MVP mode is NFC;
  `PRESERVE`, NFC or NFKC are distinct policy choices. Compatibility folding MUST NOT occur unless
  explicitly selected because it can change identifier meaning.
- **L2-M04-BR11**: Every text mapping MUST declare a whitespace mode: `PRESERVE`, `TRIM_EDGES`,
  `COLLAPSE_INTERNAL` or a registered combination. Line breaks, non-breaking spaces and Unicode
  whitespace MUST NOT be removed by an unspecified default.
- **L2-M04-BR12**: Every text/identifier mapping MUST declare case mode: `PRESERVE`, `LOWER`,
  `UPPER` or `CASEFOLD`. Default is `PRESERVE`; case transformation MUST emit a transformation event.
- **L2-M04-BR13**: Identifier canonicalization MUST be source-field specific and preserve raw
  spelling. It MUST NOT strip punctuation, leading zeros, check digits, namespace prefixes or
  Unicode distinctions unless the exact registered rule authorizes that change.
- **L2-M04-BR14**: Email normalization MAY trim policy-approved surrounding whitespace and
  canonicalize the domain using a registered rule. Local-part case/characters MUST otherwise be
  preserved; syntactic validity MUST NOT be represented as mailbox ownership or deliverability.
- **L2-M04-BR15**: Phone normalization to an international form requires explicit country/region
  evidence from the value, source metadata or mapping policy. Without it, the value remains raw
  with `UNKNOWN`/`INVALID`/ambiguity observation; M04 MUST NOT guess a country code.
- **L2-M04-BR16**: Customer-code normalization MUST use a named source-specific rule, preserve
  leading zeros and distinguish numeric-looking codes from numbers. Unregistered formats MUST not
  be silently padded, truncated or converted.

### Temporal, numeric, currency and unit normalization

- **L2-M04-BR17**: Date/time parsing MUST use an explicit format family and locale policy. Ambiguous
  day/month ordering, two-digit year or incomplete date MUST NOT be resolved without registered
  evidence; it produces an ambiguity/invalid observation while retaining raw input.
- **L2-M04-BR18**: A datetime without offset/timezone MUST NOT be converted to an instant unless
  source metadata or mapping policy supplies an explicit timezone. Applied timezone, daylight-
  saving resolution and original representation MUST be recorded in lineage.
- **L2-M04-BR19**: Temporal normalization MUST distinguish date, local time, local datetime,
  offset datetime, instant and duration. These types MUST NOT be substituted for one another by
  convenience defaults.
- **L2-M04-BR20**: Numeric normalization MUST use exact decimal semantics with explicit decimal/
  grouping separators, scale and rounding rule. Binary approximation, hidden rounding and locale
  guessing are forbidden.
- **L2-M04-BR21**: Currency normalization requires an explicit currency code/symbol resolution rule.
  A bare symbol or number that is ambiguous across currencies MUST remain unresolved and generate
  an observation; M04 MUST NOT infer currency from unrelated records.
- **L2-M04-BR22**: Unit normalization requires source unit evidence and a versioned conversion rule.
  Output MUST retain original value/unit, target value/unit, factor/formula and rounding reason.
  Incompatible dimensions or unknown units MUST not yield a converted value.
- **L2-M04-BR23**: Locale evidence MUST be bound to the source field, source metadata or mapping
  policy version. Runtime host locale, worker timezone and processing location MUST never influence
  normalization.

### Null and value-state semantics

- **L2-M04-BR24**: `MISSING`, `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID` and `REDACTED` are six
  distinct closed field states. Their serialized values, checksums, lineage and observations MUST
  remain distinguishable.
- **L2-M04-BR25**: `MISSING` means the expected source path was absent; `EXPLICIT_NULL` means it was
  present with a source null; `EMPTY` means present with an exactly empty value/container under the
  field policy. Whitespace-only text MUST NOT become empty unless whitespace policy explicitly
  produces that result and records the transformation.
- **L2-M04-BR26**: `UNKNOWN` requires an explicit registered source token/state; `INVALID` means a
  present value failed a registered parse/constraint; `REDACTED` requires explicit source or
  authorized policy evidence. M04 MUST NOT use these states as interchangeable error buckets.
- **L2-M04-BR27**: A non-present or non-valid state MUST NOT receive a fabricated normalized value.
  Defaults are allowed only as separately labeled derived fields with an explicit policy rule and
  source/reason lineage; they MUST NOT overwrite the source field state.

### Mapping, transformation and lineage

- **L2-M04-BR28**: Each emitted canonical field MUST resolve through an immutable mapping rule from
  one or more exact source paths/elements. Unmapped source content MUST be preserved and surfaced
  through observation/review; it MUST NOT be silently dropped.
- **L2-M04-BR29**: Enum mapping MUST be explicit and versioned. Unknown enum values MUST preserve
  raw value and produce `UNMAPPED_ENUM`; fuzzy/nearest-value substitution is forbidden.
- **L2-M04-BR30**: Every transformation MUST emit a stable reason code and event containing rule
  identity/version, before-state reference/checksum, after-state reference/checksum and sequence in
  the field lineage chain. Raw sensitive value MUST not be copied into operational logs/events.
- **L2-M04-BR31**: Derived fields require a registered deterministic derivation rule and complete
  lineage to every contributing source field/element. A missing contributor MUST produce a
  non-valid state or observation, not an invented value.
- **L2-M04-BR32**: Field order and object-key order that are not declared semantic MUST not change
  canonical checksum. Array order, document reading order and table/cell coordinates that are
  declared semantic MUST affect checksum.
- **L2-M04-BR33**: Output checksum MUST cover contract major, output kind, upstream binding/checksum,
  policy identities/checksums, canonical field states/values, lineage root and relevant citation
  identities. Any semantic change MUST change the checksum.

### Document normalization

- **L2-M04-BR34**: Each normalized document element MUST retain the exact M03 document version,
  element identity, kind, hierarchy, reading order and `CitationLocatorV1`; M04 MUST NOT issue a
  replacement citation for the same observed location.
- **L2-M04-BR35**: Normalized text MUST remain linked to its extracted text checksum/reference and
  page/block, part/paragraph or byte/line location. Text MUST NOT be detached into an untraceable
  record or concatenated across citations without a derived artifact and complete source list.
- **L2-M04-BR36**: Table, row, column and cell identity/position MUST be preserved. Flattening or
  reordering is allowed only as a separately identified derived representation whose lineage still
  resolves to every original table/cell citation.
- **L2-M04-BR37**: Extracted facts and normalized representations MUST be distinct types/fields.
  Normalization MUST NOT claim that case, whitespace, parsed date/number or mapped enum was directly
  observed by the parser.

### Schema drift, dedupe and replay

- **L2-M04-BR38**: Field added, field removed, source type changed, mixed shape and unknown mapping
  MUST produce versioned observations bound to source path, input identity, policy and affected
  output. Drift MUST NOT mutate upstream evidence.
- **L2-M04-BR39**: Unknown field/mapping/type MAY complete with review-required status only when
  policy permits preserving it safely; it MUST never be silently discarded or falsely reported as
  fully mapped.
- **L2-M04-BR40**: Policy publication and activation MUST be immutable and forward-only. New policy
  versions affect only new normalization attempts/replays explicitly bound to them; historical
  normalized outputs and lineage remain readable unchanged.
- **L2-M04-BR41**: Command, input batch, output batch, record/artifact and transformation-event
  dedupe MUST be durable. Duplicate delivery returns the prior receipt/reference and creates zero
  additional business records/events.
- **L2-M04-BR42**: Output receipt and corresponding checkpoint MUST commit atomically or in a
  recoverably ordered sequence. A checkpoint MUST never advance past its exact durable output and
  lineage root.
- **L2-M04-BR43**: Within-source duplicate assessment is permitted only when a policy defines exact
  source scope, deterministic keys and comparison rules. Default action is annotation/grouping;
  source records/artifacts and lineage MUST remain individually retrievable.
- **L2-M04-BR44**: Duplicate assessment MUST NOT compare or merge across source/asset boundaries,
  perform survivorship or create a golden record. Such work belongs to L2-M05.
- **L2-M04-BR45**: M04 MUST NOT call an LLM, infer missing business facts, assign entity identity,
  infer relations or use downstream feedback to rewrite normalized history.
- **L2-M04-BR46**: M04 returns immutable output/checkpoint/evidence references through its public
  boundary and reference-only status to M01. Raw/normalized values MUST NOT be embedded in M01
  messages, audit logs, metrics or exception text.

## Normalization and resume model

### Batch lifecycle

1. Validate command version, operation, organization, lease/fence, deadline and immutable input
   reference.
2. Resolve exact policy/mapping versions and validate their compatibility with the input kind and
   source binding.
3. Read one committed complete upstream batch/page through the M02 or M03 public reader and verify
   checksum, cursor and provenance.
4. Classify source-field states before transformation; retain raw path/value evidence reference.
5. Apply registered mapping, text/identifier/temporal/numeric rules in deterministic field and
   element order; create transformation events and validation/drift observations.
6. Validate canonical field/output invariants, citation preservation and deterministic checksums.
7. Atomically commit output, lineage/observation receipt and the checkpoint that follows that exact
   output.
8. Seal the terminal normalization batch and return reference-only status; duplicate/replay returns
   prior receipts or creates a distinct policy-bound output version as requested.

### Checkpoint and replay rules

- Checkpoints bind organization/run/step/fence, upstream module/reference/checksum/cursor, source
  binding, output kind, policy/mapping versions and last durable output/lineage receipt.
- Record input checkpoints advance by committed record/batch position; document checkpoints advance
  by committed document/element page position exposed by the M03 public reader.
- Resume revalidates upstream immutable checksum and policy binding before processing new input.
- A terminal checkpoint returns the prior terminal receipt without rereading or re-emitting output.
- Replay with the same policy/effect key reuses existing output. Replay under a new policy uses a
  new semantic effect and predecessor lineage; it never overwrites history.

## Schema drift and review model

Required observation classes include `FIELD_ADDED`, `FIELD_REMOVED`, `TYPE_CHANGED`,
`MIXED_SHAPE`, `UNMAPPED_FIELD`, `UNMAPPED_ENUM`, `LOCALE_AMBIGUOUS`, `TIMEZONE_MISSING`,
`CURRENCY_AMBIGUOUS`, `UNIT_UNKNOWN`, `INVALID_FORMAT` and `DUPLICATE_CANDIDATE`.

Each observation records safe source path/element identity, input and policy identity, expected and
observed type/state where applicable, affected count, severity, deterministic reason code, review
requirement and correlation/causation. It does not copy sensitive raw value into logs or orchestration
messages. M04 owns the observation; L2-M08 owns any human review outcome.

## Use cases and ports

### Use cases

- Consume and validate an M04 normalization command.
- Read committed M02 raw-envelope batches or M03 extracted-document batches.
- Resolve immutable normalization/mapping policy compatible with source and input kind.
- Classify null/value state and normalize text, identifiers, time, numbers, currency and units.
- Normalize document elements while preserving identity, hierarchy, order and citation.
- Create deterministic records/artifacts, transformation events/lineage and validation observations.
- Evaluate policy-authorized within-source duplicate candidates without merging records.
- Commit checkpoints, resume after crash/redelivery and replay under the same or a new policy.
- Serve committed complete normalization batches to downstream modules and safe status to M01.

### Required ports

- Public M02 raw-envelope batch reader port.
- Public M03 extracted-document batch reader port.
- M04-owned immutable normalization/mapping policy reader.
- M04-owned command receipt and semantic dedupe port.
- Normalized record/artifact, transformation lineage, validation observation and immutable batch
  receipt persistence ports.
- Normalization checkpoint/replay-history port.
- Clock, canonical checksum, deadline and bounded-work coordination ports.
- Reference-only output reader and step-status publisher ports.

M04 domain MUST have no MongoDB/Google/parser SDK, M02/M03 internal type, LLM, entity-resolution,
transport or production Layer 3 dependency. Concrete readers and persistence belong behind public
application ports.

## Data ownership

- **NormalizationCommandReceipt**: immutable command digest, effect key, fence and accepted/terminal
  outcome.
- **NormalizationPolicyV1 / MappingPolicyV1**: immutable rules, compatibility range, activation
  state, checksum and predecessor identity.
- **NormalizedRecordV1**: source-record-bound canonical fields, states, checksum and lineage root.
- **NormalizedArtifactV1**: document/element/citation-bound normalized representation, order,
  checksum and lineage root.
- **NormalizedFieldV1**: canonical path, state/value, raw evidence reference, mapping reason and
  event/observation links.
- **TransformationEventV1 / TransformationLineageV1**: append-only rule applications and ordered
  derivation graph from raw/extracted evidence to normalized output.
- **ValidationObservationV1**: safe drift/ambiguity/invalid/duplicate candidate evidence and review
  requirement.
- **NormalizationCheckpointV1**: immutable upstream/output/policy position and predecessor chain.
- **NormalizationBatchReceipt/ReferenceV1**: immutable output counts, completeness, checksum,
  checkpoint and retrievable M04-owned reference.

Only L2-M04 may write this state in its own migration namespace. M01 and downstream modules consume
only public contracts/readers and MUST NOT query M04 tables. Retention MUST preserve every policy-
bound output version, source evidence reference, transformation lineage, observation, dedupe receipt
and checkpoint for the configured audit/replay window.

## Security and failure model

| Failure | Classification | Required outcome |
| --- | --- | --- |
| Wrong organization/source/input/policy binding | Security / non-retryable | Fail before output; non-disclosing reason |
| Upstream partial/unsealed/checksum mismatch | Integrity / non-retryable | Zero normalized output; retain safe evidence |
| Missing/unknown mapping | Reviewable or non-success per policy | Preserve raw evidence; observation; never silent drop |
| Invalid/ambiguous value | Field validation | Preserve raw state; no fabricated valid value |
| Policy incompatible or changed during run | Configuration / quarantined | Keep immutable snapshot; require explicit new run/version |
| Resource/deadline limit | Retryable only from durable checkpoint | No partial output represented as complete |
| Worker crash/lost acknowledgement | Recoverable | Reuse receipt/checkpoint; no duplicate business effect |
| Cross-source duplicate/merge request | Forbidden operation | Reject or route to L2-M05; zero merge effect |
| Raw/sensitive value in forbidden surface | Security incident | Redact operational surface; fail safe; retain reference-only evidence |

- **L2-M04-NFR01**: Every command, read, policy, record/artifact, field, event, observation,
  checkpoint and status MUST be organization-bound. Foreign identity reuse fails closed without
  revealing existence or values.
- **L2-M04-NFR02**: Raw and normalized values, document text, emails, phones and customer codes MUST
  NOT appear in application logs, audit summaries, metrics, M01 messages, exception text or failure
  diagnostics. These surfaces carry only safe identities, counts, states and reason codes.
- **L2-M04-NFR03**: Credentials, upstream content locations and resolved secrets MUST remain inside
  approved reader infrastructure and MUST NOT enter M04 contracts, domain or persistence.
- **L2-M04-NFR04**: Canonical values, field/output identities, lineage roots and checksums MUST use
  registered deterministic algorithms/canonicalization versions independent of host locale,
  timezone, process and delivery order.
- **L2-M04-NFR05**: Input count/bytes, field depth/count, text length, lineage/event count, mapping
  expansion, duplicate-group size, memory and processing time MUST be bounded by versioned policy.
- **L2-M04-NFR06**: Commands, input units, normalized outputs, events, observations and checkpoints
  MUST be idempotent across redelivery, retry, crash and lost acknowledgement.
- **L2-M04-NFR07**: Output, lineage root, observation receipt and checkpoint MUST commit atomically
  or in a recoverably ordered protocol; no public reader may expose incomplete output as complete.
- **L2-M04-NFR08**: For the agreed acceptance corpus within policy bounds, at least 99% of valid
  inputs MUST produce a complete deterministic output or a correctly classified review/non-success
  outcome within the M01 deadline, excluding unavailable upstream service beyond its timeout.
- **L2-M04-NFR09**: State-changing evidence MUST retain contract/policy versions, actor/module,
  timestamp, correlation/causation, run/step/fence, source binding and upstream/output checksums.
- **L2-M04-NFR10**: Domain/application invariants MUST be testable with deterministic M02/M03
  fixtures and fake public readers. Local fixture evidence MUST not be represented as live provider
  or production storage acceptance.
- **L2-M04-NFR11**: Contract drift tests MUST cover M01 command/status, both upstream public readers,
  all M04 public outputs, null-state union, lineage and observations. Unsupported major/unknown
  closed value MUST fail closed.
- **L2-M04-NFR12**: Mapping/parser/validation diagnostics exposed outside their boundary MUST use
  stable safe reason codes and MUST NOT expose raw fragments, document text, secrets, host paths or
  runtime internals.

## Acceptance criteria

- **L2-M04-AC01**: Processing the same immutable input reference/checksum 100 times with the same
  policy versions yields one semantic effect and identical normalized identities, field states,
  lineage roots, observations and output checksums.
- **L2-M04-AC02**: Every normalized field resolves to at least one exact raw field/document element
  or to a registered derived rule listing all contributors and reason; zero field lacks provenance.
- **L2-M04-AC03**: Invalid, ambiguous, missing, explicit-null, empty, unknown and redacted fixtures
  never become fabricated valid values and retain distinct states/checksums.
- **L2-M04-AC04**: MongoDB raw envelopes and Google Drive extracted documents each produce their
  appropriate versioned normalized contract consumable through one downstream M04 public reader,
  while retaining source-specific provenance.
- **L2-M04-AC05**: Duplicate command/input delivery, crash before/after commit and lost
  acknowledgement create zero duplicate business record/artifact/event and recover the same final
  receipt/checkpoint.
- **L2-M04-AC06**: Replay under the same policy reuses prior output; replay under a new policy creates
  a distinct append-only output whose lineage names the predecessor without changing history.
- **L2-M04-AC07**: Unicode composed/decomposed, whitespace and case fixtures produce exactly the
  registered policy result and transformation reason; unspecified compatibility/case folding never
  occurs.
- **L2-M04-AC08**: Identifier fixtures prove preservation of leading zeros/check digits/raw spelling
  unless a named source-specific rule transforms them; unregistered identifiers remain unresolved.
- **L2-M04-AC09**: Email fixtures preserve local-part semantics and distinguish syntax from
  deliverability; phone fixtures normalize internationally only with country/region evidence;
  customer codes never undergo implicit numeric coercion.
- **L2-M04-AC10**: Date/time fixtures distinguish date/local/offset/instant types, retain original
  timezone evidence and reject ambiguous locale or missing timezone without guessing.
- **L2-M04-AC11**: Numeric/decimal fixtures retain exact scale and declared rounding; ambiguous
  separators never produce a guessed number.
- **L2-M04-AC12**: Currency/unit fixtures convert only with explicit code/unit and registered
  versioned rule, retaining source value, factor/formula and rounding lineage; incompatible or
  unknown values remain non-valid.
- **L2-M04-AC13**: Every source-field → canonical-field and enum mapping emits raw evidence reference,
  policy/rule identity and transformation reason. Unknown enum/value mapping produces review
  observation rather than silent drop or nearest-value substitution.
- **L2-M04-AC14**: Field added/removed/type-change/mixed-shape fixtures produce deterministic drift
  observations and review references; updating policy does not rewrite prior output or observation.
- **L2-M04-AC15**: Every normalized document element preserves exact document/element/citation
  identity and reading order; table/cell fixtures preserve structural position and hierarchy.
- **L2-M04-AC16**: A consumer can distinguish extracted text/fact from normalized representation
  and trace every changed character/value through ordered transformation events to its M03 citation.
- **L2-M04-AC17**: Policy-enabled within-source duplicate fixtures create deterministic candidate
  groups/observations while retaining each record and lineage; cross-source candidates create zero
  merge/survivorship effect.
- **L2-M04-AC18**: Wrong organization/source/asset/input checksum/policy binding and foreign cursor
  each return zero normalized content through a non-disclosing failure.
- **L2-M04-AC19**: Unknown contract major, partial/unsealed input, unsupported output kind and
  incomplete lineage never return a false successful/complete status.
- **L2-M04-AC20**: Architecture and behavior evidence proves M04 calls no LLM, invents no missing
  value, imports M02/M03 only through public contracts, performs no cross-source entity merge and
  writes no production Layer 3 storage directly.

## Success criteria

- 100 repeated normalizations of every golden M02/M03 input under one policy create exactly one
  semantic effect and identical checksums/lineage.
- 100% of normalized fields in the acceptance corpus have a raw evidence link or a registered
  derived rule with all contributors and reason.
- 100% of null-state, invalid, ambiguity, unknown mapping and drift fixtures retain the correct
  distinct state and create zero fabricated valid values or silent drops.
- 100% of normalized document elements retain valid M03 citation identity; all table/cell fixtures
  retain original structural position.
- Crash/redelivery/replay tests create zero duplicate business outputs/events and no checkpoint
  beyond its durable output/lineage receipt.
- Cross-source duplicate/merge and LLM-imputation attempts create zero prohibited effect.
- At least 99% of bounded valid corpus inputs complete or receive the correct review/non-success
  classification within the orchestrator deadline.
- All contract, domain, organization-isolation, payload/log-exclusion, architecture and CP-L2-01/
  CP-L2-02 boundary tests pass without skip/xfail being counted as evidence.

## Dependencies and assumptions

- CP-L2-01 supplies locally verified M01→M02/M03 intake paths and immutable upstream output
  references. Its current status remains `IN PROGRESS`; this spec does not promote it.
- L2-M02 supplies committed complete `RawEnvelopeV1` batches and a public reader preserving typed
  raw values and drift evidence. M04 never queries M02 storage directly.
- L2-M03 supplies committed complete document versions/elements/citations and a sealed public
  reader. M04 must preserve M03 citation and parser/source lineage.
- L2-M01 supplies M04 commands, deadline/retry/fencing context and consumes reference-only status.
- Default text policy is NFC + whitespace `PRESERVE` + case `PRESERVE`; any different behavior must
  be explicit in an immutable policy version.
- Default duplicate policy is `ANNOTATE_ONLY` within one exact source/asset binding. No merge,
  deletion or survivorship is implied.
- Policy authoring, approval and activation authority are defined during planning, but published
  policy versions are immutable and organization/source scoped.
- Planning must freeze canonical serialization/checksum algorithms, policy compatibility,
  resource limits and safe observation codes without weakening no-guess, lineage or tenant rules.
- Production content storage, real transport and downstream module implementations require
  separate evidence; local readers/fixtures do not prove them.

## Acceptance checkpoints

1. **Upstream/CP-L2-01 compatibility checkpoint**: M04 consumes only exact committed public M02/M03
   references and proves producer/consumer fixture parity, organization binding and checksum
   rejection. This adds consumer evidence but does not mark CP-L2-01 PASS.
2. **Contract checkpoint**: Normalized record/artifact/field, policy, lineage, observation,
   checkpoint, batch reader and reference-only status schemas pass closed-union, unknown-major,
   prohibited-body and deterministic checksum vectors.
3. **Domain/application checkpoint**: Text/identifier/temporal/numeric/null/mapping/document/drift/
   dedupe/replay invariants pass with deterministic MongoDB and Drive-derived fixtures and no
   upstream SDK, LLM or entity-resolution dependency.
4. **Adapter/surface checkpoint**: Both upstream public readers, policy reader, persistence,
   checkpoint recovery and downstream complete-only reader prove crash/redelivery, tenant isolation,
   bounded work and body-free operational surfaces. Local adapters do not prove production storage.
5. **CP-L2-02 normalized-output checkpoint**: M01 dispatches M04 after committed M02/M03 output;
   M04 publishes deterministic complete normalized references with full transformation/citation
   lineage and downstream protocol consumers can read them. CP-L2-02 remains pending until owner/
   consumer, persistence, recovery, security and relevant environment evidence are all approved.

No checkpoint may be marked PASS from this DRAFT specification alone. Evidence must identify exact
commit/tree, environment, input fixture and upstream checksums, policy versions/checksums, commands,
results, coverage, skips and remaining production/provider acceptance.

## Clarifications

No blocking clarification remains. Planning must select exact contract shapes, canonicalization and
checksum registrations, policy approval/activation flow, bounded batch sizes and persistence/
recovery strategy while preserving the closed null-state model, no-guess rule, upstream citation/
raw evidence, append-only history and strict ownership boundaries defined here.
