# Module Specification: L4-M05 - Knowledge Graph Retriever

**Status**: DRAFT - local specification; real integration BLOCKED
**Owner**: Layer 4 M05
**Boundary**: Layer 4 - Governed Knowledge & Data Access
**Date**: 2026-11-22
**Source baseline**: local and GitHub `main` at `10a3e656df5bfec0510323ef6022e33efe5aaec6`
**Document source**: `KLTN_Data platform`, revision `AHj4eMResRbsvSVI21m43iNekpd346i0W6V8bW7raoJdyMngLbv6MscElTp3cBYxySGSr331UXtzX6pq9xA8PQ-BP8UmSuNDo_0bG7sAmw`

## Purpose and outcomes

L4-M05 executes one bounded GRAPH retrieval step already selected by L4-M02 and already permitted
by L4-M08 PRE. It maps exact stable anchors, the server-owned authorization context, an exact
snapshot binding, typed allowlists and the remaining budget to the DRAFT L3-M03
`GraphReadRequestV1`; invokes only the public `GraphReadPortV1`; verifies the result to the extent
supported by public evidence; and emits graph evidence candidates for L4-M07.

M05 answers relationship-retrieval questions such as how a Customer, Order and TicketComplaint are
connected, or how a DocumentMention is connected to a Customer, within one authorized graph
snapshot. It preserves each stored edge's original type, source, target, version and checksum even
when traversal moves against that direction. A returned path proves only that typed relationships
were materialized in the eligible projection. It does not create a new business fact, infer an
inverse edge, establish policy applicability, or calculate eligibility, SLA or priority.

Observable outcomes are:

- a valid NEIGHBORS step returns a bounded set of validated nodes and stored directed edges;
- a valid PATH step returns bounded, cycle-free paths between exact anchors while retaining stored
  edge direction separately from traversal orientation;
- unsupported relationship shapes, missing exact anchors and unrepresentable policy obligations
  fail closed before graph traversal;
- NOT_READY, DENIED and UNAVAILABLE remain dependency outcomes rather than becoming NO_MATCH;
- every admitted candidate carries the exact snapshot binding and only evidence pointers that a
  public producer actually supplied;
- local fake/contract evidence remains visibly separate from real L3-M03/L3-M04/Neo4j evidence.

### User stories

1. As an authorized knowledge consumer, I can see the exact published relationship path among
   Customer C, Order O and TicketComplaint T on the permitted snapshot.
2. As an evidence composer, I receive stable node and relation identities, original direction,
   version/checksum, membership and honest evidence-completeness status.
3. As a security reviewer, I can prove a denied tenant, scope, asset, source or classification never
   enters traversal or changes returned counts, topology, cursor or timing disclosures.
4. As a historian with explicit permission, I can query one exact pinned manifest without silently
   falling forward to current data.
5. As an integration owner, I can distinguish supported public behavior, DRAFT behavior and gaps
   that block L4-CP04 instead of treating DTO or unit-test presence as runtime readiness.

## Scope

### In scope

- Validate one internally assembled GRAPH execution input derived from an accepted
  `RetrievalPlanV1` GRAPH step, `AuthorizedQueryContextV1`, exact binding, capability and budget.
- Require exact stable anchor and, for PATH, exact stable target; accept no name/fuzzy resolution.
- Intersect plan type allowlists with the M08 authorization projection without widening either.
- Map NEIGHBORS or PATH to DRAFT L3-M03 `GraphReadRequestV1` with direction, depth, limit, cursor
  and timeout within the accepted plan and remaining deadline.
- Invoke only `GraphReadPortV1` and validate status, result shape, node and relation identity,
  membership, typed endpoints, path adjacency, snapshot consistency and boundedness.
- Preserve original relation source/target and derive traversal orientation without rewriting the
  relation or inventing a symmetric inverse.
- Emit bounded graph candidate batches containing the accepted snapshot binding, graph identities,
  available node evidence references and an explicit edge-evidence/lineage completeness state.
- Produce safe failure/degradation facts and redacted operational evidence for M01/M02/M07/M08.
- Define consumer contract, security, real-target and checkpoint evidence needed to unlock CP04.

### Out of scope

- Ingress, overall request deadline, response mapping and audit boundary (L4-M01).
- Query interpretation, anchor discovery, plan mode, REQUIRED/OPTIONAL choice or budget allocation
  (L4-M02).
- Lineage/source/citation dereference or PDF/Mongo access (L4-M06).
- Assertion support, conflict handling, cross-modality composition and final response (L4-M07).
- Principal verification, policy choice, authorization expansion, hit authorization or final mask
  (L4-M08).
- Graph projection, materialization, visibility transition, entity/edge creation, current-head
  authority or Neo4j ownership (L3-M03/L3-M04).
- Direct Neo4j driver, repository, Cypher, L3 tables/models, L2 entity resolution, raw source data or
  another module's internal implementation.
- Creating Product or Policy entities, treating text matches as graph edges, or adding arbitrary
  query families beyond NEIGHBORS and PATH.
