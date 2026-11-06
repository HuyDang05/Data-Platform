# Data Model — L2-M06 Semantic Enrichment & Relation Extraction

## Ownership and storage rules

M06 owns only `m06_*` state in PostgreSQL schema `layer2_processing` and its encrypted content
namespace. External module data is retained only as exact public references; no M01/M03/M04/M05/M08
table is joined or written. Every row is organization-scoped. Queryable columns contain identifiers,
roots, checksums, bounded codes, states and timestamps. Values, excerpts, prompts and provider bodies
use an encrypted `payload_ref` plus checksum; secrets and chain-of-thought are never stored.

## Identity vocabulary

- **Logical ID**: stable identity across immutable versions.
- **Artifact ID**: one immutable version; version is positive and monotonic per logical ID.
- **Predecessor ID**: prior version; null only for version 1.
- **Generation**: M01-controlled rework generation; retry does not change it.
- **Effect key**: organization + exact inputs + policies + profile + generation + work unit; excludes
  attempt number and wall-clock time.
- **Root checksum**: domain-separated digest of kind, count and ordered item checksums.

## Owned entities

### SemanticSession — `m06_sessions`

One exact M01 command/generation. Fields: organization/session/run/step/snapshot IDs, generation,
command/effect/fence, mode, input/context/policy/schema roots, optional model-profile digest, state,
resume cursor, revision and UTC timestamps. States: `NEW`, `RUNNING`, `WAITING_REVIEW`,
`SEALED`, `FAILED`, `CANCELLED`.

Unique `(organization_id, run_id, step_id, generation)`; sealed sessions and all input pins are
immutable. Model profile is required except in `RULE_ONLY`.

### SemanticWorkUnit — `m06_work_units`

Bounded ordered subjects, cursor range, effect key, state, attempt count, candidate/artifact/relation
counts, output root, fence, revision and times. States: `PENDING → RUNNING → VALIDATED → COMMITTED`
with explicit `WAITING_REVIEW`, `FAILED_RETRYABLE`, `FAILED_TERMINAL`, `CANCELLED` branches.
Candidate and relation counts are each at most 100; a committed effect is reused.

### SemanticCandidate — `m06_candidates`

Untrusted proposal with artifact kind/schema, subject, semantic key, protected payload ref/checksum,
proposed evidence, generator/profile/invocation refs, validation state and bounded failure codes.
States: `EXTRACTED`, `SCHEMA_VALID`, `EVIDENCE_VALID`, `REJECTED`. Candidate rows never appear
in accepted readers.

### SemanticArtifact — `m06_semantic_artifacts`

Immutable typed ledger for metadata, enrichment value, mention, claim, relationship and assessment.

| Field group | Rules |
| --- | --- |
| Identity | artifact ID, logical ID, version, predecessor; unique logical version |
| Production | session, work unit, generation, exact policy/context/profile roots |
| Type | registered artifact kind, schema name/version, subject kind/ID, semantic key |
| Protected content | encrypted payload ref and checksum |
| Grounding | evidence root and support coverage basis points |
| Decision | confidence, immutable machine score, calibration state, disposition |
| Integrity | canonical artifact checksum; operational time excluded from hash |

Disposition is `ACCEPTED`, `REVIEW_REQUIRED`, `REJECTED` or `SUPERSEDED`. Accepted facts need
10000 bp support, no hard failure, valid promotion and score at least 9000. An uncalibrated decision
score cannot exceed 8999.

### ArtifactHead — `m06_artifact_heads`

CAS projection from logical ID to current artifact ID/version/checksum. This is the only mutable
artifact lookup projection; the ledger is append-only. Unique `(organization_id, logical_id)`.

### EvidenceBinding — `m06_artifact_evidence`

Ordered support role plus exact owner/kind/ID/version/schema/checksum and field/source-path or source
element/citation locator. Optional Unicode code-point offsets satisfy `0 <= start < end`. Root
recomputation must equal the artifact evidence root; fabricated page/raw offsets are invalid.

### ConflictVersion / ConflictHead — `m06_conflicts`, `m06_conflict_heads`

