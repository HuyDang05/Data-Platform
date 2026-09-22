# Data Model — F006 HITL Review & Metadata Enrichment

**Owner**: `data_platform.layer1` (module L1-M08)

**Operational schema**: `layer1_catalog`

**Migration namespace**: `public.alembic_version_layer1`, new head
`f006_0006_hitl_review`, revises `f005_0005_semantic_classification`

**External systems**: F005 proposal/claims read-only; F004 evidence read + ACL; F007
consume outbox/publish-eligibility. F006 không ghi OpenMetadata, không sửa
AnnotationProposal rows.

## 1. Aggregate Overview

```text
Existing (consume, no rewrite of proposal rows):
  DataAsset + MetadataVersion
  AnnotationProposal + SemanticClaim + ConflictReport + SafetyDecision + Route
  ClassificationRun + input fingerprints
  ContextPackage + EvidenceReference (ACL filtered)
  OperationRun (classify only; không thêm operation type)
  Layer1Audit

M08 (own):
  ReviewPolicy (file snapshot)
  ReviewerDirectory (file snapshot → assignment rows seed)
  ReviewTask ── ReviewAssignment[] (history)
            ── ReviewVote[] / ReviewDecision
            ── FieldCorrection[]
            ── ReverificationLink?
  VerifiedAnnotation (versioned; current pointer per target)
  ReviewOutboxEvent
  PublishEligibility
  FeedbackRecord (P2; schema reserved, writer optional P1 after decide)
```

## 2. ReviewPolicy

Versioned immutable JSON `review-policy-f006-v1`.

```text
policy_version
first_time_verification = true
standard_required_approval_count = 1
restricted_required_approval_count = 1   # P1 demo; field exists for P2 = 2
default_sla_hours = 48
due_soon_hours = 4
unmapped_domain_queue = GOVERNANCE_DEFAULT
no_auto_approve = true                   # invariant, not configurable to false in P1
```

Priority mapping (domain, not user-editable on task create):

| Trigger | Primary type | Priority |
| --- | --- | --- |
| PENDING_REVIEW / first-time / medium confidence | SEMANTIC_REVIEW | NORMAL |
| HIGH conflict | CONFLICT_REVIEW | HIGH |
| Restricted / secret / policy | SECURITY_REVIEW or SENSITIVITY_PII_REVIEW | CRITICAL |
| Stale verified | STALE_REVERIFICATION | HIGH |
| F005 NEEDS_MORE_CONTEXT | SEMANTIC_REVIEW | NORMAL |

## 3. ReviewTask

Một active task logic: `(tenant_id, asset_id, asset_version, input_fingerprint,
policy_version, primary_reason_code)`.

| Field | Rule |
| --- | --- |
| `id` | UUID |
| `version` | Integer ≥ 1; ETag; tăng trên claim/reassign/decide/stale |
| `tenant_id` | Must match principal |
| `asset_id`, `asset_version` | Resolved; never latest |
| `proposal_id`, `classification_run_id` | F005 ids |
| `input_fingerprint` | Copy from ClassificationRun |
| `evidence_fingerprint` | Hash of evidence ids+versions on claims |
| `review_type` | Primary enum |
| `reason_codes` | Tuple, non-empty |
| `required_domain` | Null → GOVERNANCE_DEFAULT |
| `required_role` | DATA_STEWARD or SECURITY_REVIEWER |
| `required_approval_count` | ≥ 1; P1 = 1 |
| `priority` | LOW/NORMAL/HIGH/CRITICAL |
| `status` | See §9 |
| `assignment_status` | UNASSIGNED/ASSIGNED/CLAIMED/RELEASED |
| `claimed_by`, `claimed_at` | Null unless CLAIMED |
| `sla_due_at` | created_at + 48h UTC |
| `sla_status` | ON_TIME default P1 (engine P2) |
| `quorum_status` | NOT_REQUIRED when count=1 else PENDING |
| `policy_version` | Pinned |
| `correlation_id`, `causation_id` | From classify run / ingest |
| `idempotency_key` | Unique with tenant for create |
| `created_at` | UTC |

Replay cùng idempotency/fingerprint → cùng task id, không row active thứ hai.

Terminal: `APPROVED`, `APPROVED_WITH_EDITS`, `REJECTED`, `CANCELLED`, `EXPIRED`.
`STALE` không decidable. `MORE_CONTEXT` không terminal. Reassign không đổi status
sang terminal.

## 4. ReviewAssignment (history)

Mỗi claim/release/reassign append row: actor, from/to, reason (required on reassign),
at UTC, task_version_after.

