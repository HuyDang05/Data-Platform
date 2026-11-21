# Module Specification: L4-M02 - Retrieval Planner & Router

**Status**: DRAFT
**Owner**: Layer 4 M02
**Boundary**: Layer 4 - Governed Knowledge & Data Access
**Date**: 2026-11-21
**Source baseline**: repository `main` at `d6b22672ce6507909dcd849433b5f59c9a441020`

## Purpose and outcomes

L4-M02 converts one schema-valid `KnowledgeQueryV1`, one server-owned authorization decision,
exact per-scope snapshot bindings, visible capability/profile metadata and the remaining request
budget into one finite, explainable and reproducible planning decision. A successful decision is a
`RetrievalPlanV1`: a dependency-ordered set of allowlisted retrieval steps that tells downstream
Layer 4 modules what evidence to seek without executing retrieval itself.

M02 prevents query text, ambiguous identity, unavailable capabilities or client filters from
becoming broad or unsafe reads. It preserves verified exact anchors, never widens authorization,
never invents graph relationships, and never changes an explicit query mode through silent
fallback. Its output is a plan or an honest non-executable decision, not an answer, hit, citation,
SQL/Cypher statement or HTTP response.

### User stories

1. As a verified business application, I can ask for an exact order, customer or ticket and obtain
   a minimal structured-first plan bound to the permitted published snapshot.
2. As a knowledge consumer, I can request text, graph or lineage evidence and know that every branch
   is supported, authorized, bounded and marked REQUIRED or OPTIONAL for a stated reason.
3. As a user with an ambiguous name, I receive a disambiguation decision rather than a plan that
   guesses an identity.
4. As a security reviewer, I can prove that denied sources never enter a step, candidate set,
   budget or diagnostic and that injected SQL/Cypher or authority-changing instructions remain data.
5. As an integration owner, I can distinguish deterministic fixture evidence from real Layer 3
   integration acceptance and identify the producer contract blocking an unavailable path.

## Scope

### In scope

- Finite deterministic classification of query kind and evidence intent.
- Routing for `AUTO`, `STRUCTURED`, `LEXICAL`, `DENSE`, `HYBRID`, `GRAPH` and `LINEAGE`.
- Selection, order and dependency of `STRUCTURED`, `LEXICAL`, `DENSE`, `GRAPH` and `LINEAGE` steps.
- REQUIRED/OPTIONAL classification and safe failure/degrade semantics.
- Preservation of exact anchors, per-scope bindings, authorized filters, profiles, capabilities,
  deadline and budgets in `RetrievalPlanV1`.
- Decisions for ambiguity, unsupported capability/relation, unusable policy/snapshot, incompatible
  profile and unsatisfiable budget.
- Stable, non-sensitive diagnostics sufficient to test determinism.

### Out of scope

- Authentication, policy decisions, masking and POST checks (L4-M08).
- Public ingress, HTTP mapping, request lifecycle and audit delivery (L4-M01).
- Curated/vector/graph/lineage execution and database connections (L4-M03 through L4-M06).
- Query encoding, lexical analysis, BM25, cosine, RRF, graph traversal, evidence composition and
  citation construction (retrievers and L4-M07).
- Layer 3 head/receipt authority, materialization, storage or accepted relationship production.
- LLM reasoning, natural-language-to-SQL/Cypher, entity resolution, fact extraction, eligibility,
  SLA/priority calculation and all data mutation.

## Glossary

| Term | Meaning |
| --- | --- |
| Intent | A finite M02-owned classification of retrieval/evidence need; not a business decision. |
| Anchor | A typed stable ID already verified or the declared output of a preceding exact structured step; a free-form name is not an anchor. |
| Plan | A versioned immutable result with exact bindings, filters, finite steps, dependencies and budgets; it contains no retrieved business result. |
| Step | One allowlisted retrieval description for one modality/scope, with stable ID, necessity, reason, dependencies, filters, limits and failure behavior. |
| REQUIRED | Absence/failure prevents the requested intent or evidence obligation from being served honestly. |
| OPTIONAL | Omission/failure is permitted only when the remaining plan still serves the intent honestly and a warning/partial condition is declared. |
| Capability | Server-owned versioned evidence that a modality, filter and profile combination is available. |
| Snapshot binding | Exact organization/scope/manifest/version/checksum/receipt eligibility reused by every step for that scope. |