- Changing producer contracts, implementing code, creating plan/tasks or changing checkpoint state.

## Actors and trust boundaries

| Actor or system | Authority | M05 rule |
| --- | --- | --- |
| L4-M01 orchestration | Correlation and whole-request deadline | Accept only internal execution input; remain within remaining deadline. |
| L4-M02 planner | GRAPH step, exact anchors, allowlists, necessity and budget | Execute faithfully; do not resolve names, re-plan or enlarge limits. |
| L4-M08 PRE/POST | Server-owned principal, purpose, policy and obligations | PRE is required; unsupported pre-traversal obligations fail closed; POST/revalidation cannot be bypassed. |
| L3-M04 authority | Current head, COMPLETED receipt, serving eligibility and head token | Consume only public binding evidence; never choose latest or construct a token. |
| L3-M03 graph store | Projection, memberships, typed edges and bounded public reads | Call only DRAFT `GraphReadPortV1`; public response is untrusted until validated. |
| L4-M06 | Evidence/source/citation dereference | Receive only real reference identities; missing edge evidence remains explicit. |
| L4-M07 | Graph/structured/vector/lineage composition | Receives candidates; only M07 decides assertion support or conflict. |
| Client text/IDs | Untrusted input | Raw text, role, tenant, token and arbitrary IDs are never authority or executable graph syntax. |

## Baseline, evidence classification and discrepancies

### Verified at HEAD

- Local `main` and GitHub HEAD both resolve to `10a3e656df5bfec0510323ef6022e33efe5aaec6`.
- L3-M03 exists but is capability-gated off by default; enabled without L3-M04 reports
  `WAITING_FOR_L3_M04`; `integration/layer3/checkpoints.md` still marks L3-CP05 BLOCKED.
- `GraphReadRequestV1` has exactly NEIGHBORS and PATH. NEIGHBORS forbids a target; PATH requires it.
  Depth is 1-3, limit 1-100, timeout 10-5000 ms, direction is OUTGOING/INCOMING/BOTH, and cursor
  length is bounded.
- CURRENT carries `scope_key` plus a 64-character `current_token`; PINNED carries exact manifest ID,
  version and checksum. The graph adapter currently supplies the current manifest checksum as the
  token, while L3-M04 `HeadReadResultV1` separately exposes an opaque `head_token`.
- Supported entity types are CUSTOMER, ORDER, TICKET_COMPLAINT and DOCUMENT_MENTION. Supported
  stored directions are PLACED Customer->Order, RAISED_BY TicketComplaint->Customer,
  CONCERNS_ORDER TicketComplaint->Order, MENTIONS DocumentMention->Customer, COREFERS_WITH
  DocumentMention->DocumentMention and MENTIONS_POLICY DocumentMention->DocumentMention.
- `GraphNodeV1` exposes stable/type, snapshot checksum, artifact ID/checksum, membership and node
  evidence reference IDs. It does not expose artifact version. `GraphEdgeV1` exposes relation
  identity/type/version/checksum, typed endpoints and membership, but no edge evidence reference.
- `GraphReadResultV1` returns READY/NOT_READY/DENIED/UNAVAILABLE but does not echo organization,
  scope or selector. Repository authorization currently checks GRAPH_READ/ADMIN and optional scope;
  it does not express asset/source/document/classification/field/row policy obligations.
- Real repository queries bind organization, scope, manifest and membership; PATH expands exact
  depths 1-3 shortest-first and preserves stored direction. In-memory tests are correctness twins,
  not CP05/CP04 real-target evidence.

### Discrepancy register

| ID | Expected capability | HEAD evidence | Owner/action | Consumer test/unlock |
| --- | --- | --- | --- | --- |
| D-01 | CURRENT selector is provably bound to L3-M04 head, receipt and eligibility | L3-M04 exposes opaque `head_token`; graph CURRENT compares `current_token` with manifest checksum | L3-M03/L3-M04 owners define and version one lossless token/binding rule | Producer-consumer test proves org/scope/manifest/version/checksum/COMPLETED receipt/eligibility and rejects stale/revoked/mismatched bindings. |
| D-02 | M05 can validate response binding independently | Result does not echo org, scope, selector or manifest | L3-M03 owner adds binding echo/attestation or supplies producer proof tied to request | Tampered/mixed snapshot fixture is detectable without internal reads. Until then admission relies on producer contract and CP04 stays BLOCKED. |
| D-03 | Every mandatory M08 obligation is applied before traversal/limit | Request has org/scope/role/type filters only | L3-M03 and L4-M08 owners publish a filter-capability mapping or guarantee | Asset/source/document/classification/field/row negatives show zero traversal; unsupported obligations yield FILTER_UNSUPPORTED and zero graph calls. |
| D-04 | Edge-level evidence is public | Write relation has evidence; `GraphEdgeV1` omits it | L3-M03/L3-M04 evidence owners expose versioned relation evidence lookup or edge pointer | Relation ID/version/checksum resolves to exact evidence; missing link keeps graph candidate evidence incomplete. |
| D-05 | Node artifact identity is complete | Node has artifact ID/checksum but no artifact version | L3-M03 owner adds version or proves immutable identity rule | Consumer rejects ambiguous artifact identity; no guessed version. |
| D-06 | Historical authorization reason travels with PINNED read | `GraphReadRequestV1` has no history reason/policy decision reference | L4-M08/L3-M03 owners version the contract or approve a binding carried outside the port | Unauthorized/absent reason rejects before graph call; no fallback to CURRENT. |
| D-07 | Cursor is bound to full security/query context | NEIGHBORS cursor binds org/scope/manifest checksum/anchor/direction/type filters, but not principal, purpose, policy, query family, target or budget | L3-M03 owner signs and binds required fields; L4-M05 treats current cursor as insufficient across policy change | Cross-policy/principal/snapshot/query reuse fails. PATH pagination semantics are explicitly defined or cursor rejected. |
| D-08 | Relation capability means real eligible data exists | Type literals and endpoint rules exist; real CP05 paths/mappings are not proven | L3-M03 and L2-M05/M06 owners provide accepted mapping/data and real-path evidence | COREFERS_WITH/MENTIONS_POLICY advertised only after active accepted mapping and current-path tests. |
| D-09 | Public result status maps consistently to safe outcomes | Contract includes DENIED, while application authorization may raise a domain error | L3-M03 owner standardizes port-level safe outcome | Consumer contract proves denial never becomes exception leakage or NO_MATCH. |

