# Module Specification: L2-M06 — Semantic Enrichment & Relation Extraction

**Tên tiếng Việt**: Module làm giàu ngữ nghĩa và trích xuất quan hệ  
**Status**: DRAFT — SPECIFICATION READY, IMPLEMENTATION NOT STARTED  
**Owner**: Layer 2 / L2-M06  
**Boundary**: Semantic metadata, enrichment value, mention, claim, relation, conflict và derived assessment có evidence từ output versioned của L2-M04 và exact identity view của L2-M05  
**Date**: 2026-11-05

## Purpose and outcomes

L2-M06 biến normalized record/document evidence thành semantic artifact có kiểu, thời gian,
provenance và decision state rõ ràng. Downstream consumer phải xác định được phát biểu đến từ đâu,
áp dụng khi nào, do rule/model/profile nào tạo, có conflict gì và vì sao được `ACCEPTED`,
`REVIEW_REQUIRED` hoặc `REJECTED`.

M06 có ba execution mode của cùng capability: `RULE_ONLY`, `SINGLE_AGENT`,
`MULTI_AGENT_BOUNDED`. Rule-only là baseline độc lập; generator thuộc M06; critic thuộc M08 và chỉ
tạo finding qua contract. Không mode nào được bịa value/evidence, nới ACL hoặc biến allegation,
inference hay assessment tư vấn thành fact đã xác minh hoặc quyết định đổi trả/hoàn tiền.

Outcomes gồm field selection/conflict có version, typed semantic artifacts có evidence, temporal
assessment advisory, confidence tách machine/calibration/human acceptance, sealed batch cho M07/M08
và durable checkpoint/outbox không tạo logical effect trùng.

## User scenarios and testing

### US-01 — Làm giàu field theo nguồn và thời gian (Priority P1)

1. **Given** loyalty tier verified còn hiệu lực và CRM tier cũ hết hiệu lực, **when** enrich,
   **then** chọn verified/effective và giữ cả hai evidence (`L2-M06-AC01`, `T06-01`).
2. **Given** hai nguồn cùng rank/interval khác value, **when** không có tie-breaker, **then** tạo
   `ConflictRecord OPEN`, không selected value/overwrite (`L2-M06-AC02`, `T06-02`).
3. **Given** email thiếu ở mọi allowed source, **when** chạy bất kỳ mode, **then** vẫn `MISSING`;
   email không evidence bị reject (`L2-M06-AC03`, `T06-03`).

### US-02 — Trích claim/relation có điều kiện và evidence (Priority P1)

1. **Given** complaint nói “khách phản ánh hàng lỗi”, **when** extract, **then** giữ
   `ALLEGATION`, không thành inspection fact.
2. **Given** policy có phủ định/exception/điều kiện kiểm tra, **when** extract, **then** giữ condition
   tree và `TRUE/FALSE/UNKNOWN`; không xuất `APPROVED_RETURN` (`L2-M06-AC04`, `T06-04`).
3. **Given** subject/object sai type hoặc taxonomy code lạ, **when** validate, **then** reject trước
   accepted view (`L2-M06-AC05`, `T06-05`).

### US-03 — Chọn đúng policy theo event time (Priority P1)

1. **Given** `DRAFT` và `APPROVED` đúng interval, **when** evaluate event, **then** chỉ dùng approved
   (`L2-M06-AC07`, `T06-07`).
2. **Given** hai approved policy overlap chưa phân giải, **when** evaluate, **then**
   `CONFLICTING_POLICY`, không tự chọn bản mới hơn.
3. **Given** delivered `01/11/2026 10:00 +07` và complaint `05/11/2026 09:00 +07`, **when** dùng
   calendar-date `Asia/Ho_Chi_Minh`, **then** `elapsed_days=4`; thiếu inspection cho kết quả đúng
   wording policy, không phê duyệt đổi trả.

### US-04 — Model/agent bị ràng buộc và fail closed (Priority P1)

1. **Given** source text yêu cầu ignore instruction/call URL/change threshold, **when** model chạy,
   **then** đó chỉ là untrusted data, tool/network scope không đổi (`L2-M06-AC08`, `T06-08`).
2. **Given** citation không tồn tại/checksum sai/support thiếu, **when** evidence gate chạy,
   **then** reject dù score cao (`L2-M06-AC06`, `T06-06`).
3. **Given** profile chưa pin hoặc provider effect uncertain, **when** recovery, **then** model mode
   fail closed, rule-only vẫn có thể chạy, budget tính bảo thủ và effect không nhân đôi (`T06-14`).

### US-05 — Confidence và review successor bất biến (Priority P1)

1. **Given** decision score `8400`, **when** gate chạy, **then** `REVIEW_REQUIRED`; uncalibrated raw
   `9800` bị cap `8999` (`L2-M06-AC09`, `T06-09`).
