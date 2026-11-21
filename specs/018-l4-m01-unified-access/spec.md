# Module Specification: L4-M01 - Unified Data & Knowledge Access API

**Status**: DRAFT
**Owner**: Layer 4 M01
**Boundary**: Layer 4 - Governed Knowledge & Data Access
**Date**: 2026-11-21
**Source baseline**: repository `main` at `d6b22672ce6507909dcd849433b5f59c9a441020`

## Purpose and outcomes

L4-M01 owns the single governed ingress and public response boundary for verified applications and
agents that query published business data or knowledge. It accepts and validates a versioned query,
uses only server-verified identity and authorization context, coordinates the Layer 4 application
use case in a fail-closed order, and returns a versioned response whose policy decision, snapshot
bindings, evidence, masking, status, warnings and errors are observable and safe.

The problem is not merely to expose search. A request can span structured facts, document chunks,
typed graph paths and lineage while policies or current manifests change during execution. M01 must
prevent an apparently complete answer when a required dependency, authorization decision, snapshot
or evidence chain is missing. It must not become the owner of policy, planning, retrieval, evidence
composition or Layer 3 state.

### User stories

1. As a verified business application, I can submit an exact customer, order or ticket query and
   receive facts and citations bound to the permitted published snapshot so that I can use the
   result without guessing its provenance.
2. As a verified agent, I can request structured, lexical, dense, hybrid, graph or lineage access
   through one contract and receive an honest status when a mode is unavailable, ambiguous or
   insufficiently evidenced.
3. As a security or audit reviewer, I can prove that authorization happened before any Layer 3
   read, that post-policy checks happened before response release, and that logs and errors did not
   disclose raw query or business content.
4. As an operator, I can see truthful per-capability readiness and dependency failure outcomes so
   that a DRAFT, BLOCKED or degraded path is never advertised as a working business query path.

## Baseline, evidence classification and discrepancies

### Verified at the source baseline

- The repository HEAD is `d6b22672ce6507909dcd849433b5f59c9a441020`, not the Layer 4 process
  baseline `46515535f97e282c22305f8c515850cb2c900a04`.
- L3-M01, L3-M02 and L3-M03 expose DRAFT V1 read contracts. L3-M04 now exposes V1 head,
  receipt, lineage, status and store-visibility contracts and executable local source.
- A thin `data_platform.layer4.metadata_lineage` consumer reads L3-M04 public head and lineage
  contracts. It is not L4-M01, has no public ingress, and does not prove the Layer 4 lifecycle.
- The management V2 surface has a `TrustedPrincipal` installed by server middleware for its own
  route family. The local bearer mechanism is a development adapter, not a reusable, accepted L4
  verified-principal contract and not proof of OIDC/Keycloak integration.
- The Layer 3 contract registry marks every L3 read contract needed by Layer 4 as DRAFT. The latest
  checkpoint record still has L3-CP00 through L3-CP06 BLOCKED or DRAFT because real-target,
  immutable-commit and full-gate evidence is missing.

### Proposed by the Layer 4 design, not yet implemented as M01 capability

- `KnowledgeQueryV1`, `GovernedKnowledgeResponseV1`, `SafeErrorV1`, `SnapshotBindingV1`, the
  proposed `POST /api/knowledge/v1/query`, internal transport and MCP transport.
- The L4-M08 policy decision/context contract, L4-M02 plan, L4-M03 through M06 retrieval result
  contracts, L4-M07 composed-evidence contract, and the M01 audit sink contract.
- Runtime capability flags `CURATED`, `VECTOR`, `GRAPH`, `LINEAGE` and `POLICY` as an integrated
  Layer 4 readiness view.

### Recorded discrepancies

| ID | Evidence mismatch | Impact on L4-M01 | Owner |
| --- | --- | --- | --- |
| DISC-01 | The Layer 4 design baseline says Layer 3/4 packages were absent; current HEAD contains all four Layer 3 module sources and a thin Layer 4 lineage consumer. | Code presence may be used for contract analysis, but it must not be reported as accepted runtime availability. | L3 owners and L4-M01 |
| DISC-02 | `docs/module-status.md` still says L3-M02/M03/M04 are not implemented and Layer 4 has no implementation. | The document is stale for source presence; the contract registry/checkpoints remain authoritative for maturity until refreshed with evidence. | Documentation owner and L3 checkpoint owner |
| DISC-03 | L3-M04 `HeadReadResultV1.head_token` permits an opaque value up to 4096 characters, while L3-M03 `GraphSnapshotSelectorV1.current_token` requires a SHA-256 value and omits receipt identity. | M01 cannot claim one snapshot binding is directly consumable by every read port; an owner-approved compatibility decision is required. | L3-M03, L3-M04 and L4-M01 |
| DISC-04 | Curated/vector CURRENT selectors carry manifest, receipt and projection versions; graph CURRENT carries only a current token; lineage has another selector shape. | The per-scope no-mixed-version invariant is blocked from real integration until producer/consumer tests prove a common binding or safe adapter. | L3-M01 through M04 and L4 retriever owners |
| DISC-05 | A management-only verified principal exists, but no public L4 verified-principal contract or L4-M08 policy decision authority exists. | CP01 can use signed fakes/fixtures only; business content and runtime capability must remain disabled. | Security/platform identity, L4-M08 and Layer 5 policy owner |
| DISC-06 | Existing public errors use both the shared underscore-code `ErrorEnvelope` convention and L3 hyphenated safe codes; Layer 4 documentation proposes another `SafeErrorV1`. | M01 must not invent a silently incompatible error family; code grammar and transport mapping require a compatibility decision. | Shared contracts and L4-M01 |