These gaps are dependency facts, not authorization for M05 to change producer modules.

## Public contracts

| Contract | Producer | Consumers | Version | Compatibility |
| --- | --- | --- | --- | --- |
| GRAPH `RetrievalStepV1` / `RetrievalPlanV1` | L4-M02 | L4-M05 | DRAFT 1.0 | Anchor, necessity, filter or budget semantics changes require compatibility review/V2. |
| `AuthorizedQueryContextV1` | L4-M08 PRE | L4-M05 | DRAFT V1 | Server-owned and narrowing-only; new mandatory obligation requires pushdown mapping. |
| `SnapshotBindingV1` / head result | L3-M04 via orchestration | L4-M05 | DRAFT V1 | Exact org/scope/manifest/receipt/eligibility cannot be weakened. |
| `GraphReadRequestV1` / `GraphReadResultV1` / `GraphReadPortV1` | L3-M03 | L4-M05 | DRAFT 1.0 | Unknown major or changed selector/direction/membership/status semantics fails closed. |
| Relation evidence lookup | L3-M03/L3-M04 evidence owner | L4-M05/M06 | GAP/BLOCKED | Must bind relation ID/version/checksum to immutable evidence references. |
| `GraphEvidenceCandidateBatchV1` | L4-M05 | L4-M07/M06 | DRAFT V1 | Identity, original direction and evidence-completeness semantics are immutable V1 behavior. |

### Logical execution input

One input contains plan/step/correlation IDs; necessity and failure behavior; organization; exact
anchor and optional target; typed allowlists/direction; exact snapshot binding; M08 policy identity,
permitted scope and obligations; depth, limit, timeout, cursor and remaining deadline. It rejects
organization/scope/binding/policy/anchor/budget inconsistency before any graph call.

### Graph evidence candidate output

Each admitted candidate contains organization/scope and exact manifest/receipt binding; ordered
path nodes; stable node type, snapshot checksum and artifact identity actually supplied; relation
ID/type/version/checksum, original typed source/target and membership; per-hop traversal orientation
`FORWARD` or `REVERSE`; real node/edge evidence reference IDs if publicly available; completeness
`COMPLETE`, `NODE_POINTERS_ONLY`, `EDGE_POINTER_MISSING` or `LINEAGE_PENDING`; and safe branch
status. It never carries Neo4j internal IDs, raw labels/properties, inferred edges or aggregate
confidence.

## Graph query behavior matrix

| Family | Selector | Direction | Necessity | READY | NOT_READY / DENIED / UNAVAILABLE |
| --- | --- | --- | --- | --- | --- |
| NEIGHBORS | CURRENT | OUTGOING/INCOMING/BOTH | REQUIRED | Validate and emit bounded edges/nodes; no target | Fail branch safely; never NO_MATCH |
| NEIGHBORS | PINNED | OUTGOING/INCOMING/BOTH | OPTIONAL/REQUIRED | Only exact authorized history; preserve historical membership | Deny/mismatch; no CURRENT fallback; OPTIONAL may become PARTIAL at M07 |
| PATH | CURRENT | OUTGOING/INCOMING/BOTH | REQUIRED | Exact anchor+target; 1-3 hops; original direction preserved | Fail branch safely; stale graph never presented as current |
| PATH | PINNED | OUTGOING/INCOMING/BOTH | OPTIONAL/REQUIRED | Exact authorized historical path | Deny/mismatch; OPTIONAL may become PARTIAL only per plan |

READY with zero valid results means NO_MATCH for this graph branch only. READY containing malformed,
mixed-snapshot or incomplete required evidence is an integrity/evidence failure, not NO_MATCH.

## Entity and relation capability matrix

