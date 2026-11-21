# Module Specification: L4-M03 - Structured Data Retriever

**Status**: DRAFT
**Owner**: Layer 4 M03
**Boundary**: Layer 4 - Governed Knowledge & Data Access
**Date**: 2026-11-21
**Source baseline**: repository `main` at `d6b22672ce6507909dcd849433b5f59c9a441020`

## Purpose and outcomes

L4-M03 executes exactly one authorized `STRUCTURED` retrieval step produced by L4-M02. It maps
that step, the server-owned `AuthorizedQueryContextV1`, exact `SnapshotBindingV1`, correlation ID
and remaining deadline into a bounded call to L3-M01's public `CuratedReadPortV1`. It validates the
response against the requested organization, query and snapshot, then maps eligible curated
records, document elements, canonical entities, entity members, entity relations and accepted
semantic facts into structured `EvidenceHitV1` results for L4-M07.

M03 preserves producer types, seven field states, stable identities, classifications, artifact
bindings and real evidence/source references. It never broadens authorization, guesses an identity,
derives a business fact, repairs missing provenance, reads Layer 3 storage directly or treats a
DRAFT/local candidate as an accepted serving capability.

### User stories

1. An authorized consumer can retrieve an exact Customer, Order or TicketComplaint from the exact
   serving snapshot.
2. L4-M07 receives stable identities, typed values, field states and reference pointers without
   lossy coercion or invented lineage.
3. A security reviewer can prove mandatory tenant, scope, asset, source, row, field and
   classification obligations run before limit/pagination, or the read fails closed.
4. An integration owner can distinguish local mapper/consumer evidence from real L3-M01/L3-M04
   acceptance and identify the producer contract blocking each path.
5. An auditor can distinguish no match, denial, unavailable snapshot, invalid cursor, integrity
   mismatch and dependency failure without exposing protected data.

## Scope

### In scope

- Validate one M02-owned structured step, authority, binding, budget, cursor and deadline.
- Map only to `GET_ENTITY`, `LIST_RECORDS`, `LIST_FACTS`, `LIST_DOCUMENT_ELEMENTS`,
  `LIST_MEMBERS` or `LIST_RELATIONS`.
- Make bounded calls only through public `CuratedReadPortV1`.
- Validate response organization/correlation, membership, snapshot, artifact and query identity.
- Preserve typed payloads, classifications, seven field states, stable identities and published
  evidence/source pointers.
- Map public status/errors to safe retrieval outcomes and return references for M06 follow-up.
- Declare capability gaps and fail closed when producer-side filter/cursor/binding proof is absent.

### Out of scope

- Ingress/HTTP/audit (M01), planning (M02), full lineage (M06), composition/final assertions (M07)
  and policy decisions/masking (M08).
- L3-M01 schema/materialization/current projection and L3-M04 head/receipt/lineage authority.
- New facts, fuzzy/name joins, SLA/eligibility/priority calculations, raw Mongo/PDF access,
  Neo4j/pgvector calls, L3 writes, arbitrary SQL/filter expressions, internal L3 imports,
  cross-schema joins, endpoints, screens or checkpoint administration.

## Actors and trust boundaries

| Actor | Trusted responsibility | M03 rule |
| --- | --- | --- |
| L4-M01 | Correlation and remaining deadline | Accept server-owned values only. |
| L4-M02 | Query, anchor/filter, budget and REQUIRED/OPTIONAL semantics | Validate; never reinterpret or widen. |
| L4-M08 PRE | Organization/principal/purpose/policy and obligations | Reject absent, inconsistent or unrepresentable authority. |
| L3-M04 | Exact completed/eligible head and receipt | Use exact binding; never discover “latest” from M01. |
| L3-M01 | Public curated DTO/status | Consume public V1 only; no internal/storage access. |
| L4-M06/M07 | Lineage verification and evidence composition | Return faithful hits, not complete provenance or final answers. |
| Client/content | Untrusted data | Cannot supply L3 authority, policy, query language or manifest choice. |

## Baseline and evidence classification

- Remote `origin/main` and local HEAD both resolve to
  `d6b22672ce6507909dcd849433b5f59c9a441020` (`feat: publish and query visible Layer 3 heads`).
- Since baseline `46515535f97e282c22305f8c515850cb2c900a04`, L3-M04 source/local head and receipt work exists,
  but `integration/layer3/checkpoints.md` still records L3-CP00 and L3-CP02 through CP06 BLOCKED;
  L3-CP01 is DRAFT.
