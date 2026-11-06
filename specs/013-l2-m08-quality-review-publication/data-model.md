# Data model — L2-M08 Quality Validation & Review Workflow

Mọi entity mang `organization_id`; immutable refs bind exact ID/version/checksum/generation. Đây là
logical model cho PLAN, không khóa SQL type hoặc migration implementation.

## Quality model

### RuleBundle

- `bundle_id`, `version`, `checksum`, `formula_ref`, `rules[]`, `published_at`.
- Immutable sau publish; workflow snapshot giữ exact ref, không resolve latest.
- Rules unique theo `(rule_id,version)`; root canonical theo ordered refs.

### QualityRule

- Identity: `rule_id`, `version`, `checksum`.
- Scope: `target_kinds[]`, `applicability_predicate_ref`, `required_input_roles[]`.
- Policy: `dimension`, `severity`, `blocking`, `waiver_policy`, `score_weight`, `remediation`.
- Execution: allowlisted `implementation_ref/hash`, `expected_evidence_roles[]`.
- Validation: `NEVER` cannot adjudicate; implementation ref never contains executable document code.

### EvaluationSession

- `evaluation_id`, `root_run_id`, `generation`, `target_set_ref/root`, `rule_bundle_ref`,
  `formula_ref`, `as_of_time`, `state`, `fencing_token`, timestamps.
- State: `EVALUATING → COMPLETE | TECHNICAL_ERROR`; exact inputs immutable.
- One active session per exact `(org,run,generation,target_set_root,bundle_root)` semantic key.

### RuleResult

- `result_id`, `evaluation_id`, exact `target_ref`, exact `rule_ref`, `status`.
- Protected `observed_ref`, `expected_ref`, `evidence_refs[]`, `reason_codes[]`, optional `score_bp`,
  `duration_ms`, `evaluated_at`, checksum.
- Append-only. `NOT_APPLICABLE` requires applicability proof; `ERROR` has no successful score.

### RuleAdjudication

- Exact `rule_result_ref`, target/rule, reviewer principal/role/scope, reason, evidence, expiry,
  accepted effect/successor refs and checksum.
- Only for `AUTHORIZED_REVIEW`; append-only and does not mutate machine result.

### QualityReport

- `report_id`, evaluation/generation/target/bundle/formula refs.
- `per_dimension_scores`, `group_scores`, `machine_quality_score_bp`, optional
  `adjudicated_quality_score_bp`, machine confidence summary ref.
- Blocking failures, unresolved requirements, critic findings, outcome/adjudication refs.
- `decision=PASS|REVIEW_REQUIRED|FAIL`, gate reasons, state and checksum.
- Gate reads only `COMPLETE`; report remains immutable after completion.

## Review model

### ReviewRequirementV2

- `requirement_id=H(org,producer,target_version,issue_set_hash,policy_root)`.
- Producer/run/generation, exact target, dependency scope, issue codes/hash, evidence package,
  proposed action, allowed actions, required role, due policy, blocking, input binding hash.
- Redelivery returns existing active task and never resets deadline.

### ReviewTask

- `task_id`, requirement ref, `task_version≥1`, exact target, state, assigned role.
- Claimant/lease fields, `due_at`, evidence package, allowed actions, last decision ref, timestamps.
- State: `OPEN → CLAIMED → APPROVED|EDITED|REJECTED|REWORK_REQUESTED`.
- Side transitions: `CLAIMED → OPEN` on release/lease expiry; open/claimed → `EXPIRED|CANCELLED|STALE`.
- Every mutation increments task version. Terminal decision state does not imply owner effect applied.

### ReviewLease

- `lease_id`, task/version, claimant principal/scope, issued/expires/server time, revision.
- TTL 15 minutes, renew ≤15 minutes and ≤due_at. Valid only for exact claimant/task version.

### ReviewDecision

- `decision_id`, task ID, expected task/target/generation, lease ID, action, reason, note, patch ref,
  evidence refs, requested/received times, server actor attestation, request hash.
- Immutable; uniqueness `(org,decision_id)` and `(org,task_id,accepted_target_version)`.
- Same ID/hash returns stored response; same ID/different hash conflicts.

### OutcomeEffect

- `outcome_id`, decision ref, owner module, exact input/target binding, expected owner revision,
  generation/cancel fence, dispatch attempts, state, receipt/failure refs, next attempt.
- `PENDING → APPLIED | FAILED`; only exact owner receipt permits `APPLIED`.
- Lost response is reconciled by query on the same outcome ID.

### WaitSet

- `wait_set_id/version`, run/generation, dependency scopes.
- Versioned sets: task refs/human blockers, effect refs/owner blockers, quality blockers.
- `OPEN → RESOLVED | CANCELLED`; typed reevaluation readiness is a projection/event, not RESOLVED.

### CriticFinding

- Invocation/generation/target/rule/finding kind, evidence/spans, suggested action, concise explanation,
  validation/discard reason and checksum.
- Structured proposal only; no authority to mutate score/task/manifest.

## Manifest and publication model

### ArtifactManifest