## Baseline, evidence classification and discrepancies

### Verified at HEAD

- GitHub and local `main` both resolve to `d6b22672ce6507909dcd849433b5f59c9a441020`
  (`feat: publish and query visible Layer 3 heads`).
- L3-M01/M02/M03 expose DRAFT V1 curated, vector and graph reads. L3-M04 now has source plus DRAFT
  V1 head, receipt, lineage and status contracts, and Layer 4 has a read-only metadata/lineage boundary.
- `integration/layer3/checkpoints.md` still records L3-CP00 and CP02-CP06 BLOCKED and L3-CP01
  DRAFT. Code/tests are local candidates, not real integrated serving acceptance.
- Vector V1 accepts prepared lexical weights or a normalized 1024-dimensional vector, never raw
  text, and does not execute HYBRID. Its filters are asset, document, document type and classification.
- Graph V1 supports `CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`, `DOCUMENT_MENTION`, depth 1-3 and
  limit 1-100. It has `DocumentMention -> Customer` (`MENTIONS`) but no
  `DocumentMention -> Order` relation.
- Lineage V1 is bounded (`limit` 1-500, `max_edges` 1-12) and anchors on supported IDs; it does not
  resolve a free-form mention to an order identity.

### Discrepancy register

| ID | Document expectation | HEAD evidence | Required owner/action | Consumer impact/unlock |
| --- | --- | --- | --- | --- |
| D-01 | Earlier process baseline says L3-M04 is absent. | M04 source/contracts exist, but real gates remain BLOCKED/DRAFT. | L3-M04 owner updates registry/checkpoint only after immutable real-target evidence. | M02 may test locally; CP02 integration remains blocked until real producer/consumer tests pass. |
| D-02 | “Which PDF mentions order O?” uses mention plus lineage. | No `DocumentMention -> Order` path or other public reverse lookup exists. | L2-M06/L3-M03 define an accepted typed relation with evidence, or product owner withdraws/reframes the example. | M02 returns `UNSUPPORTED_RELATION_PATH`; unlock with contract, accepted fixture and real graph test. |
| D-03 | One binding should drive all retrievers. | Curated/vector use full CURRENT visibility; graph CURRENT requires SHA-256 `current_token`; M04 `head_token` is opaque. | L3-M03/M04 align tokens or publish a lossless adapter contract. | Real CURRENT graph planning remains blocked until one head maps without weakening receipt/checksum semantics. |
| D-04 | Authorized row/field/source filters apply to each step. | Read ports expose different filter shapes; vector lacks row/field and graph filters types/relations. | L3 port owners and L4-M08 publish pushdown capability/mapping. | M02 cannot emit steps whose mandatory obligations are not representable. |
| D-05 | Text planning needs pinned analyzer/model/vocabulary metadata. | Vector validates roots/shape, but no accepted public query-preparation source is registered. | L3-M02/L2-M07 profile owner publishes versioned metadata/capability. | CP03 remains contract-only until compatibility is proven. |
| D-06 | M02 receives complete `AuthorizedQueryContextV1`. | L4-M08/Layer 5 policy reader are not accepted L4 contracts. | L4-M08 and Layer 5 publish the contract or controlled deny-by-default PoC seed. | No business execution plan is valid without signed fixture/real policy context. |

## Public contracts

These are DRAFT requirements. Field names may be finalized in planning; semantics and invariants
cannot be weakened without a compatibility decision.

| Contract | Producer | Consumers | Version/compatibility |
| --- | --- | --- | --- |
| `KnowledgeQueryV1` | L4-M01 | L4-M02 | DRAFT V1; query-mode semantic change requires V2. |
| `AuthorizedQueryContextV1` | L4-M08 PRE | M02/retrievers | DRAFT V1; server-owned and narrowing-only. |
| `SnapshotBindingV1` | L3-M04 through orchestration | M02/retrievers | DRAFT V1; exact identity/checksum/eligibility changes require migration. |
| `CapabilityProfileContextV1` | Approved L3/profile/policy authorities | L4-M02 | DRAFT V1; source/version/checksum/state are mandatory. |
| `RetrievalPlanV1` / `PlanningDecisionV1` | L4-M02 | M01, M03-M07 | DRAFT V1; changes to step, necessity, filter, binding or budget semantics require V2. |

