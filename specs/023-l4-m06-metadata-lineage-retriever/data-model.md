# Data Model: L4-M06 Metadata & Lineage Retriever

M06 owns immutable request-time authority, validation and normalized evidence values only. It owns
no persistence, migration, cache, manifest, receipt, catalog or lineage truth.

## Relationship overview

```text
SnapshotAuthorityRequestV1
├── ExecutionIdentity + AuthorizedMetadataContext
├── CurrentSnapshotIntent | PinnedSnapshotIntent | RevalidationIntent
├── ProducerCapabilityProof + FilterProofSet
└── ExecutionBudget
        -> VerifiedSnapshotBinding | safe terminal authority result

MetadataLineageExecutionV1
├── LINEAGE or CATALOG planned step + exact binding
├── TypedReference | CatalogDirective
├── FilterProofSet + ProducerCapabilityProof
└── ExecutionBudget
        -> producer port -> validation -> EvidenceChain | CatalogMetadataItem[]
        -> MetadataLineageResultV1
```

## Shared request values

### ExecutionIdentity

Request/correlation IDs are always present. Planned execution also has plan ID, step ID, necessity
(`REQUIRED`/`OPTIONAL`) and on-failure behavior. Snapshot authority calls instead carry operation
`RESOLVE_CURRENT`, `VERIFY_PINNED` or `REVALIDATE` and no fabricated plan identifiers.

### AuthorizedMetadataContext

| Field group | Rules |
| --- | --- |
| identity | server-owned principal and organization |
| purpose | nonempty verified purpose code |
| policy | exact policy ID/version/checksum |
| scope | permitted scope keys; requested scope must be a member |
| filters | asset/source/document/type/classification/field and row-policy checksum |
| obligations | canonical unique safe codes |

Client values may narrow but never create this context.

### FilterProofSet

One proof per mandatory dimension: ORGANIZATION, SCOPE, ASSET, SOURCE, DOCUMENT, DOCUMENT_TYPE,
CLASSIFICATION, FIELD, ROW_POLICY and PURPOSE. States are `SUPPORTED_PRE_READ`, `UNSUPPORTED`,
`UNPROVEN` and `NOT_READY`. Every mandatory dimension must be supported before producer access.

### ProducerCapabilityProof

Exact producer contract/version/checksum, supported operations/selectors/anchors/filters, numeric
limits, receipt/binding attestation state, locator/reference hydration state and cursor profile.
Code/import presence is not capability evidence.

### ExecutionBudget

Original remaining deadline, port timeout, attempts, calls, pages, result limit, max edges and
maximum traversal depth. Initial profile: page/result <=100, edges <=12, one page/call per operation,
timeout <=5000 ms, transient retries 0..2 within the original deadline.

## Snapshot intent and binding

| Value | Required fields | Invariant |
| --- | --- | --- |
| CurrentSnapshotIntent | organization, scope, optional expected head token | no manifest supplied by client |
| PinnedSnapshotIntent | exact manifest ID/version/checksum, history reason, permission ref | no CURRENT fallback |
| RevalidationIntent | complete prior binding + policy checksum | cannot widen/change binding |
| VerifiedSnapshotBinding | org/scope, selector, manifest identity, receipt identity + COMPLETED proof, eligibility, head token, projection versions, attestation ref | immutable and exact |

A head response without completed-receipt or required projection attestation is an unverified
candidate and yields NOT_READY, never `VerifiedSnapshotBinding`.

## Planned directives

### TypedReference

Tagged kinds: ARTIFACT, RECORD, FACT, CHUNK, DOCUMENT_ELEMENT, GRAPH_NODE, GRAPH_RELATION,
CITATION, CATALOG_OBJECT and SOURCE_REFERENCE. Every reference includes public ID, version and
checksum. It additionally preserves known artifact ID/version/checksum and exact evidence/source
reference IDs. No filename, text, business name or topology participates in identity.

### CatalogDirective

Typed metadata kind/filter/order, exact scope binding, page limit and optional cursor. The cursor is
forbidden in the initial profile. Catalog fields are a projection allowlist, not arbitrary names.

