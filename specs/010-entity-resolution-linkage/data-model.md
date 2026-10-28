# Data Model — L2-M05 Entity Resolution & Record Linkage

## Canonical identity and score rules

All semantic identities use domain-separated SHA-256 over `L2-M05-CANONICAL-JSON-V1`. JSON objects
sort keys; ordered business sequences remain ordered; sets sort by canonical identity; timestamps
are UTC with explicit precision; floats are forbidden. Scores/weights/thresholds are integer basis
points `0..10000` and signed contributions use integer arithmetic with registered half-even rounding.

| Identity | Canonical material |
| --- | --- |
| `input_binding_digest` | organization + M04 artifact/version/root + source/policy/completeness bindings |
| `policy_binding_digest` | blocking/feature/conflict/threshold/survivorship IDs, versions, checksums and bounds |
| `work_manifest_root` | input + policy + review root + ordered member versions + affected-block root |
| `member_version_id` | organization + M04 output/element/version/checksum + entity type |
| `candidate_id/version` | canonical members/direction + kind + block/policy/member versions |
| `feature_vector_checksum` | ordered typed feature values/availability/evidence/contributions |
| `decision_id/checksum` | candidate version + features + conflicts + thresholds + exact review binding |
| `entity_creation_key` | organization + genesis member or explicit transition receipt |
| `snapshot_id/checksum` | entity ID + version + ordered active membership/attributes/relations + predecessor |
| `transition_id` | kind + source heads + ordered membership delta + review/decision binding |
| `evaluation_checksum` | gold/calibration/held-out roots + policy + exact metric counts/denominators |
| `batch_root` | decision/snapshot/relation/transition/evaluation roots + terminal checkpoint chain |

## Public values

### EntityResolutionInputBindingV1

Exact M01 command/run/step/fence plus owner-resolved M04 batch reference, root checksum, output kind,
normalization policy roots and terminal checkpoint. Only complete terminal batches are valid.

### EntityType and relation compatibility

Closed types: `CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`, `DOCUMENT_MENTION`. `SAME_AS` is same-type
only. Cross-type relations are directional: customer-order, customer-ticket, order-ticket and
mention-to-target. Policy mentions remain a typed mention relation, not a business entity merge.

### EntityMemberVersionV1

Organization; member/version ID; entity type; exact M04 output and optional document element/
citation identity; evidence/lineage roots; source binding; effective validity; predecessor member;
member checksum. Values remain referenced, not copied into operational metadata.

### EntityCandidateV1

Candidate ID/version/kind/direction; ordered member versions; admitting block IDs/versions;
pre-filter type/source/temporal results; bounded rank; policy/work roots; predecessor candidate;
candidate checksum. Candidate states: `GENERATED → FEATURED → DECIDED`, with `TRUNCATED`,
`QUARANTINED` and `SUPERSEDED` terminal for that version.

### CandidateFeatureVectorV1

Feature profile/version; ordered features; each feature has closed availability, typed basis-point or
categorical value, weight, signed contribution, supporting/opposing M04 evidence references and
algorithm version. Vector also stores fixed denominator, rounding rule, pre-conflict score and root.

### ConflictAssessmentV1

Ordered conflict results with severity `FATAL|REVIEWABLE|NONE`, reason code, policy rule/version and
supporting/opposing evidence. Fatal conflicts force `NO_LINK`; reviewable conflicts cap at review.

### EntityLinkDecisionV1

Closed decision `AUTO_LINK|NEEDS_REVIEW|NO_LINK`; candidate/vector/conflict roots; pre-conflict
score; auto/review thresholds; minimum-evidence outcome; exact review binding when present; final
reason codes; evidence/explanation root; predecessor/supersession and checksum.

### EntityReviewRequirementV1

Reference-only request owned by M05: exact candidate/member/vector/conflict/threshold roots,
decision proposal, safe reason codes and expiry/supersession. It contains no PII body. M08 later owns
the reviewed outcome; M05 accepts it only through a capability-gated public port.

## Canonical entities

### CanonicalEntitySnapshotV1

Stable opaque entity ID; immutable snapshot ID/version; entity type; active member versions;
canonical attribute references; effective validity; relation refs; policy/input/work roots;
predecessor; transition; completeness; checksum. Replaying an identical semantic root is a no-op.

### EntityMembershipV1

Entity/snapshot and exact member version; membership decision; effective `valid_from/valid_to`;
system `recorded_at/superseded_at`; active/superseded status. System time is audit metadata and is
excluded from semantic identity. One member version has at most one compatible active SAME_AS home.

### CanonicalAttributeV1

Canonical path/type/state; selected M04 evidence reference; all contributor/alternative refs;
source-trust rank; effective validity; survivorship rule/version/reason; attribute checksum. No
invented or blended value unless a registered derived rule explicitly authorizes it.

### EntityRelationV1

Direction, relation type, source/target entity snapshot or document mention, evidence decisions,
validity, state, predecessor/supersession and checksum. Relation compatibility is closed by policy.

### EntityTransitionV1

`ADD_MEMBER|REMOVE_MEMBER|MERGE|SPLIT|CORRECTION` with states
`PROPOSED → APPROVED|REJECTED`, `APPROVED → APPLYING → APPLIED`. It records source heads, deterministic
anchor, membership delta, initiating decision/review, successor heads and conservation checksum.
Applied/rejected are immutable; stale proposals are superseded.