## Scope

### In scope

- Versioned public request, response and safe-error semantics for one governed query use case.
- Ingress validation, verified-principal consumption, organization comparison, request and
  correlation identity, deadline and bounded request controls.
- Orchestration order across M08 PRE, L3-M04 snapshot resolution, M02 planning, M03-M06 retrieval,
  M08 hit checks, M07 composition, M08 POST/revalidation, audit metadata and public mapping.
- Per-scope snapshot binding and prevention of mixed manifest versions within a scope.
- Mapping of required/optional dependency outcomes to honest response statuses or safe errors.
- Evidence/citation-preserving response projection, masking enforcement at the boundary,
  pagination/cursor binding, capability reporting and transport parity.
- Contract, unit, integration, security, race, API and checkpoint acceptance requirements owned by
  M01.

### Out of scope

- Policy authoring, policy administration or deciding PRE/POST obligations; owned by L4-M08 and the
  Layer 5 policy authority.
- Intent classification, retrieval-plan construction, modality choice or required/optional branch
  decisions; owned by L4-M02.
- Store access and retrieval algorithms; owned by L4-M03 through M06 and Layer 3 public ports.
- Evidence composition, assertion support, conflict resolution or citation creation; owned by
  L4-M07.
- Direct SQL, pgvector or graph queries; direct Layer 2 evaluator access; raw PDF/Mongo reads; fact
  extraction; entity resolution; re-embedding; materialization; review; or any Layer 3 write.
- LLM-generated free-form answers, arbitrary SQL/Cypher, new business facts, eligibility, priority
  or SLA decisions.
- A separate feature specification for an endpoint, transport, checkpoint, policy, retriever or
  all of Layer 4.
- Enabling cache or any runtime capability merely by completing this specification.

## Actors and trust boundaries

| Actor or boundary | Trust rule |
| --- | --- |
| External application or agent | Untrusted for organization, roles, scopes, privilege, policy version and authorization. May supply query data and an optional validated correlation ID only. |
| Verified-principal adapter | Server-owned identity source. It must provide principal ID, organization, roles and scopes after credential verification; client declarations cannot widen it. |
| L4-M01 | Owns validation, orchestration and public mapping only. It may narrow client input and propagate trusted context; it may not manufacture policy, plan, evidence or store results. |
| L4-M08 | Sole Layer 4 authority for PRE/POST decision, authorized context, obligations, filtering, masking and policy revalidation. |
| L4-M02 through M07 | Trusted only through reviewed, versioned public contracts and only for each module's ownership. |
| L3-M04 | Public authority for serving head, receipt, eligibility/revocation and lineage. M01 must not replace it with a private table read. |
| L3-M01 through M03 | Read targets consumed through public contracts by their owning L4 retrievers; never directly by an M01 transport. |
| Audit consumer | Receives allowlisted metadata only and applies its own read authorization. Audit is not a data-exfiltration path. |
| Layer 5 policy owner | Owns policy source and administration. M01 consumes a decision/reference through M08, not management internals. |

## Public contracts

| Contract | Producer | Consumers | Version and current status | Compatibility requirement |
| --- | --- | --- | --- | --- |
| Verified principal | Security/platform identity adapter | M01, then M08 | Contract gap; management-local shape exists | Server-owned only; additive V1 after identity-owner review |
| `KnowledgeQueryV1` | M01 | M01 application use case | Proposed DRAFT 1.0 | Reject unknown fields/major versions; additive optional fields require contract tests |
| M08 policy decision and authorized context | L4-M08 backed by Layer 5 or governed PoC seed | M01, M02-M07 | Contract gap | Must bind policy ID/version/checksum, decision reference and obligations |
| L3-M04 head/receipt/eligibility read | L3-M04 | M01 snapshot-resolution step | DRAFT 1.0; source exists | Consumer test must prove CURRENT, revoked, denied, not-ready and token semantics |
| M02 retrieval plan | L4-M02 | M01 | Proposed DRAFT 1.0 | Must classify every branch REQUIRED or OPTIONAL and bind total/sub-deadlines |
| M03-M06 retrieval results | L4-M03-M06 | M01/M07 | Contract gaps at L4; underlying L3 V1 reads are DRAFT | Preserve tenant, scope, snapshot and safe error provenance |
| M07 composed evidence response | L4-M07 | M01 and M08 POST | Proposed DRAFT 1.0 | No unsupported assertion or fabricated citation |
| `GovernedKnowledgeResponseV1` | M01 | Applications, agents and allowed Layer 5 consumers | Proposed DRAFT 1.0 | Additive optional V1 only; semantic changes to status/policy/score/locator require V2 |
| `SafeErrorV1` | M01 | All enabled transports | Proposed DRAFT; grammar unresolved | Stable safe code, retryability and correlation only; transport mapping is tested |
| Audit metadata event | M01 | Authorized audit sink/view | Contract gap | Allowlisted metadata, versioned schema and explicit delivery semantics |
| L3-M01 curated read | L3-M01 | L4-M03 | DRAFT 1.0 | Real producer/consumer acceptance required at CP02 |
| L3-M02 vector search | L3-M02 | L4-M04 | DRAFT 1.0 | Real producer/consumer acceptance required at CP03 |
| L3-M03 graph read | L3-M03 | L4-M05 | DRAFT 1.0 | CURRENT token compatibility must be resolved before CP04 |
| L3-M04 lineage read | L3-M04 | L4-M06 | DRAFT 1.0 | Real producer/consumer acceptance required at CP02 |

