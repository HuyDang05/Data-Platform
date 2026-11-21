# Data Model: L4-M03 Structured Data Retriever

M03 owns immutable request-time values/results only. There is no persistence or migration. Public
`V1` values map to framework-free domain types.

## Relationship overview

```text
StructuredExecutionRequestV1
├── plan/step -> StructuredQueryDirectiveV1
├── AuthorizedQueryContextV1
├── FullSnapshotBindingV1
├── CuratedCapabilityProofV1
└── ExecutionBudgetV1
          |
          v
FilterCapabilityDecision
  ├── non-SUPPORTED -> zero-call StructuredRetrievalResultV1
  └── SUPPORTED -> CuratedReadRequestV1 -> CuratedReadResponseV1
                                             | atomic validation
                                             v
                                  ValidatedCuratedItem [0..100]
                                             | lossless mapping
                                             v
                                StructuredEvidenceHitV1 [0..100]
```

## StructuredExecutionRequestV1

| Field | Rule |
| --- | --- |
| contract/schema | `data-platform.l4.m03.structured-execution.v1` / `1.0` |
| request/correlation/plan/step | safe references, not authority alone |
| necessity/on_failure | REQUIRED+FAIL_PLAN or OPTIONAL+EMIT_PARTIAL_WARNING |
| policy | exact ID/version/checksum matching context and plan |
| structured_query | one tagged M02 directive |
| authorization | server-owned org/principal/purpose/scopes/obligations |
| binding | exact org/scope/manifest/receipt/projection and eligibility |
| capability | accepted producer contract and dimension proofs |
| budget | positive deadline, page 1..100, one call/page initially |
| cursor | forbidden in initial capability profile |

All authority, binding, directive and policy values must be coherent before a port call.

## StructuredQueryDirectiveV1

M02-owned tagged variants:

- `GET_ENTITY`: entity ID and include flags.
- `LIST_RECORDS`: collection plus business key and/or source record/asset key.
- `LIST_FACTS`: fact key and/or subject ID.
- `LIST_DOCUMENT_ELEMENTS`: document ID, optional source asset and reading-order start.
- `LIST_MEMBERS`: entity ID.
- `LIST_RELATIONS`: entity ID, optional predicate and OUTBOUND/INBOUND/BOTH.

Each variant maps to exactly one `CuratedQueryV1`; arbitrary expressions are impossible.

## FullSnapshotBindingV1

| Field | Rule |
| --- | --- |
| binding/org/scope | exact identity matching context |
| selector | CURRENT or PINNED_MANIFEST |
| manifest ID/version/checksum | always required |
| receipt ID/checksum | required by accepted serving semantics |
| projection_version | positive for CURRENT; no inference |
| eligibility | SERVING_ELIGIBLE only |
| historical reason | required when PINNED policy/contract requires it |

M03 never transitions to another binding.

## CuratedCapabilityProofV1

| Field | Rule |
| --- | --- |
| producer | contract ID/version/checksum and readiness |
| query families / selectors | closed supported sets |
| filter proofs | one per mandatory dimension |
| enforcement | PRE_LIMIT_PAGE for SUPPORTED |
| collection/predicate allowlists | versioned closed values |
| cursor bindings | initial profile requires disabled |
| response binding | declares receipt/projection behavior |
| maximums | finite and narrowing-only |

Each dimension is SUPPORTED, UNSUPPORTED, UNPROVEN or NOT_READY. Only all-SUPPORTED permits a call.
The decision stores safe dimension/reason codes, not denied values or predicates.

## CuratedPortRequest and ValidatedCuratedItem

`CuratedPortRequest` is the exact public L3 request: organization, correlation, approved authority,
visibility, one query, effective limit and initially no cursor. Mapping is total or terminal.

`ValidatedCuratedItem` exists only after envelope and all items pass contract/schema,
organization/correlation, status/error, count, query identity, membership/snapshot and artifact
validation. One failure rejects the page atomically.

## StructuredEvidenceHitV1

Common fields: organization/scope/binding, item kind/identity/version/checksum, artifact identity,
classification, evidence/source IDs, `VALIDATED` retrieval and `UNVERIFIED_REFERENCE` lineage.

Payload variants preserve:

- record collection/business/source key, event time and typed fields;
- document IDs/order/role/path/page/text checksum and real locator;
- entity ID/type/version, snapshots and attributes;
- member identity/version/decision/state and producer confidence basis;
- relation identity/subject/predicate/object and requested direction context;
- fact identity/key/value/subjects/processors/confidence and acceptance basis.

### FieldStateV1 and NormalizedValueV1

VALID has one normalized value; EMPTY has an exact subtype; MISSING, EXPLICIT_NULL, UNKNOWN,
INVALID and REDACTED carry no invented value. Every state retains classification, evidence IDs and
checksum. MONEY requires currency, QUANTITY requires unit, ARRAY keeps ordered items and OBJECT
keeps entries. Precision is never converted to binary float.

## StructuredRetrievalResultV1

| Field | Rule |
| --- | --- |
| status | closed terminal set |
| plan/step/binding/policy refs | exact request references |
| hits | only for SUCCEEDED, maximum 100 |
| next_cursor | absent initially; future only when fully bound |
| warning/error | safe owner code consistent with necessity/status |
| call/page counters | zero for pre-call block, otherwise within budget |

## Execution state machine

```text
RECEIVED -> VALIDATING_CONTEXT -> CHECKING_CAPABILITY
             | invalid/gap -> BLOCKED (zero calls)
             v supported
READY -> CALLING_PORT -> VALIDATING_RESPONSE -> MAPPING_HITS
      -> SUCCEEDED | NO_MATCH

Other terminal states:
ACCESS_DENIED | SNAPSHOT_MISMATCH | CURSOR_INVALID
DEPENDENCY_NOT_READY | DEPENDENCY_FAILED | INTEGRITY_MISMATCH
BUDGET_EXHAUSTED | DEADLINE_EXCEEDED | CANCELLED
```

State is ephemeral. Late results are discarded. Retry, whole-request restart, POST policy and final
response status belong to external owners.

## Determinism

- Preserve semantic list order; canonicalize set-like values before fingerprints.
- Do not reorder producer pages or combine pages before accepted pagination semantics.
- Canonical identity includes safe plan/step/policy/binding/capability/hit references and excludes
  tokens, protected payload and denied identifiers.
