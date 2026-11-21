# Data Model: L4-M04 Semantic / Vector Retriever

M04 owns immutable request-time values, validated candidates and terminal results only. There is no
persistence, migration or cache. Public V1 DTOs map to framework-free domain values.

## Relationship overview

```text
SemanticExecutionRequestV1
├── plan/branch references (LEXICAL | DENSE | both)
├── AuthorizedSemanticContextV1
├── SemanticSnapshotBindingV1
├── EffectiveSemanticFilterV1 + pre-rank proofs
├── PreparationCapabilityV1 [1..2]
└── SemanticExecutionBudgetV1
          |
          v
Context/Capability Decision
  ├── unsupported/mismatch/deadline -> zero-search terminal result
  └── supported -> PreparedLexicalQuery | PreparedDenseQuery
                         |
                         v
               VectorSearchResponseV1 [1..2]
                         | atomic admission
                         v
                ModalityCandidate [0..50]
                         | optional RRF once
                         v
             SemanticCandidateV1 [0..20]
```

## SemanticExecutionRequestV1

| Field group | Rule |
| --- | --- |
| contract/schema | `data-platform.l4.m04.semantic-execution.v1` / `1.0` |
| request/correlation/plan | safe references; never policy authority by themselves |
| selected mode | LEXICAL, DENSE or HYBRID; AUTO is already resolved by M02 |
| branches | exactly the modalities required by selected mode, with M02 step/necessity/failure refs |
| query | transient validated text plus checksum; client prepared values are never authority |
| authorization | server-owned principal, roles, purpose, policy and permitted filters/obligations |
| binding | exact org/scope/manifest/receipt and CURRENT projection or authorized historical reason |
| effective filter | narrowing intersection plus proof per mandatory dimension |
| profiles/capabilities | exact root and lexical vocabulary/analyzer or dense model/revision metadata |
| budget | candidate depth 1..50, final top-k 1..20, positive original deadline and finite retry count |

The request is coherent or terminal before dependency work. HYBRID branches must share binding,
filter, depth and deadline. `candidate_depth >= top_k`.

## Query preparation values

### PreparedLexicalQuery

- contract/schema plus analyzer root, vocabulary root and profile root;
- query checksum matching the request/accepted producer rules;
- 1..1000 unique term IDs in ascending order;
- finite positive weights;
- never contains corpus IDF/BM25 state owned by M04.

### PreparedDenseQuery

- contract/schema, model ID, immutable revision, tokenizer/preprocessing fingerprint and profile root;
- exactly 1024 finite float values, COSINE distance and L2 normalization within declared tolerance;
- query checksum and local/policy-approved execution evidence;
- no external provider unless separately authorized by architecture/security.

Prepared values exist only transiently and are excluded from logs, errors and result contracts.

## SemanticSnapshotBinding

| Selector | Required fields | Rule |
| --- | --- | --- |
| CURRENT | scope, manifest ID/version/checksum, receipt ID/checksum, projection version | exact L3-M04 evidence; no default/latest |
| PINNED_MANIFEST | scope, manifest ID/version/checksum, historical reason | accepted authorization must permit history |

The binding never transitions during one execution. Every hit must match it and have the expected
membership state.

## EffectiveSemanticFilter and capability proof

Filter fields accepted by current L3-M02 are asset IDs, document IDs, document types and
classifications. Each mandatory M08 dimension carries a proof state:

- `SUPPORTED_PRE_RANK`: mapped losslessly into the store query;
- `UNSUPPORTED`: producer contract cannot express it;
- `UNPROVEN`: implementation/evidence does not prove pre-rank enforcement;
- `NOT_READY`: dependency is unavailable.

Only all-`SUPPORTED_PRE_RANK` permits search. Source, row, field or purpose obligations therefore
block at the current baseline unless a versioned producer capability is accepted.

## ModalityCandidate

Created only after one complete L3 response passes atomic validation. It contains INV08 identity,
artifact checksum, membership/classification/filter metadata, evidence pointer, modality rank/raw
score and named search path. It never contains hydrated text, fact confidence or a business claim.

## SemanticCandidateV1

| Field | Rule |
| --- | --- |
| identity | exact INV08 tuple; unique in result |
| artifact/evidence | unchanged producer IDs, versions and checksums |
| lexical fields | rank/score/path present only when lexical candidate exists |
| dense fields | rank/score/path present only when dense candidate exists |
| fused fields | present only for HYBRID; score uses RRF k=60 and rank is dense ordered |
| fusion owner | `L4_M04_RRF_V1` only for HYBRID |
| hydration | always `POINTER_ONLY` in V1 |

Cross-list candidates with the same identity must agree on all shared metadata/evidence. A conflict
rejects the execution rather than selecting one side.

## RRF model

For candidate `d`, `score(d) = Σ_m 1 / (60 + rank_m(d))` over lexical/dense modalities in which it
appears. Candidate lists are validated before fusion. Final ordering is fused score descending then
chunk ID ascending; rank is assigned after ordering and output is truncated to `top_k`.

## SemanticRetrievalResultV1

| Field | Rule |
| --- | --- |
| status | closed terminal set; only OK-empty becomes NO_MATCH |
| requested/executed mode | equal except an already-planned AUTO-derived outcome recorded by M02 |
| references | exact request/plan/policy/binding/profile checksums |
| candidates | only for SUCCEEDED; maximum 20 |
| branch outcomes | one per requested branch; safe status/call/attempt/path metadata |
| warning/error | safe owner code consistent with status and necessity |
| fusion | absent outside HYBRID; `k=60`, owner M04 and `applied_once=true` for HYBRID success |

## Execution state machine

```text
RECEIVED -> VALIDATING_CONTEXT -> CHECKING_POLICY_CAPABILITY
             | invalid/gap/deadline -> TERMINAL (zero search calls)
             v supported
PREPARING_QUERY -> VALIDATING_PREPARATION -> SEARCHING [1..2 branches]
                                           -> VALIDATING_RESPONSES
                                           -> FUSING (HYBRID only)
                                           -> SUCCEEDED | NO_MATCH

Other terminal states:
DENIED | NOT_READY | FAILED | PROFILE_MISMATCH | VISIBILITY_MISMATCH
QUERY_INVALID | TENANT_MISMATCH | POLICY_FILTER_UNSUPPORTED
INTEGRITY_MISMATCH | DEADLINE_EXCEEDED | BUDGET_EXHAUSTED | CANCELLED
```

Late results are discarded. Retrying does not change authority, profile, filter or binding. Whole
request restart, POST policy and final answer status belong to external owners.

## Determinism and minimization

- Canonicalize set-like filters before fingerprints; preserve ranked producer list order.
- Exclude timestamps/measured latency from deterministic result comparisons.
- Do not serialize raw query text, lexical weights, dense vectors, denied IDs or eligible counts.
- Safe identity/fingerprint includes policy/binding/profile/filter checksums and excludes secrets.