## Input contract and validation semantics

`KnowledgeQueryV1` is the proposed logical request independent of transport. It contains:

- `request_id` and optional `correlation_id`; both are non-authoritative trace identifiers.
- `organization_id`, used only to compare with the verified principal and never to establish tenant
  authority.
- `purpose`, validated as an allowlisted purpose and authorized by M08.
- Exactly one of `text_query` or `structured_query`, represented as a tagged union. Empty or
  whitespace-only query content is invalid.
- `query_mode`: `AUTO`, `STRUCTURED`, `LEXICAL`, `DENSE`, `HYBRID`, `GRAPH` or `LINEAGE`; payload
  and mode must be compatible.
- Non-empty `scope_keys` with no duplicates and all scopes belonging to the verified organization.
- `filters` that may only narrow the M08-authorized context and must use an allowlisted field and
  operator vocabulary.
- `snapshot_selector`: `CURRENT` or `PINNED`. PINNED requires exact manifest identity, version and
  checksum per scope and never silently falls back to CURRENT.
- `top_k` from 1 through 20, `page_size` from 1 through 100, optional opaque `cursor`, and a total
  `deadline` that has not expired and does not exceed the configured request budget.

Invalid field combinations, malformed IDs, forged or cross-context cursor, expired deadline,
unsupported filter, unknown major version, oversize request or budget excess fail before planning or
retrieval. Exact limits for query bytes, scope count, maximum deadline, response bytes and rate/quota
remain open owner decisions and must be contract constants before CP01 is READY.

## Output and error semantics

`GovernedKnowledgeResponseV1` contains the request and correlation IDs, policy decision reference
and version, one snapshot binding per requested scope, an outcome status, typed facts/chunks/paths,
evidence and citations attached to the exact supported result, masked-field declarations, safe coded
warnings and an opaque next cursor when another page is available.

| Status | Required meaning |
| --- | --- |
| `ANSWERED` | Every required plan branch succeeded, every returned assertion has required support, POST/revalidation allows release, and no required content is missing. |
| `PARTIAL` | At least one OPTIONAL branch failed or timed out, the remaining plan and evidence permit a useful bounded result, and safe warnings identify the missing modality. A REQUIRED failure can never produce this status unless M02 had classified that branch OPTIONAL before execution. |
| `NO_MATCH` | All required searches completed successfully on the permitted pinned snapshots and produced no eligible result. This is not an evidence failure. |
| `INSUFFICIENT_EVIDENCE` | Candidate content exists or a conclusion was requested, but mandatory support/citation is absent, incomplete, revoked or unusable. No confident assertion is emitted. |
| `NEEDS_DISAMBIGUATION` | The authorized query cannot identify one safe bounded target or plan without additional user input. M01 does not choose an entity by name similarity. |

The proposed transport mapping is 400/422 for invalid requests, 401 for no verified principal, 403
for explicit denial, 404 where cross-tenant/resource concealment is required, 409 for a stale
explicit pin, 424 or 503 for dependency failure, and 504 for total deadline exhaustion. The final
mapping and safe-code grammar must be reconciled with existing shared contracts before contract
acceptance. Errors and warnings must not reveal resource existence, token, raw request/query,
business values, sensitive locator, internal endpoint, query language, stack trace or DSN.

## Request lifecycle

The following order is observable and mandatory:

1. Parse and validate the public request, establish or validate request/correlation IDs, and reject
   an already-expired or over-budget deadline.
2. Obtain the verified principal from the server-owned adapter and compare the client organization
   without accepting client roles, scopes or privilege.
3. Call L4-M08 PRE. A DENY, missing policy, stale policy or unsupported mandatory filter stops the
   request with zero Layer 3 head/store calls.
4. Resolve and pin an eligible L3-M04 head/receipt/manifest for each authorized scope through a
   public contract.
5. Call L4-M02 to create a bounded plan with REQUIRED/OPTIONAL classification and sub-budgets.
6. Dispatch only planned L4-M03/M04/M05/M06 branches through their public contracts, preserving the
   same authorized context, correlation ID, deadline and per-scope snapshot binding.
7. Apply M08 hit checks before join, ranking or truncation wherever the policy contract requires.
8. Pass only eligible results to L4-M07 for evidence composition.
9. Apply M08 POST masking/filtering over facts, chunks, paths, citations, warnings, debug fields,
   error projections and cursor material.
10. Revalidate revocation, serving eligibility and policy as the approved contract requires. If a
    pin is no longer eligible, fail closed or retry the entire request once within the total budget;
    never patch one branch with a new head.
11. Emit allowlisted audit metadata under the decided audit-failure rule.
12. Map the final domain outcome to the versioned public response or safe error.

## Domain invariants

- **L4-BR-01**: PRE authorization completes before any head resolution or Layer 3 store call.
- **L4-BR-02**: each `(organization, scope)` uses exactly one manifest ID/version/checksum/receipt
  binding per attempt; one response never mixes v1 and v2 within a scope.