| Type/relation | Stored endpoint direction | Contract | Runtime claim |
| --- | --- | --- | --- |
| CUSTOMER, ORDER, TICKET_COMPLAINT, DOCUMENT_MENTION | N/A | Supported entity allowlist | DRAFT; current membership still required |
| PLACED | CUSTOMER -> ORDER | Typed and verified in domain rule | DRAFT; real current-path proof required |
| RAISED_BY | TICKET_COMPLAINT -> CUSTOMER | Typed and verified in domain rule | DRAFT; real current-path proof required |
| CONCERNS_ORDER | TICKET_COMPLAINT -> ORDER | Typed; reverse traversal may start at ORDER | DRAFT; never rewrite as ORDER -> TICKET_COMPLAINT |
| MENTIONS | DOCUMENT_MENTION -> CUSTOMER | Typed and verified in domain rule | DRAFT; full citation awaits edge evidence/lineage |
| COREFERS_WITH | DOCUMENT_MENTION -> DOCUMENT_MENTION | Typed; symmetry is not inferred | CONDITIONAL until accepted mapping/current graph proof |
| MENTIONS_POLICY | DOCUMENT_MENTION -> DOCUMENT_MENTION | Typed; no POLICY entity exists | CONDITIONAL; does not prove policy applicability |
| Product, Policy or DocumentMention -> Order | Not in public allowlist | Unsupported | Must return unsupported/insufficient; never synthesize |

## Policy pre-traversal matrix

| Obligation | Public representation/guarantee at HEAD | Status | Required owner/test |
| --- | --- | --- | --- |
| Organization | `organization_id` and tenant predicates every hop | SUPPORTED by DRAFT contract | Cross-tenant same-ID/path negative on real target |
| Scope/snapshot | selector scope and manifest membership predicates | SUPPORTED but D-01/D-02 BLOCKED | Head/receipt/token and mixed-snapshot producer-consumer tests |
| Role and allowed scope | `AuthorizationContextV1.roles/data_scopes` | PARTIAL | Server-owned context mapping and safe DENIED contract test |
| Entity/relation type | request allowlists | SUPPORTED | Empty/narrow allowlist and endpoint tests |
| Direction | request direction | SUPPORTED | Stored direction plus reverse-traversal tests |
| Asset/source/document | No request fields or public guarantee | GAP/BLOCKED | L3-M03/M08 pushdown mapping; zero-call fail-closed test |
| Classification | No request field or public guarantee | GAP/BLOCKED | Producer predicate/capability plus negative test |
| Field/row policy | No request field or public guarantee | GAP/BLOCKED | Producer guarantee or declared non-applicability; otherwise fail closed |
| Purpose/policy checksum | Purpose/policy version present in auth, but no query/cursor predicate proof | PARTIAL/GAP | Policy mapping and cursor invalidation tests |

M05 MUST return `L4-M05-FILTER-UNSUPPORTED` (or the finally agreed safe equivalent) with zero
traversal whenever a mandatory obligation is GAP/BLOCKED. Post-filtering cannot repair this.

## Edge evidence and source-reference matrix

| Object | Public evidence at HEAD | M05 treatment | Unlock |
| --- | --- | --- | --- |
| Node | `evidence_reference_ids`, artifact ID/checksum, snapshot checksum | Preserve exact pointers; do not dereference | M06 resolves through L3-M04 |
| Edge | Relation ID/type/version/checksum and endpoints only | `EDGE_POINTER_MISSING`; do not claim full support | Versioned relation evidence lookup/edge pointer |
| Path | Ordered nodes/edges, no path-level source | Support limited to admitted components | All required edges resolve to evidence and M06 validates lineage |
| PDF/Mongo source | Not in graph result | Never construct from names/properties | M06 public lineage/source contract |
| Citation/page/line/span | Not in graph result | Never fabricate | M06 public citation chain |

## Data flow

1. Validate accepted GRAPH step, exact binding, M08 context, capability, budget and remaining time.
2. Reject missing/ambiguous anchor, missing PATH target, unsupported relation route or any mandatory
   policy obligation that cannot be enforced before traversal.
3. Build the exact public graph selector. CURRENT requires proven D-01 binding; PINNED requires
   exact manifest identity plus explicit historical authorization outside/inside the versioned port.
4. Build one bounded `GraphReadRequestV1`; never translate raw text to Cypher or issue recursive
   follow-up reads outside the plan budget.
5. Invoke the public port with at most the bounded retry count allowed for retryable transient reads
   within the original deadline.
6. Preserve non-READY status. For READY, validate cardinality, membership, node/edge identity,
   typed endpoints, adjacency, cycles, duplicates, allowlists and evidence availability.
7. Derive traversal orientation from ordered nodes while retaining each stored source/target.
8. Deduplicate identical paths by ordered node and relation-version identity; retain deterministic
   producer ordering and stable tie-break identity. Do not collapse distinct evidence versions.
9. Emit candidates to M06/M07 and require M08 hit check, POST masking and revocation/policy
   revalidation before any response.

## Domain invariants