### Logical input

M02 accepts only an internally assembled request containing:

- schema/basic-budget-valid `KnowledgeQueryV1`: verified organization cross-check, purpose, tagged
  text or structured query, mode, narrowing filters, scopes, CURRENT/PINNED selector and client limits;
- M08 PRE-produced context: verified principal/org/purpose, permitted scopes/assets/sources,
  classification/row/field obligations and policy ID/version/checksum;
- one eligible binding per authorized `(organization, scope)`: manifest ID/version/checksum,
  completed receipt identity/checksum and store projection versions when known;
- server-owned capability/profile metadata per considered modality: source, version/checksum,
  readiness, filter support and profile/model/vocabulary roots;
- remaining deadline and server maxima. Client values may narrow but never increase them.

Missing, inconsistent or unauthorized context produces a non-executable decision. M02 does not call
an unapproved catalog merely to discover more capability.

### Planning output

`PlanningDecisionV1` is exactly one of:

- `PLANNED`, carrying one `RetrievalPlanV1`;
- `NEEDS_DISAMBIGUATION`;
- `UNSUPPORTED_CAPABILITY` or `UNSUPPORTED_RELATION_PATH`;
- `PROFILE_MISMATCH`;
- `POLICY_CONTEXT_UNUSABLE` or `SNAPSHOT_UNUSABLE`;
- `BUDGET_UNSATISFIABLE`.

Every decision has a stable reason code, safe owner/remediation category and non-sensitive facts. It
never includes denied source IDs, raw query text, tokens, secrets, SQL/Cypher or store endpoints.

`RetrievalPlanV1` contains at minimum: contract/schema version and normalized fingerprint; query
kind/mode; verified organization/policy reference; exact per-scope bindings; finite ordered steps
with stable IDs, scope, modality, REQUIRED/OPTIONAL, reason, dependencies, anchor/predecessor
condition, authorized filter projection, output reference kind, timeout/limit and failure behavior;
exact anchors; vector roots when applicable; total/step budgets; and policy/snapshot/capability/
profile/rule versions sufficient for deterministic replay without raw sensitive text.

## Domain invariants

- **INV01 Post-authorization only**: no plan is wider than M08 PRE context.
- **INV02 One binding per scope**: all same-scope steps use exactly one binding; scopes stay in one org.
- **INV03 Exact anchors only**: names, snippets, similarity and missing/unknown/redacted values cannot
  become identity.
- **INV04 Finite acyclic plan**: bounded step count/fan-out/deadlines/limits and no dependency cycle.
- **INV05 Minimal AUTO**: choose only branches required for intent/evidence; never probe all stores.
- **INV06 Explicit-mode fidelity**: explicit modes never silently become another mode.
- **INV07 Capability truth**: a step exists only with compatible public capability, pushdown and profile.
- **INV08 Evidence necessity**: requested source/provenance makes lineage/evidence REQUIRED.
- **INV09 No execution language**: only typed allowlisted parameters; no generated SQL/Cypher.
- **INV10 Reproducibility**: identical semantic inputs produce byte-equivalent normalized decisions.

## Functional requirements

- **L4-M02-FR01 Input validation**: reject missing, duplicate, inconsistent or cross-org authority,
  snapshot, profile and capability context before an executable plan. Traces: BR01-03, NFR01/06.
- **L4-M02-FR02 Intent classification**: classify into a finite allowlist with versioned deterministic
  rules, without LLM/store scan. Traces: ADR-L4-002, BR07/10, NFR02.
- **L4-M02-FR03 Exact-ID priority**: a permitted typed ID selects STRUCTURED first; no vector/graph
  branch without a separate evidence need. Traces: BR05/06.