- **L4-BR-03**: only serving-eligible published membership with completed receipt can appear;
  omitted PARTIAL entries and revoked content do not appear as published results.
- **L4-BR-04**: required tenant/scope/asset/source/field/classification filters apply before top-k,
  path expansion or truncation; POST is not a substitute for pre-filtering.
- **L4-BR-05**: every factual assertion has exact, permitted evidence/citation or yields
  `INSUFFICIENT_EVIDENCE`.
- **L4-BR-06**: joins use stable IDs and accepted typed edges only; M01 never joins by fuzzy name.
- **L4-BR-07**: top-k, page, depth, fan-out and deadline are finite; required failure never becomes
  an apparently complete answer.
- **L4-BR-08**: masked content cannot reappear in facts, snippets, graph labels, citations, warnings,
  errors, audit or cursor material.
- **L4-BR-09**: no cache is assumed. A future cache requires tenant/principal/purpose/policy
  checksum/snapshot/profile/filter isolation plus proven revocation invalidation.
- **L4-BR-10**: M01 owns no business fact, vector, graph or current-head truth and writes none to
  Layer 3.
- Correlation ID is trace data only and is never identity or authorization.
- A retry preserves public semantics and re-executes the whole snapshot-bound use case; it does not
  merge responses from multiple attempts.

## Functional requirements

- **L4-M01-FR01 - Versioned ingress**: M01 shall accept only the declared `KnowledgeQueryV1` major
  version and shall reject unknown fields or invalid tagged-union combinations before any
  dependency call. Traces: L4-BR-07, L4-NFR-06; gate L4-CP01.
- **L4-M01-FR02 - Bounded validation**: M01 shall enforce `top_k` 1-20, `page_size` 1-100, a
  non-expired bounded deadline, finite scope/query/response limits and allowlisted filters, returning
  a stable validation or budget code without executing an unbounded query. Traces: L4-BR-07,
  L4-NFR-04; gates L4-CP01 and L4-CP06.
- **L4-M01-FR03 - Trusted identity**: M01 shall use only a server-verified principal for principal,
  organization, roles and scopes; client declarations may not increase authority. Organization
  mismatch shall follow the approved concealment rule. Traces: L4-BR-01/08, L4-NFR-01; gate
  L4-CP01.
- **L4-M01-FR04 - Trace and deadline continuity**: M01 shall establish one request ID, one validated
  correlation ID and one total deadline and propagate them unchanged to every authorized step.
  Traces: L4-BR-07, L4-NFR-02; gates L4-CP01/02.
- **L4-M01-FR05 - PRE ordering**: M01 shall complete M08 PRE and receive an authorized context before
  resolving any head or calling any Layer 3 read; DENY or unusable policy shall produce zero such
  calls. Traces: L4-BR-01/04/08; gate L4-CP01.
- **L4-M01-FR06 - Per-scope snapshot pinning**: after PRE, M01 shall obtain a serving-eligible
  L3-M04 binding for every authorized scope, preserve each binding separately, and reject wrong
  organization/checksum, incomplete receipt, revoked pin or policy-disallowed explicit history.
  Traces: L4-BR-02/03; gate L4-CP02.
- **L4-M01-FR07 - Owned orchestration only**: M01 shall coordinate M02 through M08 through versioned
  public contracts and shall never directly query Layer 3 stores, Layer 2 evaluators, source systems
  or another module's internal type. Traces: L4-BR-10, L4-NFR-06; gates L4-CP01/02/06.
- **L4-M01-FR08 - Planned branch execution**: M01 shall execute only M02-declared branches and shall
  preserve their REQUIRED/OPTIONAL classification, dependency order and sub-budget. Traces:
  L4-BR-07; gates L4-CP02/03/04.
- **L4-M01-FR09 - Cancellation and timeout**: when the total deadline expires, M01 shall stop or
  ignore late branch output, propagate cancellation where supported, prevent post-deadline release,
  and return an honest deadline outcome. Traces: L4-BR-07, L4-NFR-04; gates L4-CP01/06.
- **L4-M01-FR10 - Midflight revalidation**: before release, M01 shall invoke the approved M08 and
  L3-M04 revalidation semantics; revoked or newly denied content fails closed. A bounded retry, if
  allowed, reruns the whole request on one new binding set. Traces: L4-BR-01/02/03/08; gates
  L4-CP02/06.
- **L4-M01-FR11 - Honest status projection**: M01 shall map composed outcomes to exactly one of
  `ANSWERED`, `PARTIAL`, `NO_MATCH`, `INSUFFICIENT_EVIDENCE` or `NEEDS_DISAMBIGUATION` using the
  definitions in this specification. Traces: L4-BR-05/07, L4-NFR-01/02; gates L4-CP02/05.
- **L4-M01-FR12 - Evidence-preserving response**: M01 shall preserve typed result-to-evidence and
  citation associations supplied by M07 and shall not create an assertion, citation or confidence
  value when M07 does not supply support. Traces: L4-BR-05/06, L4-NFR-01; gates L4-CP02/05.
- **L4-M01-FR13 - Boundary masking**: M01 shall release only the M08 POST-approved projection and
  shall test that no masked value survives in nested facts, snippets, graph labels, citations,
  warnings, errors, audit or cursor material. Traces: L4-BR-04/08, L4-NFR-01; gates L4-CP01/05/06.