- L3-M01 README still labels its V1 ports DRAFT/capability-off-by-default and records L3-CP03
  BLOCKED: no accepted isolated PostgreSQL evidence, L3-M04 runtime or Layer 4 consumer.
- The public read request has organization, correlation, authorization, CURRENT/PINNED visibility,
  six query variants, limit `1..500` and cursor. CURRENT carries scope, manifest ID/version/checksum,
  receipt ID/checksum and projection version.
- The current read application checks role, scope, purpose and historical role, but uses a constant
  `PUBLIC` classification decision rather than per-item/per-field obligations.
- The current adapter filters organization and manifest membership in storage, reads at most 501
  rows, then applies all six query/body predicates and cursor offset in memory. Thus body/source/
  row/classification/field filtering before producer limit is not demonstrated.
- The signed cursor binds organization, serialized query and visibility, but not policy checksum,
  principal or purpose independently.

### Discrepancy register

| ID | Required design | HEAD evidence | Producer owner/action | Consumer impact / acceptance |
| --- | --- | --- | --- | --- |
| D-01 | Asset/source/row/field/classification filters apply before limit/page. | Only tenant/manifest are storage predicates; body filters occur after 501 rows and field/classification predicates are absent. | L3-M01 adds versioned pushdown; M08 defines obligation mapping. | M03 returns `POLICY_FILTER_UNSUPPORTED`; unlock with real “10 denied then 11th allowed” test. |
| D-02 | L3 authority carries complete policy/obligations. | L3 context has principal, roles, scopes, purpose, policy version only. | L3-M01/M08 approve compatible extension/adapter or new version. | Presence of context is not proof of enforcement; obligation-loss test must fail. |
| D-03 | Every CURRENT item is verifiable against receipt/projection. | Item membership omits receipt/projection; adapter visibly checks projection but not receipt fields. | L3-M01/M04 publish binding echo/capability or prove request-level semantics. | Tampered receipt/projection must fail before hit creation. |
| D-04 | Typed filters and logical pagination reach all matches. | Fixed 501-row pre-scan can hide matches beyond row 501. | L3-M01 pushes typed predicates and stable pagination into producer query. | Exact/list capability blocked until >501 fixture passes. |
| D-05 | Cursor binds policy/principal/purpose as required. | Cursor binds org/query/visibility only. | L3-M01 or L4-M01/M08 owns a versioned outer binding. | Cross-policy reuse must be rejected; pagination not advertised until proven. |
| D-06 | `GET_ENTITY` include flags have exact output semantics. | Adapter returns only canonical entity; members/relations have separate variants. | L3-M01 clarifies/deprecates flags; M02/M03 choose explicit steps. | No hidden fan-out; consumer test fixes call count/item kinds. |
| D-07 | Relation direction is explicit. | Relation carries subject/predicate/object; no returned direction field. | L3-M01 confirms derivation or adds metadata. | Preserve endpoints and requested direction; directional fixtures required. |
| D-08 | Real head/receipt serving authority is accepted. | M04 code exists, but L3-CP02/03/06 remain BLOCKED. | L3-M01/M04 produce immutable real-target evidence. | Local tests are candidates; L4-CP02 integration remains BLOCKED. |

## Public contracts and logical interface

| Contract | Producer | Consumer | Compatibility |
| --- | --- | --- | --- |
| Structured step in `RetrievalPlanV1` | L4-M02 | M03 | DRAFT V1; query/filter/necessity semantic change requires V2. |
| `AuthorizedQueryContextV1` | L4-M08 PRE | M03 | DRAFT V1; server-owned and narrowing-only. |
| `SnapshotBindingV1` | L3-M04 via orchestration | M03 | DRAFT V1; exact organization/scope/manifest/receipt eligibility. |
| `CuratedReadRequestV1/ResponseV1` | L3-M01 | M03 | Existing DRAFT 1.0; gaps below block capability. |
| Structured `EvidenceHitV1` | M03 | M01/M06/M07/M08 | DRAFT V1; type/state/reference/status changes require compatibility decision. |

Input is exactly one structured step with stable ID, query, allowlisted anchor/filter, finite limit,
optional cursor, deadline and necessity; server-owned PRE context; one exact binding for its
organization/scope; and M01 correlation/deadline. Missing, conflicting or unrepresentable authority
produces zero L3 calls.