- **INV01 Post-PRE only**: no graph/head call occurs without server-owned M08 PRE context.
- **INV02 Exact binding**: one scope uses one exact binding; no implicit latest, mixed v1/v2 or
  CURRENT/PINNED fallback.
- **INV03 Public boundary**: only versioned public ports are consumed; no direct graph/store access.
- **INV04 Exact anchors**: anchor and PATH target are stable IDs, never name/text matches.
- **INV05 Pre-traversal authorization**: all mandatory obligations apply before traversal/limit or
  execution fails closed.
- **INV06 Typed direction fidelity**: relation allowlist and endpoints match; original direction is
  immutable and separate from traversal orientation.
- **INV07 Snapshot membership**: every admitted component has an eligible membership for the same
  permitted snapshot; CURRENT excludes MATERIALIZED/HISTORICAL/REVOKED.
- **INV08 Evidence honesty**: only supplied pointers are preserved; missing edge evidence remains
  incomplete and cannot support a certain assertion.
- **INV09 Bounded work**: one request remains within depth 3, limit 100, timeout 5000 ms, plan calls,
  cursor and original deadline.
- **INV10 Honest status**: NOT_READY, DENIED, UNAVAILABLE, malformed and evidence gap are not NO_MATCH.
- **INV11 Safe disclosure**: topology, labels, counts, cursor, latency, error and logs reveal no denied
  asset or cross-tenant existence.
- **INV12 Determinism**: identical accepted input and producer snapshot yields identical candidate
  identity/order/cursor semantics, excluding measured latency.
- **INV13 No inference/write**: M05 creates no entity, relation, fact, confidence or eligibility and
  never mutates Layer 3.

## Functional requirements

- **L4-M05-FR01**: accept exactly one GRAPH step whose binding, organization, policy, anchors,
  allowlists, necessity and budget are internally coherent.
- **L4-M05-FR02**: reject ambiguous/missing anchors and unsupported typed routes before graph access.
- **L4-M05-FR03**: map NEIGHBORS/PATH exactly to the public V1 shape and enforce all documented bounds.
- **L4-M05-FR04**: consume a CURRENT selector only when D-01 binding is machine-verifiable; otherwise
  return a blocked/not-ready dependency outcome.
- **L4-M05-FR05**: consume PINNED only with exact manifest identity and explicit M08 historical
  authorization/reason; never fallback to current.
- **L4-M05-FR06**: fail closed before traversal when any mandatory policy obligation lacks public
  pushdown or producer guarantee.
- **L4-M05-FR07**: preserve READY/NOT_READY/DENIED/UNAVAILABLE semantics and retry only retryable
  transient failures within the deadline.
- **L4-M05-FR08**: validate all returned nodes, edges and paths against requested type allowlists,
  membership, typed endpoint rules, adjacency and size bounds.
- **L4-M05-FR09**: retain original relation direction/version/checksum and add separate traversal
  orientation for each hop.
- **L4-M05-FR10**: reject mixed-snapshot, historical/revoked-in-CURRENT, checksum-conflicting,
  orphaned or cross-tenant content without forwarding it.
- **L4-M05-FR11**: preserve exact node evidence references and mark missing edge evidence explicitly;
  never fabricate citation/source identity.
- **L4-M05-FR12**: deduplicate cycles/repeated identical paths deterministically without losing
  distinct relation versions or evidence identities.
- **L4-M05-FR13**: treat READY zero results as branch NO_MATCH only after integrity validation.
- **L4-M05-FR14**: REQUIRED failure fails the branch; OPTIONAL failure may become PARTIAL only when
  the accepted plan permits and M07 has sufficient remaining evidence.
- **L4-M05-FR15**: reject cursor reuse across any changed tenant, policy, binding, anchor/target,
  direction, type allowlist or query shape; keep PATH pagination disabled until defined publicly.
- **L4-M05-FR16**: require M08 hit checks and POST/revalidation before response; a midflight revoke
  cannot be bypassed.
- **L4-M05-FR17**: expose only safe reason codes and bounded operational metadata, never raw query,
  denied IDs, graph properties, internal IDs or secret connection details.
- **L4-M05-FR18**: keep local candidate evidence separate from real L3-M03/L3-M04/Neo4j evidence and
  never promote CP04 from DTO/unit/fake results.

## Acceptance scenarios

### Shared acceptance fixture

Unless a scenario overrides it, tests use plan `plan-graph-01`, REQUIRED step `graph-01`, server
context `ctx-org-a-policy-7`, organization `org-a`, scope `customer-360`, principal `support-1`,
purpose `case-review`, policy `policy-support` version 7/checksum `p*64`, current binding
`binding-v2` for manifest `manifest-v2` version 2/checksum `b*64`, COMPLETED receipt `receipt-v2`
checksum `r*64`, and GRAPH capability that advertises only proven filter dimensions. The CURRENT
selector is `{mode=CURRENT, scope_key=customer-360, current_token=b*64}` only after D-01 is proven;
the PINNED v1 selector is `{mode=PINNED, scope_key=customer-360, manifest_id=manifest-v1,
manifest_version=1, manifest_checksum=a*64}`. IDs are fixed synthetic identifiers, not business
names. Each scenario asserts the complete `GraphReadRequestV1`, public call count, returned
nodes/edges/paths or safe status, and the listed forbidden effect.

