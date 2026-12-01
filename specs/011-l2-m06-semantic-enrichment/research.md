<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Mô hình hiện thực là Gemini chế độ `SINGLE_AGENT` tùy chọn; không có critic/đa tác tử.
> - Chạy cho cả bản ghi và tài liệu, một bước cho mỗi tài sản, mở thủ công.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Phase 0 Research — L2-M06 Semantic Enrichment & Relation Extraction

All specification questions are resolved. Credentials, model/profile pins, schema assignments and
calibration receipts are fail-closed runtime prerequisites, not values to guess during planning.

## R01 — Contract representation

**Decision**: Use JSON Schema 2020-12 for boundary drafts and frozen Pydantic V2 contracts with
`extra="forbid"` in each owner's `public/vN` package.

**Rationale**: This matches the repository's strict contract pattern and lets contract fields, enums,
limits and unknown-field rejection be checked before implementation.

**Alternatives considered**: OpenAPI was rejected because these are mostly message/reader DTOs.
Protobuf was rejected because it adds a second serialization toolchain.

## R02 — Compatibility and owner bridges

**Decision**: Add M01/M04/M05 V2 contracts and M08 V1 review contracts under their owners; preserve
V1 shapes and semantics. M06 imports only public packages.

**Rationale**: Current V1 commands lack generation/wait/fence, M04 resolution is consumer-narrow and
M05 pages lack exact members/review data.

**Alternatives considered**: Private DTO copies, direct SQL/repository access and mutating V1 were
rejected as boundary or compatibility violations.

## R03 — Semantic artifact storage

**Decision**: Store immutable artifact versions in one typed `m06_semantic_artifacts` ledger with
separate evidence bindings and logical heads. Protected values, excerpts and model bodies live only
behind encrypted object references.

**Rationale**: A common ledger gives all artifact kinds one identity, supersession, evidence and
disposition model while keeping restricted payloads out of queryable PostgreSQL fields.

**Alternatives considered**: One table per artifact kind duplicates lifecycle logic. A JSONB payload
table weakens typed constraints. In-place rows destroy history.

## R04 — Determinism and canonicalization

**Decision**: Use `L2-SEMANTIC-CANONICAL-V1`: sorted-key compact UTF-8 JSON, ordered arrays,
set-like collections sorted by stable ID, decimal strings, UTC `Z`, no NaN/Infinity, and
domain-separated SHA-256. Hash material excludes its checksum and operational timestamps.

**Rationale**: This provides retry/replay stability without changing M04/M05 hashes.

**Alternatives considered**: Database serialization, insertion order and private imports of upstream
canonicalizers were rejected as unstable or coupled.

## R05 — Evidence resolution

**Decision**: Resolve batches of at most 100 exact, tenant-authorized slices against sealed M04/M05
roots. Record evidence binds field/source path; document evidence binds an existing source element or
citation using Unicode code-point offsets. If finer mapping is unavailable, cite the whole element.

**Rationale**: Accepted support must be reproducible and cannot resolve `latest`.

**Alternatives considered**: Direct Layer 1/source reads, guessed pages and reconstructed raw byte
spans were rejected because parsing and source access are not M06 responsibilities.

## R06 — Rule and model execution

**Decision**: Share one strict candidate-validation pipeline across `RULE_ONLY`, `SINGLE_AGENT`
and `MULTI_AGENT_BOUNDED`. Put model calls behind `ModelRunnerPort`; use an explicit bounded state
machine initially, not LangGraph.

**Rationale**: Schema, taxonomy, evidence, ACL and conflict gates remain authoritative in every mode,
and M01 remains the workflow orchestrator.

**Alternatives considered**: Provider types in domain and agent-framework orchestration were rejected.
LangGraph remains optional behind the same port if later complexity justifies it.

## R07 — Network dependency

**Decision**: Promote pinned `httpx==0.28.1` from dev to runtime only when the real HTTP model
adapter lands; do not add a provider-specific SDK initially.

**Rationale**: HTTPX provides explicit timeouts and testable transports while keeping provider DTOs
in infrastructure. Deferral avoids an unused dependency during deterministic core delivery.

**Alternatives considered**: Standard-library HTTP has weaker async/test ergonomics. A provider SDK
would prematurely select a paid provider.

## R08 — Transaction, idempotency and recovery

**Decision**: Use unique inbox `(organization_id, command_id)`, unique effect
`(organization_id, effect_key)`, short UoW transactions for metadata/checkpoint/outbox, external
calls outside transactions, durable budget reservation, same-key reconciliation and fence/CAS.

**Rationale**: This matches existing Layer 2 recovery patterns and provides committed RPO 0 without
holding locks across provider calls.

**Alternatives considered**: Broker deduplication, process memory and long transactions are not
durable authorities across crash/retry.

## R09 — Confidence and review

**Decision**: Compute `SEMCONF-1` in domain, apply hard-failure precedence and the uncalibrated 8999
cap, then append immutable successors for exact M08 outcomes while preserving machine score.

**Rationale**: This separates model self-score, calibrated machine decision and human acceptance.

**Alternatives considered**: In-place edits and model probability as final confidence were rejected
because they destroy audit history or bypass grounding.

## R10 — Migration and rollback

**Decision**: Add one roll-forward M06 revision after `l2w4_0001`, with `m06_` tables in existing
`layer2_processing`. Recover through a corrective forward revision and disabling M06 composition.

**Rationale**: This preserves the current additive lineage and durable audit/review history.

**Alternatives considered**: A new schema/base and destructive downgrade were rejected.

## R11 — Verification and evaluation

**Decision**: Prove `T06-01..T06-14` deterministically first, then compare all modes on one frozen
60/20/20 corpus and identical pins. Promotion requires at least 50 labeled accepted items per segment,
lower 95% Wilson precision bound at least 0.90, zero hard grounding violations and no blocking
holdout regression.

**Rationale**: This separates correctness, calibration and provider quality.

**Alternatives considered**: A blended score, mutable corpus and fake-adapter quality claims are not
reproducible or comparable.

## Resolution status

- `NEEDS CLARIFICATION`: none.
- Blocking owner deltas: M01 V2, M04 V2, M05 V2 and M08 review boundary.
- Blocking model configuration: pinned profile, secret reference, endpoint/model/tokenizer digests,
  cost ceiling, schema assignment and calibration receipt.
- Independent path: `RULE_ONLY` proceeds with exact schema/taxonomy/field/evidence policies.