### LineageDirective

Typed reference, direction (`UPSTREAM`, `DOWNSTREAM`, `BOTH`), claim kind, maximum depth/edges,
result limit and cursor. Initial cursor is forbidden. The claim kind selects a versioned
completeness rule profile.

## Producer-normalized values

### VerifiedLineageNode

Typed kind, public ID, version/checksum, producer, organization/scope/manifest association, state,
classification and safe metadata. Unsolicited or mismatched nodes reject the entire result.

### VerifiedLineageEdge

Edge ID/kind/checksum, from/to exact identities, required flag, state and missing reason. Adjacency,
tenant, selector and checksum are validated before admission. Node evidence cannot replace an edge.

### SourceLocator

A tagged PDF, GOOGLE_DRIVE or MONGODB projection. Every field is `PRESENT`, `NOT_PROVIDED` or
`NOT_APPLICABLE`. PDF may contain document/page/line/span/citation-map identity. Drive may contain
file ID/revision/modified time/provider checksum. Mongo may contain collection/document ID. L2 run,
sealed checksum and L1 reference are separate optional verified links.

### CatalogMetadataItem

Exact catalog-object, asset/source, artifact and manifest identity; producer; classification;
completeness; safe quality/review summaries; explicitly permitted locator metadata. It carries no
raw record value, PDF text, PII or arbitrary owner payload.

## EvidenceChain and completeness

`EvidenceChain` contains the exact anchor, binding, verified nodes/edges, source locator, verified
link codes, missing link codes, rule-profile ref and `ChainCompletenessDecision`.

| Decision | Rule | M07 instruction |
| --- | --- | --- |
| COMPLETE | all claim-type mandatory links verified and policy-allowed | usable only for matching assertion |
| PARTIAL | mandatory minimum valid; named optional links absent | partial trace with explicit gaps |
| MISSING | required link absent/broken/mismatch/denied | unusable as required support |

Timeout, unavailable dependency and filter unsupported are execution outcomes, not completeness.

## Terminal result

`SnapshotAuthorityResultV1` carries one verified binding only for SUCCESS/STILL_ELIGIBLE. Other
statuses carry a safe error and zero binding: NOT_READY, NOT_FOUND, DENIED, STALE_PIN, REVOKED,
RECEIPT_NOT_COMPLETED, CHECKSUM_MISMATCH, RETRY_WHOLE_REQUEST or STORE_UNAVAILABLE.

`MetadataLineageResultV1` carries catalog items only for CATALOG success and chains only for TRACE
success. Terminals include SUCCEEDED_COMPLETE, SUCCEEDED_PARTIAL, NOT_FOUND, DENIED,
POLICY_FILTER_UNSUPPORTED, SNAPSHOT_MISMATCH, STALE_PIN, REVOKED, RECEIPT_NOT_COMPLETED,
REFERENCE_MISSING, CHECKSUM_MISMATCH, STORE_UNAVAILABLE, DEADLINE_EXCEEDED and BUDGET_EXHAUSTED.
It records safe attempts/calls/pages and never raw producer exceptions.

## Execution state machine

```text
RECEIVED -> VALIDATING_CONTEXT -> CHECKING_CAPABILITY
             | gap/invalid/deadline -> zero-call terminal
             v supported
MAPPING -> READING -> VALIDATING_PRODUCER
                       | snapshot: BINDING/REVALIDATION DECISION
                       | catalog:  PROJECTING SAFE METADATA
                       | lineage:  CLASSIFYING CHAIN
                       v
                    TERMINAL
```

Retry does not change authorization, binding, directive, policy, ruleset or budget. Late results
cannot mutate a terminal execution.

## Determinism and minimization

- Canonicalize set-like filters/references; preserve validated producer order where meaningful.
- Exact identity includes version/checksum, so different versions never deduplicate.
- Exclude latency/timestamps from deterministic equality.
- Serialize no raw query, content, PII, denied IDs, SQL/DSN, token or secret.
