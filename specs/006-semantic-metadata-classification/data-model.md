# Data Model — F005 Semantic Metadata Classification

**Owner**: `data_platform.layer1` (module L1-M07)

**Operational schema**: `layer1_catalog`

**Migration namespace**: `public.alembic_version_layer1`, new head
`f005_0005_semantic_classification`, revises `f004_0004_documentation_context`

**External systems**: LLM chỉ qua port; glossary là snapshot file; ContextPackage thuộc M06.
F005 không tạo DataAsset, DocumentChunk, hay OperationRun engine mới.

## 1. Aggregate Overview

```text
Existing (consume):
  DataAsset + MetadataVersion          # F001–F003
  SchemaField / Constraint / Profile / masked Sample
  ContextPackage + EvidenceReference   # F004
  OperationRun                         # shared
  Verified annotation (if any)         # immutable input; F006 later

M07 (own):
  ClassificationPolicy
  GlossarySnapshot (read model of file)
  ClassificationRun ── RuleSignal[]
                    ── GlossaryCandidate[]
                    ── SemanticClaim[] ── EvidenceLink[]
                    ── ConflictReport[]
                    ── SafetyDecision?
                    ── ClassificationRoute
                    ── AnnotationProposal
```

## 2. Shared OperationRun Extension

| Field | F005 rule |
| --- | --- |
| `operation_type` | Thêm `classify_asset` (không xuất hiện trên v1–v4) |
| `source_id` | Source sở hữu target asset |
| `request_fingerprint` | Hash tenant, asset id/version, mode, input fingerprint, policy version |
| `scope_version` | Null |

Ánh xạ kết quả:

| Classification stage/outcome | OperationRun.state |
| --- | --- |
| queued / rules / glossary / context / llm / validating | `queued` → `starting` → `running` |
| succeeded with route candidate/review | `succeeded` |
| deterministic kept, LLM invalid/unavailable | `partial_success` |
| safety `BLOCKED` or `NEEDS_MORE_CONTEXT` (completed) | `succeeded` (outcome trên ClassificationRun) |
| unexpected error | `failed` |
| cancel / timeout | `cancelled` / `timed_out` — không proposal hợp lệ |

## 3. ClassificationPolicy

Versioned immutable JSON `classification-policy-f005-v1`.

```text
policy_version
rule_version = rules-f005-v1
glossary_snapshot_version
prompt_template_version = prompt-classify-f005.v1
output_schema_version = classification-output-f005.v1
confidence_weights = 0.30 / 0.25 / 0.25 / 0.20
no_evidence_cap = 0.49
provisional_min = 0.85
review_min = 0.60
fuzzy_threshold = 0.88
llm_enabled = false | true
cloud_llm_allowed = false | true
max_llm_repair = 1
max_expanded_retrieval = 1
restricted_blocks_provisional = true
```

## 4. ClassificationMode

`RULE_ONLY` | `RULE_GLOSSARY` | `RULE_GLOSSARY_CONTEXT` | `FULL`

Run MUST persist requested mode, effective mode, and `degraded_execution` boolean.

## 5. ClassificationRun

Một run thuộc đúng một `(tenant_id, asset_id, asset_version)`.

| Field | Rule |
| --- | --- |
| `id` | UUID, equal or 1:1 with OperationRun id |
| `tenant_id` | Must match principal |
| `asset_id`, `asset_version` | Resolved; never “latest” without storing number |
| `mode`, `effective_mode`, `degraded_execution` | See §4 |
| `stage` | See spec state list |
| `input_fingerprint` | sha256 over ComponentVersionSet + input refs |
| `policy_version`, `rule_version`, `glossary_version` | Pinned |
| `context_package_id`, `context_fingerprint` | Null if unused |
| `prompt_template_version`, `llm_provider_profile`, `llm_model_version` | Null if LLM not run |
| `expanded_retrieval_id` | At most one |
| `idempotency_key` | Unique with tenant+fingerprint for active runs |
| `initiated_by` | Principal |
| `error_code` | Nullable catalog code |

**InputFingerprint** MUST include: asset id/version, schema fingerprint, profile/sample
fingerprint, glossary version, context package id/fingerprint, rule version, policy version,
prompt template, output schema, provider/model when LLM ran, mode.

Logical uniqueness for **active** runs: `(tenant_id, asset_version, mode, input_fingerprint,
idempotency_key)`. Concurrent same key → same effective run.

Reclassify (any fingerprint component change) → new run; old proposal remains, may mark
`STALE` pointer only — F005 MUST NOT rewrite claim rows of old run.

## 6. RuleSignal

| Field | Rule |
| --- | --- |
| `signal_id` | UUID |
| `run_id`, `rule_id`, `rule_version` | Required |
| `claim_type` | domain, concept, entity, description, purpose, sensitivity, pii |
| `target_level` | `ASSET` \| `FIELD` |
| `target_field_path` | Required if FIELD |
| `proposed_value` | String/enum |
| `score` | [0,1] |
| `evidence_ref` | Observed fact id or field/pattern id — not a fake citation |
| `explanation` | Short, no secret |
| `created_at` | Aware datetime |

Deterministic: same inputs → same signals (stable sort by rule_id + target).

## 7. GlossarySnapshot / GlossaryCandidate / GlossaryTerm

Snapshot file is source of truth. Optional DB copy for join/query.

