# Data Model: L4-M02 Retrieval Planner & Router

M02 owns immutable request-time values only. There is no persistence model or migration. Names ending
in `V1` describe public contract values; domain implementations may use equivalent framework-free
types and map at the public boundary.

## Relationship overview

```text
PlanningRequestV1
├── QuerySemanticsV1
├── AuthorizedQueryContextV1 ──> AuthorizedFilterSetV1
├── SnapshotBindingV1 [1..4]
├── CapabilityProfileV1 [1..5 per scope]
└── PlanningBudgetV1
          │
          v
PlanningDecisionV1
├── non-plan reason + safe diagnostics
└── RetrievalPlanV1
    ├── bindings (exact references to input bindings)
    ├── EffectiveFilterSetV1 per scope/modality
    ├── ExactAnchorV1 [0..n]
    ├── RetrievalStepV1 [1..16] ──depends_on──> RetrievalStepV1 [0..4]
    └── WarningObligationV1 [0..n]
```

## Core values

### PlanningRequestV1

| Field | Type/rule |
| --- | --- |
| contract / schema_version | Fixed `data-platform.l4.m02.planning-request.v1` / `1.0` |
| request_id / correlation_id | Non-empty safe identifiers; not authority |
| organization_id | Must equal authorized context and every binding |
| query | Tagged `QuerySemanticsV1` |
| authorization | Server-owned context with policy ID/version/checksum |
| snapshot_bindings | 1-4, unique by scope, exact values |
| capabilities | Server-owned descriptors; unique by `(scope, modality)` |
| budget | Finite `PlanningBudgetV1`; never wider than M01 input |
| rule_set | Exact ID/version/checksum accepted by M02 |

Validation fails before routing on unknown major/field, org mismatch, duplicate scope/capability,
invalid checksum, denied/ineligible binding or non-finite budget.

### QuerySemanticsV1

Tagged variants:

- `EXACT_ENTITY`: entity kind and one `ExactAnchorV1`; optional evidence requirement.
- `STRUCTURED_FILTER`: allowlisted filter kind/values; never arbitrary expression.
- `RELEVANT_TEXT`: safe query checksum plus requested mode; raw text remains outside plan output.
- `TYPED_RELATIONSHIP`: anchor, optional target, allowed entity/relation/direction request.
- `PROVENANCE`: supported anchor kind/ID and direction.
- `AMBIGUOUS_IDENTITY`: non-executable by default; includes only safe ambiguity category/count band.

`requested_mode` is one of AUTO/STRUCTURED/LEXICAL/DENSE/HYBRID/GRAPH/LINEAGE. A variant cannot carry
fields from another variant.

### ExactAnchorV1

| Field | Type/rule |
| --- | --- |
| anchor_kind | CUSTOMER, ORDER, TICKET_COMPLAINT, DOCUMENT_MENTION, MANIFEST, ARTIFACT, CHUNK, CLAIM, CATALOG_OBJECT, SOURCE_REFERENCE |
| stable_id | 1-512 characters, already verified/authorized |
| verification | `INPUT_VERIFIED` or `STEP_OUTPUT` |
| producer_step_id | Required only for `STEP_OUTPUT`; must name an earlier step |
| scope_key | Must identify exactly one binding |

Names, snippets, scores, filenames and missing/unknown/redacted fields cannot construct this value.

### AuthorizedQueryContextV1

| Field | Type/rule |
| --- | --- |
| principal_id / organization_id / purpose_code | Server-owned, non-empty |
| policy_id / policy_version / policy_checksum | Exact policy pin; SHA-256 checksum |
| permitted_scope_keys | Unique, maximum 4 in a plan |
| filter_set | `AuthorizedFilterSetV1` |
| obligations | Allowlisted codes; no executable predicate text |

### AuthorizedFilterSetV1 / EffectiveFilterSetV1

Named dimensions:

- scope keys, asset IDs, source IDs, document IDs and document types;
- classifications;
- allowlisted field IDs and denied/masked field IDs;
- normalized row-policy reference/checksum (not raw SQL);
- allowed entity/relation types when relevant.

Intersection rules:

1. Client values may only reduce the authorized set.
2. Empty client set means “no additional narrowing”, not “deny all”, unless the tagged input says
   an explicit empty selection.
3. Denied values are removed before capability/limit evaluation and never appear in diagnostics.
4. A step is valid only when its capability supports every mandatory non-empty dimension.
5. Set values are canonicalized by Unicode/code-point stable lexical order; duplicates are rejected
   or normalized before fingerprinting according to the public schema.

### SnapshotBindingV1

| Field | Type/rule |
| --- | --- |
| organization_id / scope_key | Unique composite identity; same org as request |
| selector_mode | CURRENT or PINNED_MANIFEST |
| manifest_id / version / checksum | Required exact identity |
| receipt_id / receipt_checksum | Required for executable CURRENT; PINNED follows accepted authority contract |
| eligibility | `SERVING_ELIGIBLE` only for executable plan |
| store_projection_versions | Non-negative versions keyed by allowlisted L3 module IDs |
| head_token | Optional opaque authority token; never locally transformed |

All steps reference the whole binding by `binding_ref`. Two unequal bindings for one scope invalidate
the request. M02 never advances or revalidates a head.

### CapabilityProfileV1