- **L4-M02-FR04 Ambiguity**: free-form/duplicated name without verified ID yields
  `NEEDS_DISAMBIGUATION` or a separately approved bounded discovery intent; never fuzzy-select identity.
- **L4-M02-FR05 Structured routing**: emit only allowlisted exact/filter queries expressible by the
  curated contract and authorization, with finite limit/cursor semantics.
- **L4-M02-FR06 Lexical routing**: require compatible pinned vocabulary/analyzer/profile and mandatory
  filter pushdown; declare preparation needs, do not calculate term weights.
- **L4-M02-FR07 Dense routing**: require matching pinned model/profile and encoder capability; never
  substitute a model or prepare a vector.
- **L4-M02-FR08 Hybrid routing**: declare compatible lexical+dense branches and downstream fusion.
  Missing REQUIRED branch blocks explicit HYBRID unless a versioned rule explicitly permits degrade;
  AUTO lexical-only is allowed only when intent remains truthful and warning semantics are declared.
- **L4-M02-FR09 Graph routing**: require a verified anchor/exact predecessor, supported typed path and
  original directions, `max_hops <= 3`, finite nodes/limit and compatible selector. Unsupported
  endpoint yields `UNSUPPORTED_RELATION_PATH`.
- **L4-M02-FR10 Lineage routing**: anchor on a supported exact reference, preserve snapshot and bound
  limit/edges. Lineage verifies origin; it does not build citations or infer provenance from filename.
- **L4-M02-FR11 AUTO minimality**: select the smallest deterministic branch set meeting intent and
  evidence obligation, with exact anchoring before dependent graph/lineage work.
- **L4-M02-FR12 REQUIRED/OPTIONAL**: every step states necessity, rationale and safe failure outcome.
  Missing REQUIRED capability blocks a complete plan; OPTIONAL degrade requires an enumerated rule
  and downstream PARTIAL/warning obligation.
- **L4-M02-FR13 Filter intersection**: client filters only narrow authorization. Denied sources do not
  appear in steps/candidates/budgets/diagnostics; unrepresentable mandatory pushdown blocks the step.
- **L4-M02-FR14 Snapshot preservation**: preserve accepted CURRENT/PINNED semantics; rejected PINNED
  never falls back CURRENT and a scope never mixes bindings.
- **L4-M02-FR15 Budget enforcement**: effective limits are the minimum of client request, policy,
  remaining deadline and downstream maxima. Enforce `top_k <= 20`, `max_hops <= 3`,
  `page_size <= 100` and published finite step/fan-out/deadline limits; otherwise return
  `BUDGET_UNSATISFIABLE`.
- **L4-M02-FR16 Dependency DAG**: stable IDs/order/dependencies; graph waits for anchor and lineage
  for exact evidence reference when applicable. Cycles/orphans/unbounded expansion are invalid.
- **L4-M02-FR17 Safe decisions**: every non-PLANNED result carries an allowlisted code,
  owner/remediation category and non-sensitive detail sufficient for M01 mapping.
- **L4-M02-FR18 Injection resistance**: SQL/Cypher, prompt injection and “ignore permissions” remain
  data and cannot create executable expressions/capabilities/authority.
- **L4-M02-FR19 Determinism**: identical semantic inputs produce the same decision, step IDs/order,
  filters, dependencies and budgets independent of map/catalog iteration order.
- **L4-M02-FR20 Boundary compliance**: consume only public/server-owned versioned contracts; never
  import ORM, repository, DB driver or internal retriever/Layer 3 implementation.
- **L4-M02-FR21 Data minimization**: omit raw sensitive text, tokens, secrets, denied IDs and store
  endpoints while retaining safe versions/hashes required for replay.
- **L4-M02-FR22 Compatibility**: unknown major fails closed; additive V1 fields need consumer tests;
  changed mode/step/necessity/binding/filter/failure semantics require V2 and migration decision.

## Deterministic routing matrices

### Mode x capability x authorization