**Term**: `term_id`, `term_name`, `term_version`, `kind` (DOMAIN \| CONCEPT \| ENTITY \|
SENSITIVITY \| PII_CATEGORY), `parent_term_id`, `domain_term_id`, `synonyms[]`,
`abbreviations[]`, `aliases[]`, `compatible_asset_types[]`, `active`.

**Candidate**: term_id/name/version, match_method (`EXACT` \| `NORMALIZED` \| `SYNONYM` \|
`ABBREVIATION` \| `ALIAS` \| `FUZZY`), match_score, signals[], snapshot_version,
constraint_status (`ACCEPTED` \| `REJECTED` \| `CONFLICT`).

Unmapped text MAY store `unmapped_text` + error `UNMAPPED_TERM`. MUST NOT insert Term.

## 8. SemanticClaim

| Field | Rule |
| --- | --- |
| `claim_id`, `run_id`, `tenant_id` | Required |
| `asset_id` / `asset_version` | Same as run |
| `target_level`, `target_field_path` | Asset or field |
| `claim_type` | Closed enum |
| `proposed_value` | Required |
| `term_id` / `term_version` | Required for closed-taxonomy claims that are mapped |
| `method` | `RULE` \| `GLOSSARY` \| `DOCUMENT_CONTEXT` \| `LLM` \| `ENSEMBLE` \| `NON_LLM` |
| `confidence` | [0,1] after caps |
| `confidence_breakdown` | rule, glossary, document, llm_self, cap_applied |
| `conflict_severity` | NONE \| LOW \| MEDIUM \| HIGH |
| `verification_status` | `UNVERIFIED` \| `PROPOSED` \| `BLOCKED` only |
| `explanation` | Short |
| `input_fingerprint` | Copied from run |
| `created_at` | Aware |

`verification_status` MUST NOT be `VERIFIED`. `method=LLM` only if LLM stage succeeded for
that claim.

## 9. EvidenceLink

`(claim_id, evidence_id, evidence_kind, support_note)`

`evidence_kind`: `RULE_SIGNAL` \| `GLOSSARY_TERM` \| `CONTEXT_CHUNK` \| `PROFILE_FACT` \|
`VERIFIED_ANNOTATION`.

Một evidence MAY link nhiều claims. Proposal MUST NOT attach a shared bag without links.

## 10. AnnotationProposal

One per successful/partial/blocked completed run (not cancelled/failed/timed_out).

| Field | Rule |
| --- | --- |
| `proposal_id`, `run_id` | 1:1 with completed run that may emit output |
| `state` | `PROPOSED` \| `BLOCKED` only in F005 |
| `summary_confidence` | Display/routing aid; MUST NOT hide weak claims |
| `claim_ids[]` | All claims of the run |
| `route` | ClassificationRoute |
| `schema_version` | `5.0` |

MUST NOT `VERIFIED`, `PROVISIONAL_PUBLISHED`, or catalog publish flags.

## 11. ConflictReport

| Field | Rule |
| --- | --- |
| `conflict_id`, `run_id` | Required |
| `left_ref`, `right_ref` | Claim or signal or verified annotation ids |
| `left_value`, `right_value` | Recorded |
| `severity` | NONE not stored; LOW \| MEDIUM \| HIGH |
| `reason` | Enum + text |
| `suggested_route` | Usually `PENDING_REVIEW` or `BLOCKED` |

Verified vs new proposal: keep verified row untouched; store new claim; HIGH.

## 12. SafetyDecision

Created when secret/credential-like, unmasked restricted sample, or required detector
failure.

| Field | Rule |
| --- | --- |
| `decision` | `ALLOW_LLM` \| `REDACT_AND_CONTINUE` \| `NON_LLM_ONLY` \| `BLOCKED` |
| `detector` | `rules-f005-v1` |
| `reason_code` | `SECRET_DETECTED` \| `UNMASKED_RESTRICTED` \| `DETECTOR_UNAVAILABLE` \| … |
| `cloud_llm_called` | MUST be false when BLOCKED/secret |

## 13. ClassificationRoute

`PROVISIONAL_CANDIDATE` | `PENDING_REVIEW` | `NEEDS_MORE_CONTEXT` | `BLOCKED`

Optional `REJECTED_PROPOSAL` reserved, not default P1.

Computed after claims+conflicts+safety. Event/outbox MAY emit
`ClassificationCompleted` with run_id + route only (no claims payload).

## 14. ComponentVersionSet

Stored on run: rule, glossary, context package, policy, prompt template, output schema,
llm profile/model, classification mode.

## 15. Validation rules (cross-cutting)

- Tenant on every M07 row; cross-tenant read = not-found.
- Sample/profile stored by **reference/checksum**, never raw restricted values.
- Cancelled/timed_out: `proposal_id` null; late LLM response ignored.
- State transitions validated; no arbitrary enum set.
- Description/purpose claims MUST list evidence ids or take 0.49 cap.

## 16. State machines

```text
ClassificationRun.stage:
  QUEUED → RULES_RUNNING → GLOSSARY_RUNNING → CONTEXT_READY
        → LLM_RUNNING? → VALIDATING → SUCCEEDED | PARTIAL_SUCCESS
        | NEEDS_MORE_CONTEXT | BLOCKED | FAILED
  any active → CANCEL_REQUESTED → CANCELLED
  running + shared deadline → TIMED_OUT

Glossary_RUNNING skipped if RULE_ONLY.
LLM_RUNNING skipped if mode forbids or gate blocks (degraded).
```

## 17. Identity map (không phải table class list cho spec, nhưng plan cần)

Logical unique keys only. Physical table names belong in migration during implement, not
as a public contract.