- **L4-M01-FR14 - Safe errors**: M01 shall emit a versioned error with stable safe code,
  retryability and correlation identity and shall apply one tested transport mapping without
  leaking protected or internal data. Traces: L4-BR-01/08, L4-NFR-06; gate L4-CP01.
- **L4-M01-FR15 - Bound cursor**: M01 shall accept and issue only opaque tamper-evident cursors bound
  at minimum to organization, effective principal/purpose, policy checksum, complete snapshot set,
  query shape and page position; cross-binding reuse is rejected before result composition. Traces:
  L4-BR-02/08/09, L4-NFR-02; gates L4-CP01/02.
- **L4-M01-FR16 - Safe audit boundary**: M01 shall emit only allowlisted audit metadata: request and
  correlation IDs, principal ID, organization, purpose, policy decision reference, manifest pins,
  modality, safe asset IDs, outcome, duration, mask count and denial reason code. It shall never
  emit tokens, secrets, raw query, vector, excerpt, business value or unmasked data. Traces:
  L4-BR-08, L4-NFR-01; gates L4-CP01/06.
- **L4-M01-FR17 - Truthful capability**: M01 shall advertise `CURATED`, `VECTOR`, `GRAPH`, `LINEAGE`
  and `POLICY` only from verified dependency and contract state, distinguish unavailable from
  degraded optional capability, and keep business ingress disabled when mandatory gates are not
  satisfied. Traces: L4-NFR-05/06; gates L4-CP00/01/06.
- **L4-M01-FR18 - Transport parity**: every enabled REST, internal or MCP adapter shall invoke the
  same M01 application use case with the same verified-principal, PRE/POST, snapshot, status, error
  and audit rules; no adapter may call a store directly. Traces: L4-BR-01/08/10, L4-NFR-06; gates
  L4-CP01/06.
- **L4-M01-FR19 - Compatibility**: additive optional V1 changes require producer/consumer contract
  tests; any semantic change to status, policy reference, score or locator requires a new major
  contract and an explicit migration/compatibility decision. Traces: L4-NFR-06; gates L4-CP00/06.
- **L4-M01-FR20 - Deterministic boundary**: with the same request fixture, policy, snapshot bindings
  and dependency outputs, M01 shall produce the same schema, status, ordering rules, warning codes
  and error mapping. Approximate retrieval rank variance remains owned and tested by the retriever.
  Traces: L4-NFR-02; gates L4-CP01/02/06.

## Data ownership

M01 owns no durable business dataset and no Layer 3 schema. It owns only its versioned public DTO
definitions, boundary rules and ephemeral request orchestration state. Request content must not be
persisted by default. Any operational persistence for idempotency, cursor or audit delivery requires
an explicit owner, retention, encryption, tenant isolation and deletion rule in the implementation
plan; it does not grant M01 authority over facts, policy or manifests.

## Security, failure and audit model

- Fail closed for absent/invalid principal, policy, mandatory filter capability, snapshot,
  revocation check, required dependency or POST decision.
- Do not retry authorization, tenant, checksum, cursor, explicit-pin or policy mismatch. Only
  transient read failures may use a bounded retry inside the original total deadline.
- A required branch failure returns a non-complete response or safe dependency error, never
  `ANSWERED`. An optional branch failure may yield `PARTIAL` only when the precomputed plan and
  remaining evidence permit it.
- Late output from a timed-out/cancelled branch is discarded and cannot update the public outcome.
- Audit delivery failure follows the unresolved owner decision in OQ-04; regardless of that choice,
  the error path must not include protected content and a denied request must not become a resource
  enumeration oracle.
- Rate, quota, page, response and deadline controls are finite and apply before expensive work.
- Cache is disabled by assumption until isolation and revocation invalidation are proven.

## Dependencies and capability gates

| Dependency | Actual HEAD status | Required gate for M01 |
| --- | --- | --- |
| Verified principal | Management-local implementation exists; reusable L4 contract absent | CP01 contract plus negative spoof tests |
| L4-M08 PRE/POST | Not implemented/registered | CP01 signed fake may prove M01 locally; business content remains disabled |
| L3-M04 head/receipt/lineage | Source and DRAFT V1 contracts exist; L3-CP02/06 blocked | CP02 requires real producer/consumer and current receipt evidence |
| L4-M02 plan | Proposed only | Required for business branch execution at CP02+ |
| L4-M03 curated retrieval | Proposed; underlying L3-M01 read is DRAFT/CP03 blocked | CP02 real vertical slice |
| L4-M04 vector retrieval | Proposed; underlying L3-M02 read is DRAFT/CP04 blocked | CP03 only; not advertised earlier |
| L4-M05 graph retrieval | Proposed; underlying L3-M03 read is DRAFT/CP05 blocked | CP04 only; token mismatch resolved first |
| L4-M06 lineage retrieval | Proposed; underlying L3-M04 lineage is DRAFT | CP02 real vertical slice |
| L4-M07 composition | Proposed only | Minimal CP02 evidence binding; complete CP05 semantics |
| Audit sink | No accepted L4 contract | CP01 schema/fake and CP06 operational evidence |