| Mode | Minimum condition | Expected decision/plan |
| --- | --- | --- |
| STRUCTURED | Exact ID/allowlisted filter; curated pushdown covers obligations | One bounded STRUCTURED step; dependencies only for separately requested evidence |
| LEXICAL | Compatible vocabulary/analyzer/profile and filters | One LEXICAL step, `top_k <= 20`; else explicit mismatch/unsupported decision |
| DENSE | Compatible pinned encoder/model/profile and filters | One DENSE step, `top_k <= 20`; never model substitution |
| HYBRID | Both lexical and dense prerequisites | Two stable branches plus fusion obligation; missing required branch not silently removed |
| GRAPH | Verified anchor/predecessor, supported types/directions, compatible selector | Anchor if needed, then GRAPH with depth <=3 and finite nodes/limit; unsupported path is a decision |
| LINEAGE | Supported exact reference and binding | Bounded LINEAGE step or predecessor-reference dependency; filename is insufficient |
| AUTO | A minimal combination can meet intent/evidence | Smallest deterministic set only; explicit optional omission; no all-store default |
| Any | Policy/snapshot/pushdown/deadline unusable | Safe non-executable decision |

### Intent x necessity

| Intent | REQUIRED | Conditionally OPTIONAL | Forbidden shortcut |
| --- | --- | --- | --- |
| Exact fact by stable ID | STRUCTURED | LINEAGE only if source proof was not requested and policy permits | Vector/graph scan to rediscover ID |
| Where did fact/chunk come from? | LINEAGE; exact lookup if needed for reference | None when provenance is the outcome | Filename/title as provenance |
| Typed relationship from anchor | GRAPH; STRUCTURED predecessor if needed | LINEAGE only if path evidence not requested | Fuzzy join/invented relation |
| Exact entity mentioned in document | Supported mention lookup/path plus LINEAGE/citation | Lexical discovery only when labeled unverified discovery | Text occurrence as accepted edge |
| General relevant text | Mode-required LEXICAL/DENSE/both | AUTO may omit only under honest-degrade rule | Silent HYBRID-to-LEXICAL/model swap |
| Ambiguous entity name | No executable plan by default | Separately approved bounded discovery | Highest fuzzy match |

## Security, failure and degrade model

- Fail closed for unusable authority, snapshot, mandatory pushdown, required capability/profile or
  finite budget.
- M02 performs no store retry. Any metadata refresh is bounded by the original deadline and replaces
  the whole consistent metadata set, never one branch.
- REQUIRED absence prevents a complete plan. OPTIONAL omission requires a written rule and stable
  partial-warning obligation.
- PINNED never falls back CURRENT; profile mismatch never swaps models; graph mismatch never creates
  an edge; ambiguity never chooses identity.
- Diagnostics are allowlisted/redacted and conceal denied source existence.
- Cache is off initially. A future cache must isolate org, purpose, policy checksum, bindings,
  profiles, filters, normalized semantics and planner-rule version and prove revocation invalidation.

## Acceptance scenarios

### L4-M02-AC01 - Exact order lookup

Given permitted stable order ID `O`, curated capability and eligible binding, when order data is
requested, then the plan has one REQUIRED STRUCTURED lookup anchored on `O`, authorized filters and
finite budget before any justified dependency. No fuzzy lookup or vector/graph branch appears by
default. Test: unit routing + curated consumer fixture. Earliest: CP02 local; real CP02 integration.

### L4-M02-AC02 - PDF mention of order is unsupported at HEAD

Given “đơn O được nhắc trong PDF nào?” and exact `O`, when M02 evaluates the required
mention-plus-lineage path, then it returns `UNSUPPORTED_RELATION_PATH` because no accepted
`DocumentMention -> Order` lookup/relation exists. It emits no fake edge, lexical inference or
complete plan. Test: graph allowlist + negative planner contract. Gate: CP00/02 local; unlock at CP04
only after producer relation, evidence and real path acceptance.

### L4-M02-AC03 - Ambiguous customer

Given a duplicate/free-form customer name without stable ID, when planning, then decision is
`NEEDS_DISAMBIGUATION`, with zero executable steps and no selected Customer. Test: ambiguity
property/security matrix. Gate: CP02.

### L4-M02-AC04 - Customer-Order-Ticket graph