| Field | Type/rule |
| --- | --- |
| scope_key / modality | Unique pair; modality CURATED/LEXICAL/DENSE/GRAPH/LINEAGE |
| state | AVAILABLE, DEGRADED, NOT_READY, UNSUPPORTED |
| producer_contract / version / checksum | Exact public source identity |
| supported_filter_dimensions | Closed set used by coverage validation |
| supported_query/anchor/output kinds | Closed allowlists |
| profile_root / model_id / model_revision / vocabulary_root | Required only by applicable text branch |
| selector_modes | CURRENT and/or PINNED_MANIFEST |
| limits | Downstream maxima; cannot widen planner maxima |
| safe_detail_code | Optional allowlisted code; no endpoint/secret |

Capability state is evidence, not a health probe performed by M02.

### PlanningBudgetV1

| Field | V1 validation |
| --- | --- |
| remaining_deadline_ms | Positive, supplied by M01 |
| max_scopes | 1-4 |
| max_steps | 1-16 |
| max_dependencies_per_step | 0-4 |
| max_concurrency | 1-4 |
| top_k | 1-20 |
| page_size | 1-100 |
| max_hops | 1-3 |
| max_nodes | 1-100 |
| lineage_limit | 1-100 |
| lineage_max_edges | 1-12 |
| predecessor_fan_out | 1-20 |

The effective value is the minimum of request, policy, planner and downstream maxima. Deadline
allocation must fit every REQUIRED step's published minimum plus declared orchestration reserve;
otherwise no plan is produced.

## Plan values

### RetrievalStepV1

| Field | Type/rule |
| --- | --- |
| step_id | Stable safe identifier derived from canonical plan inputs and ordinal |
| ordinal | 1-16, dense and equal to topological order |
| modality | STRUCTURED, LEXICAL, DENSE, GRAPH or LINEAGE |
| necessity | REQUIRED or OPTIONAL |
| reason_code | Allowlisted rule reason |
| binding_ref | Exact scope binding |
| depends_on | 0-4 earlier step IDs; unique; acyclic |
| input_anchor | Exact input anchor or typed predecessor output condition |
| effective_filters | Only supported authorized dimensions |
| output_kind | ENTITY_REF, FACT_REF, CHUNK_REF, GRAPH_PATH_REF, EVIDENCE_REF or SOURCE_REF |
| limits | Modality-appropriate finite subset of budget |
| timeout_ms | Positive and within total allocated deadline |
| on_failure | FAIL_PLAN or EMIT_PARTIAL_WARNING; must agree with necessity/rule |
| profile_binding | Required for lexical/dense; forbidden otherwise |

Specific step rules:

- STRUCTURED maps only to allowlisted curated query kinds and cannot contain SQL.
- LEXICAL/DENSE describe query-preparation requirements; no weights/vector are created by M02.
- GRAPH contains accepted entity/relation/direction values. `max_hops <= 3`.
- LINEAGE contains supported exact anchor kind/direction and `max_edges <= 12`.

### RetrievalPlanV1

| Field | Type/rule |
| --- | --- |
| contract / schema_version | Fixed plan V1 identity |
| plan_id / fingerprint | Stable safe values; no raw sensitive text |
| rule_set identity | ID/version/checksum used to select the plan |
| selected_mode / query_kind | Observable routing result |
| organization/policy reference | Exact verified context pins |
| bindings | 1-4 unique exact bindings |
| steps | 1-16, topologically ordered |
| warning_obligations | Stable codes required downstream for allowed degradation |
| budget | Effective finite totals and per-modality values |

Plan validation is all-or-nothing. A plan with an unsupported filter, missing dependency, cycle,
mixed binding, missing profile, invalid necessity or unsafe diagnostic is not serializable.

### PlanningDecisionV1

| Field | Type/rule |
| --- | --- |
| status | PLANNED, NEEDS_DISAMBIGUATION, UNSUPPORTED_CAPABILITY, UNSUPPORTED_RELATION_PATH, PROFILE_MISMATCH, POLICY_CONTEXT_UNUSABLE, SNAPSHOT_UNUSABLE or BUDGET_UNSATISFIABLE |
| reason_code | Stable `L4-M02-*` code consistent with status |
| owner_category | M01, M02, M08, L3_M01, L3_M02, L3_M03, L3_M04, L4_RETRIEVER or PLATFORM |
| retryability | `NOT_RETRYABLE`, `RETRY_AFTER_CONTEXT_CHANGE` or `RETRY_AFTER_DEPENDENCY_READY` |
| safe_diagnostics | Allowlisted code/value facts only |
| plan | Present exactly when status is PLANNED |

## Decision lifecycle

```text
RECEIVED
  -> CONTEXT_VALIDATED
  -> FILTERS_INTERSECTED
  -> INTENT_CLASSIFIED
  -> CAPABILITIES_EVALUATED
  -> RULE_SELECTED
  -> BUDGET_ALLOCATED
  -> DAG_VALIDATED
  -> PLANNED

At any stage before PLANNED:
  -> terminal non-plan PlanningDecisionV1
```

There is no persisted transition and no retry inside M02. The caller may submit a new request with a
new complete context after the reason's declared remediation.

## Deterministic canonicalization

- Preserve list order only where contract semantics declare it; otherwise sort unique values.
- Sort scopes by `scope_key`, modalities by `STRUCTURED < LEXICAL < DENSE < GRAPH < LINEAGE`, and
  dependencies by producer ordinal.
- Canonical fingerprint input includes safe query semantics/checksum, policy checksum, exact pins,
  capability/profile checksums, rule-set checksum and effective budget.
- Exclude raw query text, tokens, secret references, denied IDs and environment endpoints.
- The same canonical input must produce the same decision, plan ID, step IDs and serialized ordering.