Each output hit contains organization/scope/manifest reference, item kind, stable row/subject
identity, typed permitted payload, classification, artifact ID/version/checksum, field states,
evidence/source IDs and retrieval status. Document locators are preserved only when published.
Lineage stays `UNVERIFIED_REFERENCE` until M06 verifies the chain.

## Query mapping matrix

| Structured need | Query variant | Required proof | Allowed item kind | Fields preserved |
| --- | --- | --- | --- | --- |
| Exact entity | `GET_ENTITY` | Exact ID; exact authorized visibility | `CANONICAL_ENTITY` | entity type/version, snapshot IDs/checksum, attributes, artifact/references |
| Record lookup | `LIST_RECORDS` | Allowlisted collection plus supported business/source key; pre-limit proof | `CURATED_RECORD` | row/collection/key/source record, event, fields, artifact/references |
| Accepted fact | `LIST_FACTS` | fact key and/or subject; disposition remains ACCEPTED | `SEMANTIC_FACT` | fact ID/key/value, subjects, processors, confidence/acceptance basis, references |
| Document elements | `LIST_DOCUMENT_ELEMENTS` | Exact document; source asset when required; bounded reading order | `DOCUMENT_ELEMENT` | IDs/order/role/path/page/text checksum/real locator/references |
| Entity members | `LIST_MEMBERS` | Exact entity; finite limit; pre-limit proof | `ENTITY_MEMBER` | member/version/decision/state/confidence basis/references |
| Entity relations | `LIST_RELATIONS` | Exact entity; allowlisted predicate/direction | `ENTITY_RELATION` | relation ID, subject/predicate/object, direction context/references |

No seventh query family, arbitrary expression or broad-scan fallback is permitted.

## Field-state preservation

| State | Required behavior | Forbidden behavior |
| --- | --- | --- |
| `VALID` | Preserve normalized kind/value, currency, unit, nested shape and precision. | Generic text/float coercion or lost metadata. |
| `MISSING` | Preserve state plus classification/evidence/checksum. | Null, empty or zero substitution. |
| `EXPLICIT_NULL` | Keep distinct explicit-null state. | Treat as missing/empty. |
| `EMPTY` | Preserve ZERO_LENGTH/WHITESPACE_ONLY/EMPTY_COLLECTION/EMPTY_OBJECT. | Collapse subtype. |
| `UNKNOWN` | Preserve and prevent affirmative conclusions. | Zero/false/empty/inferred value. |
| `INVALID` | Preserve state/references. | Silent repair or promotion to valid. |
| `REDACTED` | Preserve without reconstructing value. | Empty-string substitution or inference from copies. |

All producer kinds, including INTEGER/DECIMAL/date-time/MONEY/QUANTITY/ARRAY/OBJECT, retain their
shape and meaning. `confidence_bp` never becomes overall answer certainty.

## Filter pushdown and capability matrix

`SUPPORTED` requires public representation and proof of producer enforcement before limit/page.
Any mandatory `GAP/BLOCKED` obligation returns `POLICY_FILTER_UNSUPPORTED` with zero broad fallback.

| Obligation | Public field/capability | Pre-limit evidence at HEAD | Status | Owner | Required test |
| --- | --- | --- | --- | --- | --- |
| Organization | `organization_id` | Storage predicate | SUPPORTED locally | L3-M01 | Cross-tenant zero item/count/cursor leak. |
| Scope/manifest | visibility fields | Current projection + manifest membership predicates | SUPPORTED locally; real BLOCKED | L3-M01/M04 | Wrong scope/manifest/checksum rejected on real target. |
| Receipt/projection | CURRENT fields | projection checked; receipt comparison/echo unproven | GAP | L3-M01/M04 | Tampered receipt/checksum/projection rejected. |
| Asset/source | some query fields only | post-501 body matcher; absent for several families | GAP | L3-M01 | Denied first 10 cannot hide allowed 11th. |
| Row/business identity | typed query fields | post-501 body matcher | GAP | L3-M01 | Match beyond row 501 remains reachable. |
| Field allow/deny/mask | none | mixed fields returned | BLOCKED | L3-M01/M08 | Producer-authorized projection before page. |
| Classification | response metadata only | request predicate absent; constant PUBLIC check | BLOCKED | L3-M01/M08 | Restricted item/field never enters count/page/cursor. |
| Normalized row predicate | none | not representable | BLOCKED | L3-M01/M08 | Producer applies allowlisted predicate or fails closed. |
| Query value allowlist | typed family; strings open | business allowlist not a public capability | GAP | L3-M01/M02 | Unknown collection/predicate rejected before call. |
| Cursor org/query/visibility | signed cursor | verified | SUPPORTED locally | L3-M01 | Tamper/cross-tenant/filter/manifest reuse rejected. |
| Cursor policy/principal/purpose | none | unproven | GAP | L3-M01/M01/M08 | Cross-policy/principal/purpose reuse rejected. |