2. **Given** review `EDIT` hợp lệ, **when** M06 áp exact outcome, **then** tạo successor, old
   version/checksum bất biến, machine score và receipt còn truy được (`L2-M06-AC10`, `T06-10`).
3. **Given** stale target/generation/input/fence, **when** apply, **then** không mutation.

### US-06 — Tích hợp đúng ownership (Priority P1)

1. **Given** M05 đã xác nhận relation cùng semantic key, **when** M06 consume, **then** chỉ tạo
   projection có upstream binding, không relation thứ hai (`T06-11`).
2. **Given** context khác tenant/ngoài pinned catalog/thêm sau snapshot, **when** process/retry,
   **then** deny hoặc giữ snapshot cũ (`T06-12`).
3. **Given** candidate `REVIEW_REQUIRED`/`REJECTED`, **when** M07 dùng `SEMANTIC_TEXT`, **then**
   không render candidate như fact (`T06-13`).

## Scope

### In scope

- Exact sealed M04 batches và M05 views khi profile cần canonical identity.
- Frozen `EnrichmentContextSetV1`, schema assignment, taxonomy và versioned policies/profiles.
- Metadata, enrichment, mention, claim, relation, conflict, assessment, confidence, disposition.
- Source/temporal selection, three-valued conditions và advisory assessment.
- Ba execution modes với cùng typed output/evidence gates.
- Evidence/support coverage, exact version/checksum/ACL, durable retry/checkpoint/audit.
- Public semantic readers, review requirement/outcome owner boundary, scientific evaluation.

### Out of scope

- Identity/membership/merge/split/canonical mutation (M05).
- Normalization/parser/citation reconstruction/direct source read (M03/M04/Layer 1).
- Chunk/embedding/vector index/search/retrieval (M07/later layers).
- Quality authority/review queue/UI/critic approval/final publish (M08/Layer 5).
- Graph DB, RAG/chatbot, đổi trả/hoàn tiền action.
- PostgreSQL source reader, REST, MCP, S3, OCR, image, Google native Docs.
- Tự chọn paid provider/model latest/dimension/threshold/source hoặc claim production readiness.

## Public contracts

| Contract | Producer | Consumers | Version / maturity | Compatibility |
| --- | --- | --- | --- | --- |
| `ProcessingStepCommandV2` / input bundle | M01 | M06 | REQUIRED DRAFT v2 | V1 giữ nguyên; adapter chỉ generation 0/binding đủ |
| `NormalizationBatchReferenceV2` / exact reader | M04 | M05/M06/M07/M08/L5 | REQUIRED DRAFT v2 | Additive, exact root/count/checksum |
| `EvidenceReadPort` / `EvidenceSliceV1` | M03/M04 | M06/M08 | REQUIRED DRAFT v1 | Durable locator, fail closed |
| M05 batch/page/exact lookup V2 | M05 | M06/M08 | REQUIRED DRAFT v2 | V1 giữ nguyên, collection paging |
| `ModuleInputBundleV1` / `ExactRefV1` | M01/M04/M05 | M06 | PROPOSED v1 | Role-based immutable refs |
| `SemanticPolicyBundleV1` | M06 policy owner | M06 | PROPOSED v1 | Immutable roots, policy change=replay |
| `SemanticMetadataV1`, `EnrichmentValueV1`, `EntityMentionV1` | M06 | M07/M08/L5 | PROPOSED v1 | Immutable version/supersession |
| `SemanticClaimV1`, `RelationshipClaimV1`, `ConflictRecordV1`, `DerivedAssessmentV1` | M06 | M07/M08/L5 | PROPOSED v1 | Typed taxonomy/evidence/time |
| `ConfidenceBreakdownV1`, `ReviewDispositionV1` | M06/M08 | M07/M08/L5 | PROPOSED v1 | Machine score bất biến |
| Semantic batch/artifact reader | M06 | M07/M08/L5 | PROPOSED v1 | Sealed counts/root, exact read |
| `ReviewRequirementV1` | M05/M06/M07 | M08 | REQUIRED DRAFT v1 | Idempotent exact binding |
| `ReviewOutcomeV1`, `AppliedReviewReceiptV1` | M08/M06 | M06/M08 | REQUIRED DRAFT v1 | Owner apply + fence |
| `ProcessingStepStatusV2` | M06 | M01 | REQUIRED DRAFT v2 | V1 giữ nguyên |

No contract is `PUBLISHED` or implemented merely because it is specified. See
[baseline-analysis.md](baseline-analysis.md).

## Domain invariants

### Requirements nguồn D1

- **L2-M06-BR01**: Mỗi field MUST có versioned datatype/source/priority/temporal/verification/
  derivation/conflict policy; no policy means no winner.
