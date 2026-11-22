# Data Model: L4-M07 Context & Evidence Composer

M07 owns immutable request-time composition values only. It owns no source fact, policy, manifest,
artifact, citation, store, database, migration, durable result or cache.

## Relationship overview

```text
ComposeEvidenceRequest
├── ExecutionIdentity + AuthorizedCompositionContext
├── RetrievalPlanRef + SnapshotBindingRef[]
├── PlannedBranchOutcome[]
├── ClaimSupportProfileRef + TemplateProfileRef
└── ExecutionBudget
       -> validate -> canonical evidence -> dedupe
       -> assertions <-> support/citation/source links
       -> conflicts -> decision -> order/fingerprint -> ComposedContext
```

## Input authority values

### ExecutionIdentity

`request_id`, `correlation_id` and `plan_id` are mandatory and immutable. They identify execution but
do not grant tenant authority.

### AuthorizedCompositionContext

| Field group | Rules |
| --- | --- |
| principal | server-owned principal ID |
| organization | exactly one organization |
| purpose | verified purpose code |
| policy | exact ID, version and checksum |
| scopes | nonempty permitted set; every binding/result scope belongs |
| obligations | unique canonical safe codes for M08 POST |

The context can only narrow. Missing/divergent policy terminates with
`POLICY_CONCEAL_REQUIRED` and zero factual content.

### SnapshotBindingRef

Binding ref, organization, scope, selector, manifest ID/version/checksum, receipt ID/checksum and
optional projection tokens. Bindings are unique by scope; CURRENT and PINNED for one scope cannot mix.

### PlannedBranchOutcome

Step ID/ordinal, modality, necessity, failure action, binding, producer contract/version/checksum,
honest status, public result and safe code. Exactly one outcome exists per planned producer step.

### RuleProfileRef and TemplateProfileRef

Exact ID/version/checksum. Rules map claim kind to mandatory/optional links, admissible completeness
and maximum wording strength. Unknown kinds/profiles fail closed. Templates are finite statements.

## Canonical evidence

### CanonicalEvidenceIdentity

Base tuple: `organization, scope, manifest id/version/checksum, artifact id/version/checksum,
evidence kind, public id/version/checksum`.

| Kind | Additional discriminator |
| --- | --- |
| Structured item/fact | item kind and item identity; fact key/subjects for conflict grouping |
| Semantic chunk | profile root, chunk ID/version and citation-map identity/checksum |
| Graph node | stable ID, entity type and snapshot checksum |
| Graph relation | relation ID/type/version/checksum, source/target and direction |
| Graph path | ordered node/relation identities and producer candidate ID |
| Lineage chain | exact anchor, claim kind, rule profile and chain ID |
| Citation/source | exact ref and locator availability values |

### CanonicalEvidence variants

- `StructuredEvidence`: typed values, seven field states and accepted disposition/basis.
- `SemanticChunkEvidence`: pointer-only state, named ranks/scores and M04 fusion proof.
- `GraphNodeEvidence`, `GraphRelationEvidence`, `GraphPathEvidence`: topology/direction and actual refs.
- `LineageEvidence`: completeness, verified links, gaps and real locator availability.
- `CitationEvidence`: exact version/checksum and code-point locator semantics.

Every variant also has producing step/ordinal, binding, classification, membership and evidence,
source and citation references.

## Assertion and support graph

### Assertion

Stable assertion ID, claim kind, typed subject/predicate/value, binding, producing step, wording
strength, ordered support/citation/source IDs, completeness, gap/conflict flags and redaction paths.
The ID hashes the typed statement, binding, support and rule/template profiles.

### SupportLink

Directed assertion-to-evidence edge with role `PROVES`, `CITES`, `SOURCES` or `CONTEXT_ONLY`.
`CONTEXT_ONLY` cannot satisfy mandatory support. Targets must exist under the authorized binding.

### RedactionAddress

Typed path to one sensitive occurrence plus classification, policy obligation and `MASK_OR_DROP`
domain. Targets include fact value, snippet, graph label, title, metadata, citation, locator, warning
and error. Addresses identify but do not mask.

## Conflict model

`ConflictGroup` key: organization, scope, binding, subject and predicate/fact key. It holds ordered
assertion/evidence IDs, validity intervals, reason and materiality. Content reasons are
`VALUE_MISMATCH`, `FIELD_STATE_MISMATCH` and `WORDING_MISMATCH`. Checksum/citation/snapshot mismatch
is integrity failure, not a conflict group. Non-overlap is `VERSION_HISTORY`.

## Scores and fusion

`RetrievalScoreSet` contains complete lexical and/or dense triples and, for HYBRID only, a complete
fused rank/score/owner. Scores are finite. The only accepted fusion proof is M04 RRF k=60 applied
once with chunk-ID tie-break. M07 computes and compares no cross-namespace score.

## Composition decision

`ContentStatus`: ANSWERED, PARTIAL, NO_MATCH, INSUFFICIENT_EVIDENCE,
NEEDS_DISAMBIGUATION.

`ExecutionDisposition`: COMPOSED, REQUIRED_DEPENDENCY_BLOCKED, INTEGRITY_REJECTED,
POLICY_CONCEAL_REQUIRED, DEADLINE_EXCEEDED.

Precedence: policy -> integrity -> deadline -> required dependency -> ambiguity -> valid empty ->
insufficient support -> optional degradation -> answered. Only COMPOSED has ordinary content status;
M01 owns public error mapping.

## ComposedContext

Execution identity, unchanged policy/bindings/profiles, status/disposition, ordered evidence,
assertions, support links, conflicts, redaction addresses, safe warnings and output fingerprint. It
contains no client-safety claim, raw query/vector, unmasked duplicate, denied ID or internal object.

## Execution state machine

```text
RECEIVED -> VALIDATING_AUTHORITY -> VALIDATING_RESULTS -> CANONICALIZING
 -> DEDUPLICATING -> MAPPING_SUPPORT -> GROUPING_CONFLICTS
 -> DECIDING_STATUS -> ORDERING_FINGERPRINTING -> TERMINAL
```

Any guard may terminate. Late/extra results cannot mutate a terminal context.

## Validation and determinism

- Exact duplicate plus equal immutable content collapses; any immutable difference rejects.
- Same lexical/dense chunk is already one M04 candidate with one citation.
- Seven field states are disjoint; only VALID carries a business value.
- Support/citation/source targets exist and match the binding and claim profile.
- Order: plan ordinal, versioned evidence-kind order, named producer rank where applicable, full
  identity; assertions by ordinal/ID; conflicts by group key.
- Fingerprint: canonical JSON UTF-8, sorted keys, ordered arrays, namespace/version prefix and SHA-256.
  Exclude measured latency/timestamps; include policy, bindings, profiles, support, conflicts, status
  and semantic warnings.