Mixed-classification items are blocked unless L3-M01 proves producer-side field projection. Fetching
then removing fields in Layer 4 is not prefiltering; M08 POST remains mandatory but cannot repair the
gap. Protected payloads must never enter diagnostics.

## Domain invariants

- Authorized server context only; one step and one binding per call.
- M03 may narrow but never widen, replace filters or switch visibility.
- Public ports only; no repository, ORM, schema, SQL or internal DTO dependency.
- Every mandatory obligation is producer-prefiltered or the call is blocked.
- No “latest”, fallback manifest, CURRENT/PINNED substitution or cross-page snapshot mixing.
- REVOKED, wrong-tenant/binding/artifact and ineligible items never become evidence.
- Types, field states, classification and references remain lossless.
- No fuzzy identity, new relation/fact, locator, full-lineage claim or business conclusion.
- DENIED/NOT_READY/FAILED never becomes empty success/NO_MATCH.
- Calls/pages/rows/deadline are finite; no search-until-found loop.
- Identical semantic inputs and fixtures produce deterministic mapping and ordering.

## Functional requirements

- **L4-M03-FR01** reject missing/non-structured/expired/cross-org/inconsistent input before any call.
- **L4-M03-FR02** map only six supported query variants; never invent or emulate another query.
- **L4-M03-FR03** use exact stable IDs or explicitly supported keys; never resolve similar names.
- **L4-M03-FR04** prove mandatory producer prefilter or return `POLICY_FILTER_UNSUPPORTED` with zero
  broad reads. Traces: L4-BR-04/08, L4-NFR-01/06.
- **L4-M03-FR05** map only approved server authority; dropped obligations block execution.
- **L4-M03-FR06** preserve exact CURRENT scope/manifest/checksum/receipt/projection binding.
- **L4-M03-FR07** use PINNED only with explicit policy grant/reason; never fallback visibility.
- **L4-M03-FR08** make exactly one call by default; pagination/fan-out requires an explicit bounded
  plan. Include flags never authorize hidden calls.
- **L4-M03-FR09** effective limit is the minimum of plan, policy, remaining budget and L3 maximum;
  never raise it, and stop on deadline/page/call exhaustion.
- **L4-M03-FR10** pass/return cursor only when tenant, policy, principal/purpose, query/filter and
  visibility binding is proven.
- **L4-M03-FR11** validate contract/schema, org/correlation, status/items/error consistency and count.
- **L4-M03-FR12** validate item scope/manifest/checksum and allowed membership; reject REVOKED.
- **L4-M03-FR13** validate artifact ID/version/checksum against known binding evidence.
- **L4-M03-FR14** require each item to satisfy requested kind/anchor/filter; reject unsolicited items.
- **L4-M03-FR15** expose only published serving subset; never reconstruct omissions/rejections.
- **L4-M03-FR16** preserve all seven field states and EMPTY subtype without inference.
- **L4-M03-FR17** preserve normalized kind, nesting, precision, currency and unit.
- **L4-M03-FR18** preserve fact acceptance semantics, member version/decision/state, relation
  endpoints/direction context and document locator/checksum exactly.
- **L4-M03-FR19** retain real reference pointers only and mark lineage unverified until M06.
- **L4-M03-FR20** distinguish OK empty/NOT_FOUND, DENIED, NOT_READY, FAILED, visibility mismatch,
  cursor invalid and dependency unavailable.
- **L4-M03-FR21** REQUIRED failure cannot produce an answer; OPTIONAL degrade requires plan approval
  and a stable warning.
- **L4-M03-FR22** errors/logs contain no token, protected value, SQL/table/DSN, secret or cross-tenant
  existence information.