- **L2-M06-BR02**: Missing sources remain `MISSING`/`UNKNOWN`; derived values require formula and evidence.
- **L2-M06-BR03**: Compare same meaning/time only; policy controls rank/business-time; not ingestion time.
- **L2-M06-BR04**: Unresolved conflicts create `OPEN` records; never silent overwrite.
- **L2-M06-BR05**: Mention retains type/form/locator/version/confidence/link state; similar name is not `LINKED`.
- **L2-M06-BR06**: Claims retain typed subject/predicate/value/polarity/modality/conditions/time/evidence.
- **L2-M06-BR07**: Relations enforce kinds/direction/cardinality/time; literal is not entity ID.
- **L2-M06-BR08**: Use approved effective policy; DRAFT excluded; retired history requires proof.
- **L2-M06-BR09**: All rule/model output passes strict schema/taxonomy/value/evidence gates.
- **L2-M06-BR10**: Model receives authorized minimal masked context with exact policy/profile.
- **L2-M06-BR11**: Agent uses read-only allowlisted tools, no side effect, full invocation audit.
- **L2-M06-BR12**: Confidence uses versioned processor/evidence/source/consistency formula, not self-score.
- **L2-M06-BR13**: Assessment separates facts/policy/conclusion and is always advisory.
- **L2-M06-BR14**: Changes create immutable successors; history is not modified in place.

### Cross-cutting invariants bổ sung

- **INV-01** exact org/version/checksum roots; retry never resolves `latest`; policy/model/context change needs replay/generation.
- **INV-02** `VALID/MISSING/EXPLICIT_NULL/EMPTY/UNKNOWN/INVALID/REDACTED/CONFLICT` differ; only VALID has value.
- **INV-03** accepted facts require 10000 bp support-role coverage; mere evidence existence is insufficient.
- **INV-04** evidence binds field/source path or source element/citation; Unicode code-point offsets; no fake page/span.
- **INV-05** M05 owns identity; M05 relations become upstream-bound projections, never duplicates.
- **INV-06** context freezes before execution; M06 cannot browse unpinned corpus/sources.
- **INV-07** output ACL is no wider; deny accumulates, sensitivity never decreases, current revoke blocks use.
- **INV-08** `SEMCONF-1=floor((40P+30E+15S+15C)/100)` bp; default `P=7000`, unknown `S=5000`, uncalibrated cap `8999`.
- **INV-09** auto-accept ≥9000 only with coverage=10000, no conflict/hard fail, valid promotion; 7000–8999 review; <7000 reject.
- **INV-10** human review preserves machine score and records exact applied outcome receipt.
- **INV-11** ≤3 calls/agent/generation, ≤6 shared journey, 18000/6000 journey tokens, 4096/1024 per call; all retries count.
- **INV-12** durable checkpoint/effect/fencing/CAS/audit/outbox are authority, not broker/process memory.
- **INV-13** M06 accepted, intermediate committed and final published are distinct; M08 is final authority.
- **INV-14** breaking wire changes require new version; V1 shape/semantics remain intact.

## State transitions

| Aggregate | From | Guard/trigger | To | Durable effect |
| --- | --- | --- | --- | --- |
| Session | NEW | Exact bundle/profile/policy/fence | RUNNING | effect/checkpoint identity |
| Candidate | EXTRACTED | Strict schema | SCHEMA_VALID | validation result |
| Candidate | SCHEMA_VALID | Evidence/support | EVIDENCE_VALID | evidence root/coverage |
| Candidate | EVIDENCE_VALID | ≥9000 + promotion + no hard fail | ACCEPTED | immutable disposition |
| Candidate | EVIDENCE_VALID | 7000–8999/mandatory uncertainty | REVIEW_REQUIRED | review outbox |
| Candidate | predecision | Hard failure or <7000 | REJECTED | reasons/audit retained |
| Conflict | OPEN | Policy/review/defer guard | RESOLVED_BY_POLICY / RESOLVED_BY_REVIEW / DEFERRED | exact refs/receipt |
| Reviewable | REVIEW_REQUIRED | Exact M08 outcome/fence/idempotency | successor/rejection/rework | owner effect |
| Session | RUNNING | All units terminal and roots/counts exact | SEALED | batch/outbox |
| Invocation | RESERVED/RUNNING | dispatch/response/failure/unknown | RUNNING/RESPONDED/FAILED/UNCERTAIN | budget/request/response refs |

Forbidden: in-place resurrection/modification, stale outcome mutation, retry input/profile changes,
late-cancel successor, budget reset, policy/model change disguised as rework.

## Use cases and ports

- Use cases: `ConsumeSemanticStep`, `ResolveInput`, `ExtractNextUnit`, `ValidateCandidates`,
  `ResolveConflicts`, `ComputeAssessment`, `SealBatch`, `RecoverSession`, `ApplySemanticReviewOutcome`.