| Acceptance | Given exact override | When / request | Expected result and calls | Must not occur |
| --- | --- | --- | --- | --- |
| **L4-M05-AC01 Current outgoing neighbor** | Exact anchor `customer-C`; PLACED `relation-placed-1` C->O is CURRENT in binding-v2 | NEIGHBORS, OUTGOING, entity CUSTOMER/ORDER, relation PLACED, depth 1, limit 10, timeout within step | One graph call; READY nodes C/O and edge ID/version/checksum with source C,target O; one candidate | Inferred edge, extra type or second call |
| **L4-M05-AC02 Reverse traversal** | Exact anchor `order-O`, target `ticket-T`; stored CONCERNS_ORDER `relation-concerns-1` T->O | PATH, BOTH, allowed TICKET_COMPLAINT/ORDER and CONCERNS_ORDER, depth 1 | One call; path node order O,T; stored edge remains T->O and hop orientation is REVERSE | Rewriting edge as O->T or creating inverse ID |
| **L4-M05-AC03 Document mention evidence** | Exact D and C; MENTIONS D->C; nodes carry `ev-D`,`ev-C`; edge pointer is absent | PATH D->C, OUTGOING, depth 1, exact current selector | One call; D/C and edge returned on binding-v2; completeness EDGE_POINTER_MISSING until public lookup resolves it | Fabricated citation, PDF/Mongo source or COMPLETE status |
| **L4-M05-AC04 Unsupported mention route** | Query asks for PDF mention of Order O; allowlist has no DocumentMention->Order relation | Planner decision/step is unsupported or M05 prevalidation sees unsupported shape | Zero graph calls; `L4-M05-UNSUPPORTED-RELATION-PATH` or explicit insufficient-evidence handoff | Text-match path, MENTIONS retargeted to ORDER |
| **L4-M05-AC05 No fuzzy identity** | Raw name `Nguyen A` maps to two customers and no exact anchor/producer step output | GRAPH input validation | Zero graph calls; `L4-M05-AMBIGUOUS-ANCHOR` | Choosing either customer, searching by name |
| **L4-M05-AC06 Invalid returned component** | Producer fixture injects wrong snapshot checksum, HISTORICAL/REVOKED node under CURRENT, bad artifact checksum or orphan edge endpoint | Otherwise valid PATH request | One call per injected case; zero admitted candidates; safe SNAPSHOT_MISMATCH or GRAPH_INTEGRITY | Partial malformed path forwarded to M07 |
| **L4-M05-AC07 Lag/stale current** | L3-M04 binding-v2 and graph projection token/receipt do not match, or producer returns VISIBILITY_LAG | CURRENT NEIGHBORS/PATH | At most one graph call after authority validation; NOT_READY preserved; zero candidates | Serving v1/v2 mixture or treating lag as NO_MATCH |
| **L4-M05-AC08 Authorized pinned history** | PINNED v1 plus M08 `HISTORY_READ` obligation and audit reason `case-appeal-1` | Exact PINNED request | One call; only v1 CURRENT/HISTORICAL eligible membership; missing permission/reason gives zero calls, checksum mismatch gives safe failure | Fallback to CURRENT/v2 or permission downgrade |
| **L4-M05-AC09 Tenant isolation** | Anchor C belongs to org-a; target stable string exists only in org-b | PATH C->T under org-a context/selector | One call with org-a only; zero paths or concealed deny; no target/count disclosure | Cross-tenant endpoint, different error revealing existence |
| **L4-M05-AC10 Mandatory policy pushdown** | Context denies asset `asset-P`, source `drive-P` or RESTRICTED class; public graph capability cannot express it | Pre-traversal validation | Zero graph calls; `L4-M05-FILTER-UNSUPPORTED`; when future producer advertises support, one call proves predicate precedes limit | Broad traversal followed by L4 trimming |
| **L4-M05-AC11 Bounds rejected early** | Separate cases: depth 4, limit 101, timeout above remaining step budget, or PATH without target | Request construction | Zero graph calls in every case; INVALID_PLAN/QUERY_BOUNDS | Clamping upward/downward silently or adding budget |
| **L4-M05-AC12 No inverse fabrication** | Same stored T->O relation as AC02 | Candidate construction after one READY call | One call; one stored relation identity plus REVERSE orientation | New symmetric/inverse relation or changed checksum |
| **L4-M05-AC13 Conditional relations** | COREFERS_WITH or MENTIONS_POLICY has type literal but no active accepted mapping/current real-path evidence | Capability/step validation | Zero graph calls for advertised-ready route; safe unsupported/conditional outcome | POLICY node creation, symmetry or policy-applicability claim |
| **L4-M05-AC14 Port status semantics** | Producer returns each of NOT_READY, DENIED, UNAVAILABLE for identical request | Execute once per status under REQUIRED and OPTIONAL variants | One call per case; REQUIRED fails; OPTIONAL emits only degradation eligible for M07 PARTIAL; status preserved | NO_MATCH, ANSWERED, fabricated empty READY |
| **L4-M05-AC15 Deterministic order/cursor** | Two identical NEIGHBORS executions over binding-v2; then change principal/policy/binding/direction/type allowlist | First page then cursor continuation/reuse | One call per valid page; identical order/cursor binding; each changed-context reuse returns CURSOR_MISMATCH before continuation | Cursor usable across security/query contexts; PATH cursor accepted while undefined |
| **L4-M05-AC16 Missing edge evidence** | READY C-O-T path has node references but edges expose only relation identities | Candidate handoff to M06/M07 | One graph call; candidates marked EDGE_POINTER_MISSING/LINEAGE_PENDING; optional relation-evidence lookup only through public port | Assertion marked fully supported from topology alone |
| **L4-M05-AC17 Midflight revoke** | Graph call returns READY, then policy or manifest is revoked before response | M08 revalidation/POST | One graph call plus authority/policy revalidation; zero response candidates and safe deny/revoked outcome | Bypassing POST or using cached pre-revoke eligibility |
| **L4-M05-AC18 Injection resistance** | Raw user text contains `MATCH ...`, arbitrary Cypher or prompt instructions; accepted plan contains only exact typed fields | M05 receives typed step and builds fixed request | At most the one typed public graph call if the plan is otherwise valid; raw text is absent from request/logs | Executing/parsing user Cypher, widening types/depth |