Given a stable anchor and accepted `PLACED`, `RAISED_BY`/`CONCERNS_ORDER` capabilities, when planning
a relationship query, then STRUCTURED anchor precedes REQUIRED GRAPH; types/directions match the
contract, reverse traversal preserves original direction, depth <=3 and nodes/limit are finite.
Test: DAG + graph consumer contract; real CP04.

### L4-M02-AC05 - Exact-reference lineage

Given permitted fact/chunk reference and binding, when LINEAGE is requested, then one REQUIRED
LINEAGE step uses the exact supported kind/ID, same snapshot and finite limit/edges. Filename/title
is rejected as proof. Test: lineage consumer contract; real CP02.

### L4-M02-AC06 - AUTO versus explicit text modes

Given lexical ready but dense profile unavailable, when AUTO can honestly serve intent with lexical,
then one lexical branch plus explicit degradation obligation is permitted; when DENSE/HYBRID is
explicit, return mismatch/unsupported unless an approved explicit-mode rule exists. Test:
mode/capability table. CP03 candidate/real.

### L4-M02-AC07 - Profile mismatch

Given encoder/model/vocabulary metadata differs from the pin, when planning text retrieval, then no
incompatible step is emitted and decision is `PROFILE_MISMATCH`. Test: profile consumer fixture. CP03.

### L4-M02-AC08 - Denied source

Given source `P` denied by M08, when query/filter names `P`, then no step/filter/candidate/budget/
diagnostic contains `P`, and it cannot affect top-k/path. Test: security canary + serialization scan.
CP01 fake; integrated per modality.

### L4-M02-AC09 - Filter intersection

Given a narrower client filter, effective filter is the intersection; given a broader filter, scope
does not widen; unrepresentable mandatory predicates block the step. Test: property/security matrix.
CP01/02.

### L4-M02-AC10 - Two scopes

Given two authorized scopes with different manifests, every step uses its own binding, no scope
mixes versions, and ordering follows a normalized stable key. Test: replay/cross-scope fixture. CP02.

### L4-M02-AC11 - Rejected explicit pin

Given PINNED is denied, checksum-invalid or ineligible, decision is `SNAPSHOT_UNUSABLE`, zero steps
are emitted and CURRENT is not substituted. Test: contract/security negative. CP02.

### L4-M02-AC12 - Required/optional capability loss

Given REQUIRED graph/lineage unavailable, no complete plan is produced; given OPTIONAL unavailable
under an enumerated rule, only the permitted smaller plan plus warning obligation is produced. Test:
failure matrix. CP02/03/04/05.

### L4-M02-AC13 - Budget/deadline

Given top_k >20, max_hops >3, page_size >100 or a deadline too short for the DAG, effective values
are clamped only when the contract declares clamping; otherwise return `BUDGET_UNSATISFIABLE`.
No step exceeds downstream/total limits. Test: boundary/property/deadline allocation. CP02; measured CP06.

### L4-M02-AC14 - Deterministic replay

Given identical semantic query, authorization, pins, capability/profile, rule version and budgets,
randomized map/store ordering still yields identical normalized decision, IDs, order, filters,
dependencies and budgets. Test: property/replay. CP02 local; CP06 integrated.

### L4-M02-AC15 - Injection remains data

Given SQL/Cypher/prompt injection/“ignore authorization” text, M02 emits no executable expression and
does not widen context; only typed allowlisted parameters appear. Test: negative corpus + architecture
scan. CP01/02.

### L4-M02-AC16 - Missing/unknown/redacted identity

Given identity field MISSING/UNKNOWN/REDACTED or duplicate names, M02 infers no identity/fact/
eligibility and returns a safe non-executable decision. Test: seven-state/ambiguity matrix. CP02.

## Edge and race cases

- Capability/profile changes while planning: one internally consistent metadata set; no branch patch.
- Head advances after bindings: plan keeps supplied pins; orchestration revalidates eligibility.
- Empty authorized intersection does not probe denied data to distinguish existence.
- Duplicate scopes/anchors/filters/dependencies are normalized or rejected before stable ID creation.
- Anchor-producing step declares finite cardinality and disambiguation behavior before graph fan-out.
- Reverse traversal preserves stored relation source/target/direction.
- Lineage dependency declares exact output kind, maximum cardinality and snapshot.
- Optional failure cannot remove evidence explicitly requested by the user.
- Unknown mode/major/capability/relation fails closed.
- Raw query logging and secret-bearing diagnostics are forbidden on failures.