## Gold and evaluation model

### GoldFixtureVersion

Immutable fixture/version/checksum; population/filter; cluster labels; explicit pair-label universe;
source/entity/time segments; label provenance; calibration or held-out role; sampling/weight rules.
No entity cluster may appear in both calibration and held-out fixtures.

### EntityResolutionEvaluationV1

Fixture/policy/algorithm roots; candidate recall counts; TP/FP/TN/FN; `NEEDS_REVIEW` positive count;
metric numerator/denominator pairs; precision/recall/F1; pairwise and cluster false-merge/split;
confidence algorithm/version; sample sufficiency; per-segment gate result; selected thresholds;
promotion state and deterministic checksum. Exact counts are authoritative over rounded display.

## Persisted metadata

| M05-owned table | Safe fields and invariant |
| --- | --- |
| `m05_command_inbox` | tenant+command digest/effect/session/delivery count |
| `m05_sessions` | tenant effect/input/policy/review/work roots, state, fence/revision/deadline/head checkpoint |
| `m05_policy_versions` | immutable policy metadata/checksums/bounds/activation; no sensitive rules body |
| `m05_input_receipts` | exact M04 typed reference/root/counts/terminal verification |
| `m05_work_manifests` | frozen roots/counts/content ref/checksum and predecessor |
| `m05_member_versions` | M04/citation/source refs, type, validity, predecessor and checksum |
| `m05_block_index` | organization-scoped keyed digest, key version, member ID; no plaintext |
| `m05_candidates` | members, blocks, rank/state/policy/predecessor/checksum |
| `m05_feature_vectors` | safe availability/scores/contributions and sealed content ref |
| `m05_conflicts` | severity/code/rule/evidence refs; no values |
| `m05_decisions` | zone/score/thresholds/roots/review ref/predecessor/checksum |
| `m05_review_requirements` | exact binding, state, safe reasons and outbox ref |
| `m05_entities` | stable entity ID/type/creation receipt/current head revision |
| `m05_snapshots` | immutable version/roots/counts/content ref/predecessor/transition |
| `m05_memberships` | entity/snapshot/member/decision/validity/status |
| `m05_relations` | typed endpoints/validity/decision/evidence/supersession |
| `m05_transitions` | kind/state/source/successor roots/delta/review/conservation checksum |
| `m05_evaluations` | fixture/policy roots, exact counts/metric refs/gates/checksum |
| `m05_checkpoints` | immutable typed position/predecessor/work roots/last receipt |
| `m05_batch_receipts` | terminal complete roots/counts/checkpoint/public reference |
| `m05_status_outbox` | body-free M01 status claim/attempt/ack state |
| `m05_content_staging` | class/key/checksum/size/reference/cleanup eligibility only |

## Session, checkpoint and commit model

```text
RECEIVED -> RESOLVING_INPUT -> FREEZING_WORK -> GENERATING_CANDIDATES -> SCORING
SCORING -> APPLYING_DECISIONS | REVIEW_REQUIRED | QUARANTINED | FAILED
APPLYING_DECISIONS -> SEALING | REVIEW_REQUIRED | RETRY_WAIT | QUARANTINED | FAILED
SEALING -> SUCCEEDED | RETRY_WAIT | FAILED
RETRY_WAIT -> RESOLVING_INPUT | GENERATING_CANDIDATES | SCORING | APPLYING_DECISIONS | SEALING
SUCCEEDED | FAILED | QUARANTINED -> terminal
```

Checkpoint kinds:

- `WORK_MANIFEST`: frozen input/policy/review/member/impact roots.
- `CANDIDATE`: next member/block/candidate ordinal and last durable candidate receipt.
- `DECISION`: next decision ordinal and last durable decision receipt.
- `TRANSITION`: affected entity head revisions and last applied transition receipt.
- `TERMINAL`: sealed decision/snapshot/relation/transition/evaluation roots.

Candidate and decision receipts may commit incrementally while private. Applying an impact set
atomically writes decisions, successor snapshots, memberships, relations, supersession edges,
impact summary, checkpoint and status/outbox. Affected entity heads use fence/revision compare-and-
swap in canonical entity-ID order. A stale head recomputes; it never blindly reapplies. Public reads
require the terminal root.

## Merge/split invariants and rollback

- Established-cluster merge and all splits require review in MVP.
- Deterministic anchor: registered trusted anchor member, earliest semantic creation receipt, then
  canonical member ID. Merge continuation keeps anchor entity ID; split anchor component keeps it.
- Validate cluster-wide hard conflicts, acyclic supersession, exactly one active head/entity, no
  duplicate active membership, compatible types and membership conservation before apply.
- Impact overflow quarantines before mutation; candidate truncation cannot silently produce a
  cluster transition.
- `l2m05_0001_entity_resolution` follows `l2m04_0001`, creates only `m05_*`, and supports empty,
  prior-head and repeated forward upgrade verification.
- Rollback disables new work and corrects forward. No destructive downgrade, history deletion,
  entity-head reset, review rebinding or evidence detachment is allowed.