- **L4-M03-FR23** output order/status/call count is deterministic under the contract ordering rule.
- **L4-M03-FR24** cancel on deadline, discard late output and never query until an allowed match appears.
- **L4-M03-FR25** unknown major or changed query/filter/state/error semantics fails closed; additive
  V1 fields require consumer tests; no L3 internal imports.

## Failure and status model

| Public condition | M03 outcome | Hits | Rule |
| --- | --- | --- | --- |
| OK eligible | `SUCCEEDED` | validated hits | cursor only if fully bound |
| OK empty / NOT_FOUND | `NO_MATCH_IN_AUTHORIZED_SNAPSHOT` | none | distinct from deny/not-ready |
| DENIED / FORBIDDEN | `ACCESS_DENIED` | none | no retry or empty-success mapping |
| tenant mismatch | `INTEGRITY_OR_AUTHORITY_MISMATCH` | none | fail closed, non-enumerating |
| visibility mismatch | `SNAPSHOT_MISMATCH` | none | no alternate manifest |
| cursor invalid | `CURSOR_INVALID` | none | no implicit cursor reset |
| NOT_READY | `DEPENDENCY_NOT_READY` | none | REQUIRED blocks; OPTIONAL only by plan |
| FAILED/transient | `DEPENDENCY_FAILED` | none | only explicitly budgeted transient retry |
| filter capability absent | `POLICY_FILTER_UNSUPPORTED` | none | zero broad calls |
| binding/checksum violation | `INTEGRITY_MISMATCH` | none | reject affected step |
| budget/deadline exhausted | stable budget/deadline code | none unless plan defines safe optional partial | stop immediately |

## Acceptance scenarios

1. **L4-M03-AC01 Exact C/O/T**: Given authorized CURRENT Customer C, Order O and Ticket T in one
   COMPLETED manifest, when executing the three exact steps, then make one call per step and return
   exact stable IDs, item kinds, artifact bindings, states and references; never change snapshot.
2. **L4-M03-AC02 Record key**: Given an allowlisted collection and supported business/source key
   with pre-limit proof, use one `LIST_RECORDS`; without proof return unsupported with zero broad scan.
3. **L4-M03-AC03 Entity parts**: Given entity-only `GET_ENTITY`, return only the canonical entity in
   one call. Members/relations need explicitly planned/proven semantics; never join by name.
4. **L4-M03-AC04 Accepted fact**: Preserve accepted fact key/value, subjects, processors,
   confidence/acceptance basis, review/evidence refs. With no accepted fact, infer no SLA/eligibility.
5. **L4-M03-AC05 Seven states**: VALID, MISSING, EXPLICIT_NULL, EMPTY, UNKNOWN, INVALID and REDACTED
   remain distinct; EMPTY subtype and VALID value remain exact.
6. **L4-M03-AC06 Types**: MONEY/currency, QUANTITY/unit, DATE, DECIMAL, ARRAY and OBJECT retain kind,
   nested shape and precision; no flattening to text/float.
7. **L4-M03-AC07 v1/v2**: If v2 current omits R, CURRENT v2 never returns R. PINNED v1 requires
   explicit historical grant/reason and exact checksum; no fallback.
8. **L4-M03-AC08 PARTIAL**: With PARTIAL manifest and COMPLETED receipt, only published/eligible
   subset appears; omitted/rejected/superseded entries are not reconstructed.
9. **L4-M03-AC09 Binding/integrity**: REVOKED, wrong scope/manifest/checksum, wrong receipt/projection
   or artifact checksum emits no hit and returns safe integrity/snapshot failure without fallback.
10. **L4-M03-AC10 Cross-org**: A response organization different from PRE context fails closed with
    zero hits and is not converted to normal not-found.
11. **L4-M03-AC11 Denied filters**: Denied source/field/classification is excluded before producer
    limit; absent capability yields unsupported and zero broad calls. POST is not substitute proof.
12. **L4-M03-AC12 Post-limit trap**: With first 10 candidates denied and 11th allowed, producer
    prefilter returns the allowed result without denied count/page influence; otherwise capability blocks.
13. **L4-M03-AC13 Cursor**: Reuse under another tenant, policy/principal/purpose, filter or manifest
    is rejected without page mixing/count leak; unproven binding disables resumable pagination.
14. **L4-M03-AC14 Status/necessity**: NOT_FOUND, DENIED, NOT_READY and FAILED remain distinct and
    create no evidence. REQUIRED cannot become ANSWERED; OPTIONAL degrade needs plan + warning.