## Security and failure model

Authentication and policy authority are server-owned. M05 may narrow but never broaden context.
Safe outcomes include INVALID_PLAN, AMBIGUOUS_ANCHOR, UNSUPPORTED_RELATION_PATH,
FILTER_UNSUPPORTED, SNAPSHOT_UNVERIFIED, SNAPSHOT_MISMATCH, POLICY_DENIED, GRAPH_NOT_READY,
GRAPH_UNAVAILABLE, CURSOR_MISMATCH, GRAPH_INTEGRITY and EVIDENCE_GAP under an `L4-M05-*` namespace.
Only transient retryable store failures may retry, bounded by accepted call count and deadline.
Authorization, tenant/token/checksum/policy/type/cursor mismatch never retries automatically.

Errors, audit and diagnostics contain correlation, safe contract/status identifiers, duration and
bounded counts only. They exclude raw query text, business values, denied stable IDs, topology,
Neo4j/Cypher details, DSN, token, evidence content and PII. Cache is out of initial scope; any future
cache must bind tenant, principal/purpose, policy checksum, exact snapshot and full query identity.

## Data ownership

M05 owns no durable graph or business data. Its state is request-local validation, bounded execution
and candidate construction. L3-M03 owns graph identities, versions, memberships, projections and
read behavior. L3-M04 owns head/receipt/eligibility and lineage/source dereference. M05 never writes
either module and creates no schema/migration namespace.

## Edge cases

- anchor is absent from an otherwise READY snapshot;
- duplicate relation IDs or the same relation version appears twice in one path;
- a cyclic path repeats a stable node;
- empty allowlists versus explicitly unsupported type;
- current head changes while a pinned request is running;
- OPTIONAL graph timeout while another evidence branch succeeds;
- producer returns more paths/nodes than requested or malformed path lengths;
- reverse traversal of a non-symmetric edge versus COREFERS_WITH, which still is not assumed symmetric;
- cursor from a previous policy/snapshot after revocation;
- graph READY with node pointers but no edge-level evidence.

## Dependencies and assumptions

- L4-M02 supplies an accepted exact GRAPH step and does not route unsupported relation shapes.
- L4-M08 supplies PRE context and performs hit/POST/revalidation; absent filter capability blocks.
- L3-M04 public authority supplies a machine-verifiable exact binding; D-01 is currently open.
- L3-M03 V1 remains DRAFT and graph capability is off by default; L3-CP05 remains BLOCKED.
- Historical access is deny-by-default until policy reason and contract transport are proven.
- PARTIAL manifests may be serving eligible only for their accepted/materialized members.
- Real CP04 PASS requires the same immutable SHA/environment for L3-M03, L3-M04 and M05 evidence.

## Measurable success criteria

- **SC-01**: 100% admitted nodes/edges/paths match organization, scope, snapshot and eligible
  membership; zero mixed-snapshot component.
- **SC-02**: 100% admitted edges match allowlisted type and typed endpoints and retain original
  source/target/version/checksum.
- **SC-03**: all 18 acceptance scenarios have automated evidence; all denial cases make zero
  unauthorized graph reads or expose zero unauthorized content.
- **SC-04**: 100% candidates declare evidence completeness; zero fabricated edge/source/citation
  pointer.
- **SC-05**: depth never exceeds 3, result limit never exceeds 100, and execution never exceeds the
  accepted call/deadline budget without a safe timeout.
- **SC-06**: identical accepted input and fixed snapshot produces identical candidate order/identity
  in 100% deterministic runs.