L4-CP01 is the M01 ingress/M08 PRE/POST candidate gate on fixtures/fakes and must not return
business content. L4-CP02 is the first gate for a real structured plus lineage business response.
L4-CP06 is the full transport, security, quality and performance release gate. A passing unit/fake
lane is recorded as `local candidate PASS; integration BLOCKED` when its real dependency remains
DRAFT or BLOCKED.

## Acceptance scenarios

Each scenario states what is observable at the M01 boundary, which dependency calls are allowed,
the test class and the earliest checkpoint that can accept it.

### L4-M01-AC01 - Anonymous request

**Given** no server-verified principal, **when** any query is submitted, **then** M01 returns the
versioned unauthenticated error, reveals no tenant or asset existence, and records safe denial
metadata. Observable proof: zero M08 policy decision beyond authentication, zero L3 head/store
calls and no business response. Test: API contract plus security spy. Gate: L4-CP01.

### L4-M01-AC02 - Forged client authority

**Given** a client supplies a different organization, role, scope or purpose in headers/body,
**when** M01 builds the request context, **then** only the server principal and M08 decision are
effective and no supplied claim increases access. Observable proof: same denial/result as the
verified authority and no widened dependency request. Test: security parameter matrix. Gate:
L4-CP01.

### L4-M01-AC03 - PRE deny or unusable policy

**Given** M08 PRE returns DENY or the policy is absent/stale, **when** M01 orchestrates the query,
**then** it emits a safe denial/policy error and safe audit metadata. Observable proof: zero
L3-M04 head calls, zero L3 store calls and no resource-identifying fields. Test: unit orchestration
spy plus API security test. Gate: L4-CP01.

### L4-M01-AC04 - Valid governed response

**Given** a valid request, verified principal, allowed policy and ready dependencies, **when** the
use case completes, **then** M01 returns V1 with request/correlation IDs, policy version/reference,
per-scope manifest pins, honest status and owner-supplied evidence. Observable proof: PRE precedes
head/read, POST precedes release, and M01 creates no evidence. Test: contract plus integration trace.
Earliest gate: L4-CP02.

### L4-M01-AC05 - Two scopes

**Given** two authorized scopes in one organization, **when** both are queried, **then** each scope
has its own exact binding and every returned hit/evidence association names the correct binding.
Observable proof: no hit is reassigned across manifests. Test: integration fixture and response
invariant test. Gate: L4-CP02.

### L4-M01-AC06 - Current head changes midflight

**Given** a scope head moves from v1 to v2 after v1 is pinned, **when** the request continues,
**then** all v1 branches may complete only while v1 remains eligible; otherwise the whole request
fails closed or retries on a complete v2 binding set. Observable proof: no response mixes v1/v2 and
no single branch is patched. Test: concurrency/race integration. Gate: L4-CP02.

### L4-M01-AC07 - Invalid explicit pin

**Given** a PINNED selector has wrong checksum, wrong organization or no historical policy grant,
**when** it is validated, **then** M01 refuses it safely and never falls back to CURRENT. Observable
proof: no retrieval call using a replacement snapshot. Test: contract/security integration. Gate:
L4-CP02.

### L4-M01-AC08 - Ineligible publication state

**Given** a receipt is not completed, the manifest is revoked or an entry is omitted from a PARTIAL
manifest, **when** M01 resolves or revalidates the snapshot, **then** the ineligible item is not
returned as published content. Observable proof: safe not-ready/revoked outcome and zero composed
result from the omitted item. Test: producer/consumer plus integration fixture. Gate: L4-CP02.

### L4-M01-AC09 - Policy changes before release

**Given** policy is revoked or changed after PRE and before response release, **when** POST or the
approved revalidation runs, **then** M01 blocks content no longer allowed. Observable proof: no
public body, error, audit or cursor contains the denied value. Test: race/security integration. Gate:
L4-CP01 on fake; L4-CP06 on real authority.

### L4-M01-AC10 - Required versus optional dependency failure

**Given** one planned branch is down or times out, **when** it is REQUIRED, **then** M01 never emits
`ANSWERED`; **when** it is OPTIONAL, **then** `PARTIAL` is allowed only if the remaining composed
evidence is valid and a safe warning identifies the missing modality. Observable proof: plan
classification and call outcome are present in the trace. Test: orchestration failure matrix. Earliest
gate: L4-CP02; complete across modalities at L4-CP05.

### L4-M01-AC11 - Missing support

**Given** a proposed result lacks mandatory support or citation, **when** M07 returns the evidence
gap, **then** M01 emits `INSUFFICIENT_EVIDENCE` and no confident assertion or invented citation.
Observable proof: result/evidence association is absent and status is stable. Test: contract and
composer-integration test; M01 does not test M07's internal algorithm. Gate: L4-CP02/05.

### L4-M01-AC12 - Nested masking

**Given** M08 masks a field copied into a fact, snippet, graph label or citation, **when** POST
completes, **then** no forbidden copy remains in response, safe error, audit or cursor material.
Observable proof: canary scan returns zero matches. Test: security regression across nested DTOs.
Gate: L4-CP01 on fake response; L4-CP05/06 on composed response.

### L4-M01-AC13 - Cursor tampering or cross-context reuse

**Given** a cursor is modified or reused under another tenant, principal/purpose, policy or snapshot
set, **when** the next page is requested, **then** M01 rejects it before composition and never mixes
pages. Observable proof: zero retrieval with altered bindings and a stable safe cursor error. Test:
contract, property and security tests. Gate: L4-CP01/02.