15. **L4-M03-AC15 Budget**: On deadline/call/page exhaustion stop, discard late output and make no
    more calls; never loop-until-found or raise limit.
16. **L4-M03-AC16 Locator**: Preserve real document/element IDs, order, page, text checksum and
    locator, but keep lineage unverified; never invent page/line or claim COMPLETE.
17. **L4-M03-AC17 Exact miss**: Missing exact ID plus a similar entity name returns no match and no
    fuzzy lookup/substitution.
18. **L4-M03-AC18 Determinism**: Identical authority, step, binding and fixtures produce identical
    normalized hits/order/status/call count despite incidental store iteration order.

## Edge and race cases

- Head advances after pin: continue only while the exact pin stays serving eligible; revocation
  requires whole-request fail/restart by M01, never branch patching.
- Policy changes after PRE: M03 returns candidates only; M08 POST/revalidation remains mandatory.
- A later page changes tenant/binding/checksum: reject under declared partial rule; never mix pages.
- OK includes an item outside kind/anchor/filter or over limit: producer integrity failure.
- Items accompany DENIED/NOT_READY/FAILED or contradictory errors: fail closed.
- INBOUND/BOTH relation preserves actual subject/object; M03 never reverses the edge.
- Mixed item/field classifications block unless producer field projection is proven.
- Security canary in errors/debug must have zero occurrences; raw payload is never logged.

## Dependencies and gates

| Dependency | HEAD status | Gate |
| --- | --- | --- |
| M02 step | local work/spec; acceptance not established | consumer contract fixes query/filter/budget/necessity |
| M08 PRE/POST | proposed, no accepted runtime authority | fake supports local candidate only |
| L3-M04 head/receipt | local source/tests; CP02/06 BLOCKED | immutable real producer/consumer + race evidence |
| L3-M01 read | DRAFT/off by default; CP03 BLOCKED | filter/cursor/binding gaps + real PostgreSQL |
| M06/M07 | proposed | references/consumer fake only; no final assertion claim |

## Verification and checkpoint rules

- Mapper/domain unit: six mappings, seven states, typed values, status, deterministic order, safe
  errors and call accounting.
- Producer-consumer: L3 V1 examples plus unknown major, binding/query mismatch, cursor and capability.
- Real PostgreSQL: predicates before limit, >501 behavior, stable pages, CURRENT/PINNED, PARTIAL/
  revoked transitions and artifact integrity.
- Security: cross-tenant, mixed classification, denied asset/source/field/row, canary leakage,
  cursor reuse and “10 denied then 11th allowed”.
- Race: v1->v2, midflight revoke, cross-policy/manifest cursor and cancellation.
- Architecture: public contracts only; no repository/ORM/infrastructure/SQL driver.
- Performance: locked corpus p50/p95, calls/pages/rows, deadline and unauthorized-read count.

`L4-CP00` reviews contract/discrepancy/filter/cursor/error matrices and owners; it may pass design
while capabilities stay blocked. `L4-CP01` uses M01/M08 fakes and cannot prove M03 business reads.
`L4-CP02` requires the M02->M03->M06->M07 vertical slice with real L3-M01/M04 authority and
PostgreSQL filter tests; fake results are only `local candidate PASS; integration BLOCKED`.
`L4-CP06` requires real multi-store/security/race/performance evidence on one immutable SHA. Mock,
SQLite or multi-SHA evidence cannot be combined into PASS.

## Traceability