## 5. ReviewVote and ReviewDecision

P1: một `ReviewDecision` = một `ReviewVote` = final khi `required_approval_count=1`.

| Field | Rule |
| --- | --- |
| `id` | UUID |
| `task_id`, `task_version_seen` | Expected version at submit |
| `action` | APPROVE / APPROVE_WITH_EDITS / REJECT / REQUEST_MORE_CONTEXT |
| `reviewer_id` | Actor |
| `reason` | Required except APPROVE |
| `idempotency_key` | Unique (tenant, key) → same decision |
| `quorum_status_after` | SATISFIED on P1 success |
| `publish_eligible` | True only if verified created and not reject-only |
| `occurred_at` | UTC |

REASSIGN không tạo ReviewDecision.

Unique: một **final** decision per task (when count=1). Second different body after
terminal → `REVIEW_ALREADY_DECIDED`. Same idempotency key → return original.

## 6. FieldCorrection

| Field | Rule |
| --- | --- |
| `decision_id`, `claim_id` | Required |
| `field_path` | e.g. `purpose`, `pii.email` |
| `old_value` | Proposed value snapshot |
| `new_value` | Human value |
| `reason` | Required |
| `controlled_ref` | term/domain/owner/retention id if applicable |

Proposal row F005 **không** update. Invalid controlled ref → no correction persisted.

## 7. VerifiedAnnotation

| Field | Rule |
| --- | --- |
| `id`, `version` | Version tăng khi đổi cùng target |
| `tenant_id`, `asset_id`, `asset_version` | Required |
| `target` | ASSET or FIELD + field name |
| `annotation_type` | domain, concept, entity, description, purpose, sensitivity, pii, owner, steward, retention, criticality |
| `verified_value` | Human current |
| `controlled_ref` | Optional |
| `status` | VERIFIED (current) / STALE / superseded by newer version |
| `proposal_id`, `claim_id` | Original AI proposal |
| `decision_id` | Required |
| `evidence_refs` | Snapshot ids |
| `verified_at`, `policy_version` | UTC / pin |
| `effective` | Exactly one effective row per (tenant, asset_version, target, type) |

Reject → **zero** VerifiedAnnotation inserts for rejected claims.

F005 `list_verified_annotations` đọc effective VERIFIED rows.

## 8. ReviewOutboxEvent and PublishEligibility

Outbox: `event_id`, `schema_version` (`6.0`), `event_type`, `payload_ref` (ids only),
`tenant_id`, `correlation_id`, `causation_id`, `occurred_at`, `state`
(`pending`/`published`).

`review.decided` payload includes annotation ids, action, quorum, `publish_eligible`.

`PublishEligibility`: `command_id`, `tenant_id`, `asset_id`, `asset_version`,
`task_id`, `decision_id`, `annotation_ids`, `eligible=true`, `created_at`. Created
only when final approve/approve-with-edits succeeds. Never on reject. F006 MUST NOT
set catalog published flag.

## 9. Status transitions (domain)

```text
                    ingest
                      │
                      ▼
                  PENDING ──────────────────────────────► STALE
                      │ claim                               ▲
                      ▼                                     │
                   CLAIMED ── reassign/release ──► PENDING ─┤
                      │                                     │
         ┌────────────┼────────────┬──────────────┐         │
         ▼            ▼            ▼              ▼         │
     APPROVED  APPROVED_WITH   REJECTED     MORE_CONTEXT ───┘
               _EDITS                         │ new proposal ingest
                                              ▼
                                         new PENDING (linked)
```

Illegal: PENDING → APPROVED without claim if policy requires claim (P1 **requires claim**
before decide). CLAIMED → APPROVE when fingerprints stale → STALE not APPROVED.
Any status → APPROVE by automation: forbidden.

## 10. Validation rules

- Tenant on task/proposal/asset/evidence MUST match actor tenant.
- Decide requires claimed_by == actor (unless admin reassign then new claim).
- Actor must have domain or GOVERNANCE_DEFAULT for unmapped.
- Evidence excerpt omitted when ACL denies; cannot APPROVE claim that policy marks
  evidence-required if excerpt denied.
- Reasons: min 1 char, max 2000; stored as text; untrusted.
- Glossary/owner/retention edits validate against F005 glossary snapshot + seed
  owner/retention lists.
- Audit fact required in same unit of work as decision.

## 11. FeedbackRecord (P2 reserved)

Columns planned: proposal snapshot labels, final value, action, fingerprints,
duration, decision_id. No secret/raw sample. P1 MAY insert a minimal row after
decide without export API.
