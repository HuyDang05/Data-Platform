# Planning constraints — L2-M06 Semantic Enrichment & Relation Extraction

This file records locked D2/source decisions so PLAN does not invent alternatives. It is not a
plan, task list, executable schema or migration.

## Status legend

- `EXISTING`: observed in baseline.
- `REQUIRED_DELTA`: later work owned by the named module.
- `OPERATOR_CONFIGURATION`: runtime value; missing means fail closed.
- `DEFERRED`: outside current MVP/wave.

## Boundaries and package

| Decision | Status | Constraint |
| --- | --- | --- |
| Package | EXISTING skeleton | `semantic_enrichment/{domain,application,ports,public,infrastructure}`; no alias package |
| Ownership | REQUIRED_DELTA | M06 semantic/conflict/invocation; M05 identity; M08 review/final publish |
| Contracts | EXISTING pattern | Pydantic `StrictContract`; domain no DTO/ORM/provider SDK |
| Storage | EXISTING + REQUIRED_DELTA | Existing Layer 2 Alembic lineage/schema; additive M06 state, no new base |
| Workers | REQUIRED_DELTA | Worker calls application; no business rules in root executor |
| Events | EXISTING principle | Immutable refs/checksums only, no body/excerpt/PII |

## Canonicalization, identity and limits

- Canonicalization: `L2-SEMANTIC-CANONICAL-V1`; sorted-key UTF-8 JSON, no whitespace, ordered
  arrays, sets sorted by ID, no NaN/Infinity, decimal strings, UTC `Z`. Do not change M04/M05 hashes.
- Separate logical ID, immutable artifact ID, version and predecessor. Avoid self-referential hash fields.
- Collection root hashes kind/count/ordered item checksums with domain separation.
- Limits: 100 candidates/work unit, 32 evidence refs/candidate, condition depth≤5/nodes≤50,
  100 relations/work unit, page≤500, model input≤4096. Excess is explicit limit/pagination/rework,
  never silent truncation.

## Input, evidence and semantic contracts

- `ModuleInputBundleV1` contains org/run/step/generation/snapshot, role-tagged exact refs, optional
  context/policy roots and input root. `ExactRefV1` carries owner/kind/org/id/version/schema/checksum.
- Read only complete sealed M04/M05 batches with exact roots/counts/cursors.
- `EvidenceSliceV1` uses Unicode code-point offsets. Record evidence binds field/source path;
  document evidence resolves to source element/citation. If mapping is insufficient, cite the whole
  element; never invent page/bounding/raw offsets. Resolver batch limit is 100 and tenant-authorized.
- Required semantic types: `SemanticSubjectRefV1`, `SemanticMetadataV1`, `EnrichmentValueV1`,
  `EntityMentionV1`, `SemanticClaimV1`, `RelationshipClaimV1`, `ConflictRecordV1`,
  `DerivedAssessmentV1`, `ConfidenceBreakdownV1`, `ReviewDispositionV1`.
- Subject kinds: canonical entity, document, document mention, record. Policy document is a
  classification, not a new M05 entity type.
- Relation baseline: `PLACED`, `RAISED_BY`, `CONCERNS_ORDER`, `MENTIONS`, `MENTIONS_POLICY`,
  `ASSESSED_UNDER`; `COREFERS_WITH` stays M05.
- Unknown schema produces `UNSUPPORTED_SEMANTIC_SCHEMA`; no inference from collection/field name.
- Conditions use three-valued logic. Elapsed-day baseline uses calendar dates in
  `Asia/Ho_Chi_Minh`, delivery day 0 and inclusive upper bound when policy says `≤`.

## Confidence and review

- `SEMCONF-1 = floor((40P+30E+15S+15C)/100)` basis points; defaults `P=7000`, unknown `S=5000`.
- Missing calibration caps decision score at 8999. Auto-accept≥9000 only with full support/no hard
  failure/promotion; 7000–8999 review; <7000 reject.
- Human review creates successor with original machine score and applied outcome receipt.
- M06 submits review requirement and applies exact owner outcome; it never writes M08 state.

## Model and agent controls

| Control | Locked behavior | Status |
| --- | --- | --- |
| Modes | RULE_ONLY, SINGLE_AGENT, MULTI_AGENT_BOUNDED | REQUIRED_DELTA |
| Calls | ≤3/agent/generation; ≤6 shared journey | REQUIRED_DELTA |
| Tokens | 4096/1024 per call; 18000/6000 journey; run cap 100000 | REQUIRED_DELTA |
| Lookups | ≤2/call and ≤6 total; evidence/pinned-policy only | REQUIRED_DELTA |
| Profile | pinned provider/endpoint/model/tokenizer/digest/limits, 60s timeout, cost ceiling | OPERATOR_CONFIGURATION |
| Missing profile | model mode fails; rule-only may continue | REQUIRED_DELTA |
| External | disabled by default; needs policy/allowlist/masking attestation | OPERATOR_CONFIGURATION |
| Audit | refs/hashes/tools/usage/cost/timing/codes; no chain-of-thought | REQUIRED_DELTA |
| LangGraph | only behind bounded runner; never replaces M01 | DEFERRED/OPTIONAL |

## Idempotency, transaction and recovery

- Effect identity binds org/exact inputs/policy/profile/generation/work unit, not attempt/time.
- Inbox unique `(org,command_id)`; effect unique `(org,effect_key)`.
- Metadata/checkpoint/outbox commit in one short transaction; external calls outside it.
- Checkpoint records roots/cursor/results/policies/model/prompt/budget/invocations/fence.
- External request has ≤3 total attempts with same request key and bounded deadline.
- Unknown provider result becomes `UNCERTAIN_PROVIDER_EFFECT`; reconcile and account conservatively.

## Persistence/service surface constraints

- Planned `m06_` state in existing Layer 2 namespace: sessions, work units, semantic artifacts,
  conflicts, policy/schema registries, invocations, checkpoints, inbox, outbox.
- Queryable metadata contains refs/checksums/states only; protected payload uses encrypted reference.
- Public surface resolves/reads semantic batches/artifacts/policies/invocations and review effects.
- Concrete classes, SQL/indexes and migration ordering belong PLAN, not this SPECIFY artifact.

## PLAN sequencing constraints

1. Contract closure for exact refs/evidence/semantic/review DTOs.
2. M04/M05 public V2 readers and durable evidence lookup.
3. M01 command/status/snapshot V2, role inputs and generation/wait semantics.
4. M06 deterministic rule-only core and T06 fixtures.
5. M08 ReviewIntake/outcome fixture boundary.
6. Real model adapter/profile/calibration/evaluation.
7. End-to-end M08 acceptance; no M06-only completion claim.

## Deferred

No extra business connectors, OCR/native Docs, vector search/RAG, automatic business actions,
production provider selection or final publication implementation inside M06.