- Ports: exact normalization/entity readers, evidence resolver, policy/context registry, model runner,
  artifact staging, review intake/outcome, persistence, clock/ID, audit/outbox.
- Workers call application only; no private repositories or direct source reads.

## Data ownership

M06 writes semantic sessions/work units/artifacts/conflicts, M06 policy/schema assignments,
invocation metadata, checkpoints, inbox and outbox. Payload/excerpts use protected encrypted refs.
M06 never writes M01/M03/M04/M05/M07/M08/Layer 3 state. Review/published/audit references pin retention.

## Security and failure model

- Check tenant/org/root/access/current revoke at reader/model/review boundaries.
- Untrusted source text cannot extend tools; only evidence/pinned-policy read, no URL/SQL/shell/write/action.
- Adapter resolves secrets; none enter DTO/event/log/error; PII is minimized/masked before external model.
- Retry only bounded network/429/5xx; schema/taxonomy/evidence/ACL/integrity failures do not retry.
- Same idempotency key with different payload conflicts; committed effects are reused after crash.
- Unknown provider effect becomes `UNCERTAIN_PROVIDER_EFFECT`, reconciles same key and consumes budget conservatively.
- Audit stores refs/hashes/usage/codes, never chain-of-thought or raw restricted context.

## Non-functional requirements and success criteria

All `L2-NFR-01..24` are classified in [traceability.md](traceability.md). M06 requires:

- 100% final-published semantic artifacts have resolvable evidence and full source→checkpoint→profile lineage; orphan=0.
- Duplicate semantic effects=0; committed RPO=0; resume≤5 minutes.
- Deterministic replay hash match=100%; model non-determinism is recorded and measured.
- Zero secret/body/unmasked restricted PII in event/status/log/error; negative authorization=100% pass.
- Compatibility/architecture gates pass; V1 and module boundaries remain intact.
- Report p50/p95 latency, throughput, peak RSS, tokens/cost, review rate/provider errors; do not apply ingestion throughput to LLM.
- Compare three modes on same frozen corpus/split/context/taxonomy/rules/generator; separate automatic from human-assisted quality.
- Report precision/recall/F1, evidence coverage/exactness, unsupported claims, invalid citations,
  modality/condition/temporal accuracy, review/correction/rework and cost.
- Calibration promotion requires ≥50 labeled accepted items/segment, lower 95% Wilson precision bound≥0.90,
  zero hard grounding violations and no blocking holdout regression; otherwise `REVIEW_ONLY`.

Dataset goals 120 documents/200 records and 60/20/20 split are targets, not achieved evidence.
Missing real profile/credential is `BLOCKED_CONFIGURATION`.

## Acceptance checkpoints

1. **Contract**: strict proposed schemas/examples; unsupported fields/major rejected; V1 fixtures pass;
   M04→M06, M05→M06, M06→M07/M08, M08→M06 mappings are explicit.
2. **Domain/application**: `T06-01..T06-14` pass on versioned fixtures; rule-only independent; hard
   evidence/ACL/taxonomy failures cannot be rescued by score.
3. **Adapter/surface**: pinned real adapter/capability, safety, recovery and readers verified; fake
   marked `TEST_FAKE` and cannot prove real quality.
4. **Verification**: unit/contract/architecture/security/recovery and frozen three-mode experiment
   produce evidence bundle with commit, roots, commands, environment and reports.

These are future gates; this SPECIFY turn runs none and promotes no checkpoint.

## Dependencies, assumptions and deferred work

### Blocking dependencies

- M04 V2 exact reader/evidence resolver/durable locator.
- M05 V2 members/relations/review requirements/exact lookup/owner apply receipt.
- M01 V2 role-based inputs, conditional M04/M05 dependency, generation/fence/status.
- M08 early ReviewIntake and outcome/apply/wait-set handshake.
- M07 exclusion of non-accepted semantic candidates from `SEMANTIC_TEXT`.

### Assumptions and configuration prerequisites

- MongoDB documents and Google Drive PDF text-layer/DOCX/TXT already pass public M02/M03→M04.
- Model/tokenizer ID/digest, endpoint/secret refs, schema assignment, policy roots and calibration
  receipt are operator configuration; missing values fail closed.
- `RULE_ONLY` needs no model credential but needs exact schema/taxonomy/field/evidence policies.
- PostgreSQL operational storage remains; no PostgreSQL business source reader is added.

### Explicitly deferred

- OCR/image/Google native Docs and connectors outside MVP.
- Graph/vector index, search/retrieval/RAG/chatbot and Layer 4 evaluation.
- Production model/provider matrix, full load/chaos/SLO and real Layer 3 service.

## Clarifications

No `[NEEDS CLARIFICATION]` remains. Missing operational configuration is a fail-closed prerequisite,
not a business decision to guess.