- Identity: `manifest_id`, `logical_manifest_id`, `manifest_version`, org/run/generation.
- Bindings: workflow snapshot/input/policy roots, `manifest_scope_key`, optional parent/replaces ref.
- `artifact_groups[]`, `omissions[]`, quality/review/lineage refs, completeness, checksum, timestamps.
- Lifecycle: `DRAFT → COMMITTING → PUBLISHED`; `COMMITTING → FAILED_COMMIT`; `PUBLISHED →
  SUPERSEDED | REVOKED`.
- Content immutable after DRAFT freeze. `PARTIAL` is completeness, never lifecycle.

### ArtifactGroup

- `group_id`, kind, required, applicability ref, entry-set ref/count/root.
- Kinds: `RAW`, `CURATED`, `ENTITIES`, `SEMANTIC`, `CHUNKS`, `EMBEDDINGS`.
- Required/applicable derived from frozen workflow, not runtime failure.

### ArtifactEntry

- Logical/physical IDs and version, kind/schema/producer, staging catalog ref, plaintext checksum,
  size, profile refs, evidence root, provenance, access policy.
- Duplicate exact identity/checksum dedupes; same identity/different checksum is integrity failure.

### ManifestOmission

- Exact target/group/item, reason/error, quality result, counts/checksums and downstream capability
  impact. Only frozen optional scope may be omitted; dependency closure must remain valid.

### ExternalArtifactBinding

- Exact external durable ref/version/checksum, authorized-read attestation, retention dependency and
  verification result. Used for RAW when copying is unnecessary; never fabricates a receipt.

### PublicationIntent

- `publication_key`, manifest/scope/version/desired checksum, desired entry root/count, expected head,
  lifecycle, attempt/deadline/next-attempt, adapter/environment and error refs.
- Key is immutable and unique; timeout/recovery never mints a replacement key for the same desired set.

### ArtifactReceiptV3 / BatchCommitReceiptV3

- Per-entry receipt: receipt/org/key/manifest/artifact/version, plaintext checksum, size, durable ref,
  `DURABLE`, retention, committed time, adapter and environment kind.
- Batch receipt: desired and actual roots/counts, `PENDING|COMPLETE|FAILED`, manifest binding.
- Exact set equality is required before PUBLISHED.

### ManifestHead

- Primary identity `(organization_id,manifest_scope_key)`, current manifest ref, revision.
- Expected-revision CAS; predecessor superseded only inside successor publication transaction.

### LifecycleCommand

- Command ID/idempotency, manifest/head/version, action `REVOKE`, authorized actor/role, reason,
  incident, expected revision, propagation state and checksum.
- Authoritative revoke writes deny overlay immediately; consumer propagation is separate.

## Operational/support entities

### AuditRecord, InboxRecord, OutboxRecord

- Immutable actor/service/reason/target/version/time/correlation/causation and bounded payload refs.
- Inbox event dedupe is separate from business semantic uniqueness. Audit/outbox commit with the
  business transaction they describe.

### RetentionPin

- Reference, pin kind (`ACTIVE_RUN`, `REVIEW`, `MANIFEST`, `EVIDENCE`, `AUDIT`, `LEGAL_HOLD`), scope,
  validity/owner and release evidence. Cleanup requires reference graph proof and audit/dry-run.

## Relationships and ownership

```text
RuleBundle 1 ── * QualityRule
EvaluationSession 1 ── * RuleResult ── * RuleAdjudication
EvaluationSession 1 ── 1 QualityReport
ReviewRequirement 1 ── 1 active ReviewTask ── 0..1 accepted ReviewDecision
ReviewDecision 1 ── 1 OutcomeEffect ── 0..1 AppliedReviewReceiptV2
WaitSet * ── * ReviewTask / OutcomeEffect / QualityReport blocker refs
ArtifactManifest 1 ── * ArtifactGroup ── * ArtifactEntry
ArtifactManifest 1 ── * ManifestOmission
ArtifactManifest 1 ── 1 PublicationIntent ── * ArtifactReceiptV3
ManifestHead 1 ── 1 current ArtifactManifest
```

M08 writes only these owned aggregates. Producer successors remain in M05/M06/M07; shared
publication writes its V2 catalog and V3 durable bridge state; M01 writes run/generation/counter.

## Transaction boundaries

1. Intake: inbox + requirement/task + wait-set delta + outbox.
2. Decision: decision + task transition + pending effect + outbox.
3. Receipt: validated receipt + effect + wait-set delta + reevaluation outbox.
4. Evaluation: immutable results/report + quality blockers + event.
5. Publication intent/state changes commit separately from external bridge calls.
6. Final publication: recheck generation/head/cancel + receipts + PUBLISHED/head/supersession +
   audit/outbox/completion in one operational DB transaction.

## Persistence constraints

- Namespace/table prefix `m08_`; tenant participates in every FK/uniqueness boundary.
- Required unique keys are those in `planning-constraints.md`; no cascade delete immutable history.
- JSON payloads carry schema version/checksum but do not replace relational authority keys.
- DB clock is authority for lease/due fields; timestamps never enter semantic content hashes unless
  explicitly part of the contract.