### L4-M01-AC14 - Budget violation

**Given** top-k, page size, deadline, query bytes, scope count or response budget exceeds its
contract limit, **when** the request is validated, **then** M01 returns a stable validation/budget
code and creates no unbounded plan/read. Observable proof: zero M02 and L3 calls. Test: boundary and
fuzz tests. Gate: L4-CP01; final operational limits at L4-CP06.

### L4-M01-AC15 - Additional transport parity

**Given** an internal or MCP adapter is enabled, **when** it submits the same logical request,
**then** it uses the same M01 use case, verified principal, PRE/POST, snapshot, audit and status rules
and has no direct store route. Observable proof: architecture test plus identical contract fixture.
Test: adapter contract/security and architecture checks. Gate: L4-CP06; omitted when the transport is
not enabled.

### L4-M01-AC16 - Deterministic replay boundary

**Given** the same request fixture, manifest pins, policy and dependency outputs, **when** M01 is
run again, **then** response schema, status, ordering rule, warnings and boundary decisions are
identical. Observable proof: normalized response diff is empty. Approximate ANN rank variance is
excluded and tested by its retriever. Test: replay/property test. Gate: L4-CP01 for fake boundary;
L4-CP06 for integrated release.

## Edge and race cases

- Client request/correlation IDs collide, are malformed or exceed length; M01 rejects or creates a
  server value without treating them as idempotency or authority.
- One of multiple authorized scopes becomes revoked while another remains current; no partial
  cross-scope patch is allowed unless the plan and public status explicitly define the entire
  response as safe `PARTIAL` and all required bindings remain eligible.
- A dependency returns a hit whose organization, scope, manifest, checksum or receipt differs from
  the request binding; M01 rejects the branch outcome and does not repair it.
- HEAD advances normally but the old pin remains eligible; the attempt can finish on the old pin.
  Revocation or policy loss overrides that rule.
- A branch returns after cancellation or after POST; its data cannot mutate the response.
- `NO_MATCH` from a completed authorized search is distinct from an unauthorized result hidden by
  policy and from an evidence gap.
- All first-ranked candidates are unauthorized; authorized filtering must occur before top-k so
  later permitted candidates are not lost and count/timing does not reveal denied candidates.
- Error, warning, audit and health paths are tested with sensitive canaries because they are public
  leakage surfaces even when the primary body is empty.
- Capability status changes during a request; the request follows its pinned plan and safe failure
  rules, while the next request observes the new capability state.
- Audit sink is slow or unavailable; handling follows OQ-04 inside the total deadline and never
  changes a denied request into an allowed one.

## Assumptions

- The first business vertical slice is exact customer/order/ticket structured retrieval plus
  lineage. Vector and graph modes remain unavailable until their own contracts/checkpoints pass.
- REST `POST /api/knowledge/v1/query` is the first proposed transport. Additional GET, internal or
  MCP transports are excluded from the initial version unless an explicit decision enables them
  with full parity tests.
- Cache is off in the initial version.
- L3-M04 CURRENT is the only permitted serving-head authority. Existing local code is a DRAFT
  dependency until real-target and consumer acceptance evidence exists.
- The specification defines requirements and acceptance only. It does not mark any checkpoint PASS
  or select package/class/storage implementation details.

## Open questions requiring owner decisions

| ID | Decision required | Options to resolve | Owner | Blocking gate |
| --- | --- | --- | --- | --- |
| OQ-01 | What are the exact maximum query bytes, scope count, total deadline, response bytes and per-principal/tenant rate/quota? | Publish V1 constants and boundary codes; benchmark may tighten but not silently relax them. | L4-M01 with platform operations/security | L4-CP01 for schema constants; L4-CP06 for operational values |
| OQ-02 | What public authority supplies policy ID/version/checksum, PRE/POST decision, obligations and midflight revalidation? | Accepted Layer 5 contract, or a versioned server-owned deny-by-default PoC seed with named owner and replacement condition. | L4-M08 and Layer 5 policy owner | L4-CP01 |
| OQ-03 | How is one L3-M04 head binding translated safely to curated, vector, graph and lineage selectors, especially opaque `head_token` versus graph SHA-256 `current_token` and receipt/projection fields? | Align producer contracts or approve a versioned adapter with producer/consumer tests; never use internal DB state. | L3-M01-M04 owners and L4-M01/retriever owners | L4-CP00; real CP02/03/04 |
| OQ-04 | Is audit delivery fail-closed, transactionally buffered, or best-effort for allowed and denied requests, and what is the safe fallback code? | Decide separately for security-required and operational events, with deadline, durability and no-payload rules. | Security/audit platform owner and L4-M01 | L4-CP01/06 |
| OQ-05 | Which safe-error code grammar and envelope is canonical for L4 V1? | Reuse/version the shared envelope or approve L4 `SafeErrorV1`; reconcile underscore and hyphen conventions with compatibility tests. | Shared contracts owner and L4-M01 | L4-CP00/01 |

## Success criteria

- **L4-M01-SC01**: 100% of anonymous, forged-tenant, forged-role/scope/purpose and PRE-denied
  fixtures produce zero L3 head/store calls.
- **L4-M01-SC02**: 100% of returned items in acceptance fixtures match the verified organization,
  exact scope binding and accepted manifest membership; no scope mixes manifest versions.