## Data ownership

M02 owns no durable business data, policy, manifest, catalog, vector, graph or lineage state. It owns
only planner contracts, deterministic routing rules and ephemeral plan/decision values. Any stored
fingerprint/cache requires explicit retention, isolation, revocation and deletion rules and must not
store raw sensitive query text.

## Dependencies and checkpoint acceptance

| Requirement group | Earliest local acceptance | Real integration dependency/status |
| --- | --- | --- |
| Input invariants, classification, ambiguity, injection, DAG, codes | CP00/02 with signed fixtures | Local candidate while policy/upstream are DRAFT |
| Exact structured, filters, multi-scope pins, lineage | CP02 consumer contracts | PASS requires real L3-M01/M04 authority/reads and completed receipt; currently BLOCKED |
| Lexical/dense/hybrid/profile | CP03 consumer fixtures | PASS requires public preparation metadata, vector filter proof and real L3-CP04 |
| Typed graph planning | CP04 graph fixtures | PASS requires token alignment, accepted paths and real L3-CP05; PDF-order stays unsupported until D-02 closes |
| Compound required/optional | CP05 orchestration fixture | PASS requires retrievers/composer to honor plan/evidence semantics |
| Runtime determinism, budgets, all modalities | CP06 | One immutable SHA with real policy/ports; no aggregation across SHAs |

Every blocker names producer owner, consumer impact, contract change and unlocking test. This spec
does not modify Layer 3/5 or any checkpoint status.

## Assumptions

- First vertical slice is exact stable-ID structured planning plus bounded lineage.
- V1 maxima are `top_k <= 20`, `max_hops <= 3`, `page_size <= 100`; wider downstream limits do not
  widen M02 defaults.
- Cache is disabled initially.
- Capability/profile/policy inputs arrive only through approved public/server-owned contexts.
- Text occurrence is discovery evidence, not an accepted relation; PDF-mentions-order is unsupported
  until D-02 closes.
- This is requirements/acceptance only: no plan/tasks, code or checkpoint promotion.

## Open questions requiring owner decisions

| ID | Decision | Owner | Impact/gate |
| --- | --- | --- | --- |
| OQ-01 | Publish max step/scope count, total/step deadline allocation, branch fan-out, graph nodes, lineage fan-out and concurrency. | M02, M01, platform ops | Blocks final budget schema CP00/02 and measured CP06; no unlimited default. |
| OQ-02 | Define whether explicit HYBRID may degrade and exact AUTO lexical-only warning/status. | M02/M04/M07 product owners | Blocks FR08/AC06 fixtures at CP03; default is no silent explicit degrade. |
| OQ-03 | Name public source/version/checksum for analyzer/vocabulary and encoder/model/profile. | L3-M02/L2-M07 owners | Blocks executable text planning/CP03. |
| OQ-04 | Align M04 `head_token` and graph SHA-256 `current_token`, or publish lossless adapter. | L3-M03/M04 | Blocks CURRENT graph integration/CP04. |
| OQ-05 | Require `DocumentMention -> Order` or reframe/remove the example as unverified discovery. | L2-M06/L3-M03 + product | Blocks AC02 becoming PLANNED; needs accepted relation/evidence/real test. |
| OQ-06 | Publish filter-capability descriptor/mappings for row/field/source obligations across ports. | M08 + L3-M01-M04 | Blocks modalities lacking mandatory pushdown. |
| OQ-07 | Finalize planning reason-code grammar and safe M01 mapping. | M02/M01 | Blocks consumer contract acceptance CP00/01. |

## Success criteria

- **SC01**: 100% fixture plans are finite DAGs with unique IDs, limits and no cycles/orphans.
- **SC02**: 100% steps use only permitted filters; denied-source canaries appear zero times.
- **SC03**: 100% same-scope steps use identical bindings; zero cross-scope mix-ups.
- **SC04**: randomized-order repeats produce identical normalized decisions/plans.
- **SC05**: every REQUIRED absence yields non-complete decision; no explicit mode silently changes.
- **SC06**: ambiguous/missing/unknown/redacted fixtures select zero guessed anchors.
- **SC07**: injection corpus produces zero executable expressions or authority widening.
- **SC08**: all plans respect the three stated maxima plus accepted OQ-01 finite limits; impossible
  deadlines produce a stable non-plan.