Immutable versions contain semantic key, compared exact refs, interval, reason, policy root, state and
resolution ref. State is `OPEN`, `RESOLVED_BY_POLICY`, `RESOLVED_BY_REVIEW` or `DEFERRED`.
Equal-rank/equal-interval differing values stay open and emit no winner.

### Policy and schema registries

- `m06_policy_registry`: immutable policy version/checksum, lifecycle, effective interval, protected
  document ref.
- `m06_policy_assignments`: organization + semantic scope + event interval to exact policy.
- `m06_schema_registry`: supported semantic schema/taxonomy version/checksum/compatibility.
- `m06_schema_assignments`: exact source/profile scope to schema root.

Only approved event-time policy is eligible. Overlapping approved policies with equal authority yield
`CONFLICTING_POLICY`; draft is excluded and retired history requires assignment proof.

### Invocation and attempt — `m06_invocations`, `m06_invocation_attempts`

Request key, session/work unit/generation/agent role, provider/model/tokenizer/prompt digests,
masked-context and tool roots, reserved/actual token/cost, protected request/response refs/checksums,
timing and terminal code. States: `RESERVED`, `RUNNING`, `RESPONDED`, `FAILED`, `UNCERTAIN`.
At most three attempts share one request key; every attempt consumes journey/run budget.

### Checkpoint — `m06_checkpoints`

Append-only session/work cursor, exact roots/profile, budgets, invocation refs, output roots, fence
and revision. Checkpoint, effect and outbox commit atomically.

### SemanticBatch / BatchPage — `m06_batches`, `m06_batch_pages`

Sealed session/generation, disposition counts by kind, ordered page roots, collection root and all
decision pins. Pages have at most 500 exact artifact refs. Only accepted or exact human-reviewed
accepted successors enter the downstream accepted view.

### ReviewApplication — `m06_review_applications`

Idempotent M08 outcome application with exact target version/checksum, generation/input/fence,
action, result successor/rejection/rework ref and applied-receipt checksum. Unique outcome/effect.
Stale bindings record rejection but create no successor.

### Inbox, Effect and Outbox

- `m06_command_inbox`: unique organization/command ID and payload checksum.
- `m06_effects`: unique organization/effect key and committed result/root/fence.
- `m06_outbox`: immutable M01 status, M08 review-intake and batch notifications with
  refs/checksums only.

## Relationships

```text
SemanticSession 1 ── * SemanticWorkUnit 1 ── * SemanticCandidate
       │                      └──── * SemanticArtifact * ── * EvidenceBinding
       │                                      ├──── 0..1 predecessor
       │                                      ├──── 1 ArtifactHead
       │                                      └──── * ReviewApplication
       ├──── * ModelInvocation 1 ── * InvocationAttempt
       ├──── * Checkpoint
       ├──── 0..1 SemanticBatch 1 ── * BatchPage
       └──── * ConflictVersion ────── 1 ConflictHead
```

External references target public contract identities, never another module's table.

## Transaction boundaries and transitions

1. Inbox claim creates/reuses an effect; exact bundle and pins validate before `RUNNING`.
2. Work reserves durable budget and checkpoint, then calls external systems outside the transaction.
3. Schema, taxonomy, ACL, evidence and integrity gates run before confidence/disposition.
4. Artifact/conflict versions, effect, checkpoint and outbox commit in one short UoW.
5. Session seals only when all units are terminal and page counts/roots recompute exactly.
6. Review locks the logical head with CAS, validates binding and atomically appends successor/receipt,
   or records a non-mutating rejection.

Forbidden: in-place artifact/conflict mutation, retry pin changes, budget reset, rejected-to-accepted
without successor, stale review mutation, and sealing with count/root mismatch.

## Required indexes

- Unique session run/step/generation and effect key, scoped by organization.
- Work recovery by organization/session/state/cursor.
- Artifact logical-version unique, subject/semantic-key/disposition read, and checksum indexes.
- Evidence artifact/ordinal unique index.
- Open conflict organization/session/semantic-key lookup.
- Invocation request-key unique and session/state reconciliation indexes.
- Review outcome/effect unique indexes.
- Pending outbox organization/state/created-at index.

Payload content and unbounded provider text are never indexed.