- **L4-M01-SC03**: 100% of factual assertions either carry permitted support/citation or the
  outcome is `INSUFFICIENT_EVIDENCE`; there are zero invented citations.
- **L4-M01-SC04**: security canary tests find zero prohibited values in responses, warnings, errors,
  audit metadata and cursor material.
- **L4-M01-SC05**: every enabled transport proves the same PRE-before-read and POST-before-release
  order and passes the same logical request/error contract suite.
- **L4-M01-SC06**: tampered and cross-tenant/policy/snapshot cursor fixtures are rejected in 100% of
  cases without mixed-page content.
- **L4-M01-SC07**: deterministic fixtures produce identical M01 schema, status, warning and boundary
  decisions across repeated runs.
- **L4-M01-SC08**: on the locked PoC environment, once CP06 prerequisites exist, structured plus
  lineage requests meet the measured p95 target of at most 1 second and full hybrid requests the
  measured p95 target of at most 3 seconds, with warm/cold, hardware, corpus, policy and manifest
  context recorded. These are unproven release targets, not current claims.
- **L4-M01-SC09**: capability output never marks a mandatory dependency available when its public
  contract or required checkpoint is DRAFT/BLOCKED.

## Acceptance checkpoints

1. **L4-CP00 - Contract and owner**: M01 contracts, discrepancy matrix, dependency versions,
   compatibility decisions and open-question owners are reviewed. No runtime capability is opened.
2. **L4-CP01 - Ingress and policy boundary**: M01 and M08 fakes prove verified principal,
   validation, PRE-before-read, POST-before-release, safe response/error/audit and negative security
   cases. No business content is accepted at this gate.
3. **L4-CP02 - Structured plus lineage vertical slice**: real L3-M01 and L3-M04 producer/consumer
   tests prove current receipt/head, exact pins, structured facts and citations. Until that evidence
   exists, record `local candidate PASS; integration BLOCKED`.
4. **L4-CP03/04/05 - Additional modality and composition gates**: M01 proves honest handling and
   transport projection while the owning retrievers/composer prove vector, graph and compound
   evidence behavior. M01 does not re-test their internal algorithms.
5. **L4-CP06 - Release**: all enabled transports, real dependencies, security negatives,
   deterministic replay, recovery, audit semantics, full quality gates and measured performance are
   evidenced on one immutable release SHA. Any required upstream BLOCKED/DRAFT gate keeps CP06
   BLOCKED.

## Traceability

| Requirement | Acceptance scenarios | Test evidence class | Earliest checkpoint |
| --- | --- | --- | --- |
| L4-M01-FR01, L4-M01-FR02 | L4-M01-AC01, L4-M01-AC03, L4-M01-AC14 | Request schema/contract, boundary/fuzz and zero-call spy | L4-CP01 |
| L4-M01-FR03 | L4-M01-AC01, L4-M01-AC02, L4-M01-AC03 | API security identity/tenant/role matrix | L4-CP01 |
| L4-M01-FR04, L4-M01-FR05 | L4-M01-AC03, L4-M01-AC04 | Orchestration-order unit trace and API integration | L4-CP01 |
| L4-M01-FR06 | L4-M01-AC05, L4-M01-AC06, L4-M01-AC07, L4-M01-AC08, L4-M01-AC09 | L3-M04 producer/consumer, race and snapshot integration | L4-CP02 |
| L4-M01-FR07, L4-M01-FR08 | L4-M01-AC04, L4-M01-AC10, L4-M01-AC15 | Architecture imports, orchestration spy and adapter contract | L4-CP01 locally; L4-CP02+ integrated |
| L4-M01-FR09, L4-M01-FR10 | L4-M01-AC06, L4-M01-AC09, L4-M01-AC10 | Cancellation/deadline and midflight race tests | L4-CP02; L4-CP06 real |
| L4-M01-FR11, L4-M01-FR12 | L4-M01-AC10, L4-M01-AC11, L4-M01-AC16 | Status matrix, M07 consumer contract and replay | L4-CP02/05 |
| L4-M01-FR13 | L4-M01-AC09, L4-M01-AC12 | Nested canary security regression | L4-CP01 fake; L4-CP05/06 integrated |
| L4-M01-FR14 | L4-M01-AC01, L4-M01-AC03, L4-M01-AC07, L4-M01-AC08, L4-M01-AC09, L4-M01-AC10, L4-M01-AC14 | Safe-error schema and transport mapping tests | L4-CP01 |
| L4-M01-FR15 | L4-M01-AC13 | Cursor property/tamper/cross-context security tests | L4-CP01/02 |
| L4-M01-FR16 | L4-M01-AC01, L4-M01-AC03, L4-M01-AC09, L4-M01-AC12 | Audit contract, sink failure and redaction tests | L4-CP01/06 |
| L4-M01-FR17 | L4-M01-AC04, L4-M01-AC10 | Capability contract and dependency-state integration | L4-CP00/06 |
| L4-M01-FR18 | L4-M01-AC15 | Shared fixture across every enabled adapter plus architecture test | L4-CP01/06 |
| L4-M01-FR19 | L4-M01-AC04, L4-M01-AC15 | Producer/consumer compatibility and version rejection tests | L4-CP00/06 |
| L4-M01-FR20 | L4-M01-AC16 | Normalized replay/property comparison | L4-CP01; L4-CP06 real |