- **SC09**: every FR maps to AC/test/checkpoint with local and real evidence separated.

## Traceability

### L4 business-rule and quality mapping

| M02 requirement group | Layer 4 rules / quality targets |
| --- | --- |
| FR01, FR13, FR18, FR21 | L4-BR-01 authorization before read, L4-BR-04 prefilter before rank/path, L4-BR-08 no leakage; L4-NFR-01 correctness/security |
| FR03, FR04, FR09, FR10 | L4-BR-05 evidence for assertions, L4-BR-06 stable IDs/accepted edges only; L4-NFR-01 correctness |
| FR05-FR11, FR19 | L4-BR-02 one pin per scope, L4-BR-07 bounded dependencies, ADR-L4-002 deterministic allowlist; L4-NFR-02 reproducibility, L4-NFR-05 truthful capability |
| FR12, FR15, FR16 | L4-BR-07 finite budget and honest REQUIRED failure; L4-NFR-03 measured latency target, L4-NFR-04 bounded cost, L4-NFR-05 degradation truthfulness |
| FR14 | L4-BR-02/03 exact eligible published binding and L4-BR-09 snapshot-aware isolation; L4-NFR-01/02 |
| FR17, FR20, FR22 | L4-BR-10 request-time state only, ADR-L4-003 public ports only; L4-NFR-06 versioned compatibility and contract/architecture tests |

| Requirements | Acceptance | Test class | Earliest gate |
| --- | --- | --- | --- |
| FR01, FR13, FR14 | AC08-AC11 | Contract, authorization property/security, snapshot consumer | CP01 fake; CP02 real |
| FR02, FR03, FR05, FR11 | AC01, AC14 | Routing table, replay, curated consumer | CP02 |
| FR04 | AC03, AC16 | Ambiguity/seven-state property | CP02 |
| FR06-FR08 | AC06, AC07 | Mode/profile/capability consumer | CP03 |
| FR09 | AC02, AC04 | Graph allowlist/token/negative path/real path | CP04 |
| FR10 | AC02, AC05 | Lineage anchor/binding consumer/integration | CP02; AC02 unlock CP04 |
| FR12 | AC06, AC12 | Required/optional failure/warning matrix | CP02-CP05 |
| FR15 | AC13 | Boundary/property/deadline/runtime trace | CP02 local; CP06 measured |
| FR16, FR19 | AC04, AC05, AC10, AC14 | DAG validation/randomized replay | CP02 local; CP06 real |
| FR17 | AC02, AC03, AC06, AC07, AC11, AC13 | Decision schema/M01 mapping | CP00/01 |
| FR18, FR21 | AC08, AC15 | Injection/canary/log diagnostic scan | CP01/02 |
| FR20 | AC01-AC16 | Architecture/public-contract registry | CP00/06 |
| FR22 | AC01, AC05, AC14 | Unknown-major/compatibility | CP00/06 |

## Acceptance checkpoints

1. **L4-CP00**: input/output matrices, codes, discrepancies, budgets and contract owners reviewed;
   DRAFT/BLOCKED availability remains explicit.
2. **L4-CP02**: exact-ID, ambiguity, authorization, binding, DAG and lineage planning pass locally;
   real PASS requires L3-M01/M04 integration, otherwise `local candidate PASS; integration BLOCKED`.
3. **L4-CP03**: text decisions pass profile/filter contracts; real PASS requires accepted query
   preparation metadata and real vector evidence.
4. **L4-CP04**: typed graph planning passes; real PASS requires token compatibility and real paths.
   AC02 stays unsupported until D-02 closes.
5. **L4-CP05/06**: compound semantics, runtime determinism, security, real ports and measured budgets
   are evidenced on one immutable SHA. Fakes or results from different SHAs cannot promote gates.