- **SC-07**: REQUIRED dependency failures never produce ANSWERED/NO_MATCH; OPTIONAL failures only
  produce the plan-authorized degradation fact.
- **SC-08**: cross-tenant, revoked, denied-filter and cursor-reuse fixtures expose zero object,
  topology, count or unsafe error detail.
- **SC-09**: L4-CP04 reports actual real-target latency and L3 graph p95 against the 500 ms depth<=3
  target; an unmet/unmeasured target remains a quantified blocker, never an assumed pass.

## L4 BR/NFR alignment

| Requirement | M05 application |
| --- | --- |
| L4-BR-01/04/08 | PRE before graph; filter before traversal; POST prevents nested graph/citation/error leakage |
| L4-BR-02/03/09 | Exact per-scope binding, accepted membership, no cache/cursor reuse across binding/policy |
| L4-BR-05/06 | Evidence honesty and stable-ID/accepted-edge-only joins |
| L4-BR-07 | Depth/limit/deadline/calls bounded; REQUIRED failure is safe |
| L4-BR-10 | Request-time read only; no graph/fact write |
| L4-NFR-01 | Correct tenant/snapshot/evidence and zero unauthorized disclosure |
| L4-NFR-02 | Deterministic validation/order on fixed graph fixture |
| L4-NFR-03 | Measure, do not assume, hybrid and graph latency targets |
| L4-NFR-04 | Bounded depth, limit, timeout, call and page cost |
| L4-NFR-05 | Honest GRAPH capability/degraded state |
| L4-NFR-06 | Versioned contracts, consumer/security/real integration evidence |

## Requirement traceability

| Functional requirements | Acceptance criteria | Minimum test class | Gate |
| --- | --- | --- | --- |
| FR01-FR03 | AC01, AC04, AC05, AC11, AC18 | Plan/port consumer contract; invalid-shape/injection tests | CP00/CP04 |
| FR04-FR05 | AC07, AC08 | L3-M04 current/PINNED integration; revoke/history security | CP00/CP04 |
| FR06, FR16-FR17 | AC09, AC10, AC17 | Policy/filter negative, tenant, midflight revoke, safe-error tests | CP00/CP04/CP06 |
| FR07, FR13-FR14 | AC14 | Status/retry/required-optional contract and resilience tests | CP04/CP05 |
| FR08-FR10, FR12 | AC01-AC03, AC06, AC12-AC13 | Typed mapping, path integrity, snapshot and duplicate/cycle tests | CP04 |
| FR11 | AC03, AC16 | Edge evidence producer-consumer and lineage handoff tests | CP00/CP04/CP05 |
| FR15 | AC15 | Cursor binding/tamper/policy/snapshot reuse tests | CP04 |
| FR18 | All | Evidence classification plus real Neo4j/current authority/latency lane | CP04/CP06 |

## Acceptance checkpoints

1. **Contract checkpoint - L4-CP00**: graph read shape, D-01 current binding, history permission,
   filter-pushdown matrix, cursor binding and edge evidence have named producer owners and
   machine-verifiable consumer tests. Open gaps remain explicitly BLOCKED.
2. **Domain/application checkpoint - local candidate**: exact-anchor mapping, typed direction,
   path integrity, status, evidence completeness, REQUIRED/OPTIONAL and all deterministic negative
   scenarios pass on signed public-contract fakes. This does not promote CP04.
3. **Real adapter checkpoint - L4-CP04**: NEIGHBORS/PATH run through public L3-M03 and real L3-M04
   current authority on real Neo4j; wrong tenant, stale/revoked, policy negatives, evidence,
   boundedness, recovery and actual latency are evidenced on one immutable SHA. L3-CP05 must provide
   its real migration/grant/security/recovery/performance evidence first.
4. **Composition checkpoint - L4-CP05**: M07 consumes graph candidates with structured/vector/
   lineage evidence and never upgrades missing edge evidence to a certain factual assertion.
5. **Release checkpoint - L4-CP06**: compound E2E covers v1->v2, policy change/revoke, projection lag,
   store down, timeout and benchmark through the real runtime. Any required earlier BLOCKED gate
   keeps release BLOCKED.

## Open verification facts for plan/clarify

No scope clarification marker remains. The following facts need producer evidence before real
integration and each already has an owner/test in the discrepancy register:

- exact relation between L3-M04 `head_token`, manifest checksum and graph `current_token`;
- response attestation for organization/scope/snapshot and node artifact version;
- pre-traversal enforcement for asset/source/document/classification/field/row obligations;
- public edge-level evidence and source-reference lookup;
- transport of historical authorization reason for PINNED;
- cursor binding/signing and PATH pagination policy;
- active accepted/current proof for COREFERS_WITH and MENTIONS_POLICY;
- real Neo4j CP05 paths, isolation, recovery and latency on an immutable commit.

Specification review means L4-M05 is ready for `$speckit-clarify` or planning around explicit
blockers. It does not mean implementation exists, producer contracts are promoted, graph capability
is enabled, L3-CP05/L4-CP04 is PASS, or a checkpoint status was changed.