| Requirements | L4 rules/NFR | Acceptance criteria | Evidence class | Earliest checkpoint |
| --- | --- | --- | --- | --- |
| FR01, FR05 | BR01, BR02; NFR01, NFR06 | AC01, AC10 | authority unit + zero-call security spy | CP01 local; CP02 real |
| FR02, FR03, FR14 | BR06, BR10; NFR01 | AC02, AC03, AC17 | mapper/contract/architecture | CP00/02 |
| FR04 | BR04, BR08; NFR01, NFR06 | AC11, AC12 | adversarial real PostgreSQL pushdown | CP02, BLOCKED |
| FR06, FR07, FR12, FR15 | BR02, BR03; NFR01 | AC07-AC09 | M01/M04 contract + race integration | CP02, BLOCKED |
| FR08, FR09, FR24 | BR07; NFR03, NFR04 | AC01, AC03, AC15 | call/budget/cancellation | CP02/06 |
| FR10 | BR02, BR09; NFR01, NFR06 | AC13 | cursor property/security | CP02/06, GAP |
| FR11, FR13 | BR02, BR03; NFR01 | AC09, AC10, AC14 | envelope/item negative contracts | CP02 |
| FR16, FR17 | BR05, BR08; NFR01 | AC05, AC06 | mapper property/golden fixtures | CP02 local |
| FR18, FR19 | BR05, BR06; NFR01 | AC03, AC04, AC16 | item + M06 consumer contracts | CP02 |
| FR20, FR21 | BR07; NFR01, NFR05 | AC14 | status/necessity matrix | CP02/05 |
| FR22 | BR01, BR08; NFR01, NFR06 | AC10, AC11, AC13 | safe-error + canary scan | CP01/02/06 |
| FR23 | NFR02 | AC18 | replay/property test | CP02 local; CP06 real |
| FR25 | BR10; NFR06 | AC01-AC18 | version + architecture gates | CP00/06 |

## Assumptions

- First business slice is exact Customer/Order/Ticket plus reference handoff to M06.
- Cache is off initially. One call per step is default; finite pages require explicit plan and
  accepted cursor binding.
- DRAFT/local source informs contracts but is not production availability evidence.
- This spec creates no plan/tasks/code, changes no other module contract and changes no checkpoint.

## Open questions and blockers

| ID | Decision/blocker | Owner | Unblocking condition |
| --- | --- | --- | --- |
| OQ-01 | Pre-limit asset/source/row/field/classification capability | L3-M01 + M08 | public shape + real adapter + adversarial PostgreSQL test |
| OQ-02 | Lossless M08-to-L3 authorization mapping | M08 + L3-M01 | compatibility decision and obligation-loss negatives |
| OQ-03 | CURRENT receipt/checksum/projection verification/echo | L3-M01/M04 | tampered-binding consumer test and completed-serving proof |
| OQ-04 | Cursor owner for principal/purpose/policy checksum | L3-M01 + M01/M08 | versioned contract + cross-context tests |
| OQ-05 | GET_ENTITY include flags vs separate queries | L3-M01 + M02/M03 | examples fix item kinds/call count |
| OQ-06 | Canonical L4 safe-error envelope/codes | shared contracts + M01/M03 | V1 schema and transport consumer tests |
| OQ-07 | Stable ordering and M03 page/call limits | L3-M01 + M02/M03 ops | published semantics + measured finite values |
| OQ-08 | Real serving acceptance | L3-M01/M04 owners | L3-CP00/02/03 evidence on one SHA with PostgreSQL/grants/race/recovery |

## Success criteria

- **L4-M03-SC01** 100% emitted hits match authorized organization, exact binding, eligible membership and
  artifact checksum; zero revoked/mismatched hits.
- **L4-M03-SC02** seven states and all locked normalized kinds round-trip without semantic loss.
- **L4-M03-SC03** every mandatory unsupported filter yields zero broad L3 reads and a stable error.
- **L4-M03-SC04** denied candidates have zero influence on limit/page/cursor; allowed 11th remains reachable.
- **L4-M03-SC05** all cross-tenant/snapshot/cursor/checksum negatives fail closed with zero protected leaks.
- **L4-M03-SC06** all five L3 statuses and REQUIRED/OPTIONAL semantics map distinctly; no false NO_MATCH.
- **L4-M03-SC07** repeated identical fixtures produce identical normalized output and call count.
- **L4-M03-SC08** once CP02 prerequisites exist, locked-corpus warm structured p95 target is <=1 second,
  with hardware/corpus/policy/manifest/calls/pages and warm/cold recorded; currently unproven.
- **L4-M03-SC09** capability never reports available while mandatory producer/filter/cursor/head evidence is
  GAP/BLOCKED.

## Acceptance checkpoints

1. Contract: matrices, compatibility decisions, owners and blocker tests reviewed.
2. Domain/application: mapper/invariants/bounded behavior pass deterministic fake-port tests.
3. Adapter/consumer: real L3-M01/PostgreSQL proves pre-limit filtering, binding and cursor.
4. Verification: CP02 vertical slice and CP06 E2E/security/race/performance pass on one immutable
   SHA; until then record `local candidate PASS; integration BLOCKED`.
