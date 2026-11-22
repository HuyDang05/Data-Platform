# Module Specification: L4-M06 - Metadata & Lineage Retriever

**Status**: DRAFT
**Owner**: Layer 4 M06
**Boundary**: Layer 4 - Governed Knowledge & Data Access
**Date**: 2026-11-22
**Source baseline**: local and remote `main` at `97f1409830dd8419acde56b6631a02ec7e8a22a2`

## Purpose and outcomes

L4-M06 is the Layer 4 read boundary for authorized metadata, snapshot authority and provenance.

It consumes only versioned public L3-M04 operations, validates one exact `SnapshotBindingV1`,
and emits bounded catalog or lineage evidence for L4-M07. After M08 PRE and before M02, M01 asks
M06 to resolve CURRENT or verify PINNED. After M03-M05 return hits, M01 executes M02-owned
LINEAGE/CATALOG steps through M06. M01 remains the sole orchestrator; M06 does not plan, authorize,
compose final assertions, mutate a head, or become a ninth Head Resolver.

Outcomes are exact completed bindings, producer-filtered catalog pages, verified typed chains,
real locators only when published, COMPLETE/PARTIAL/MISSING status and an honest M07 handoff.

### User stories

1. An authorized application pins the exact completed snapshot and detects stale/revoked access.
2. A catalog-only user sees permitted metadata but no content, excerpts, PII or protected IDs.
3. M07 traces a fact, chunk or relation using only producer-verified public links.
4. An auditor distinguishes complete, optional-gap and broken/unauthorized chains.
5. A security reviewer proves filters run before enumeration and through POST/revalidation.
6. An integration owner distinguishes code-proven behavior, design and blockers.

## Scope

### In scope

- Resolve CURRENT, verify exact PINNED and revalidate before response.
- Execute bounded public catalog, lineage and typed-reference operations.
- Validate tenant, manifest, receipt, artifact, reference, version and checksum.
- Preserve only published quality/review, source/evidence IDs and real locators.
- Normalize evidence and claim-specific COMPLETE/PARTIAL/MISSING gap codes.
- Return safe deterministic statuses and capability blockers.

### Out of scope

- M01 ingress/orchestration, M02 planning, M03-M05 retrieval, M07 composition or M08 policy.
- L3-M04 persistence/head mutation or direct L3/L2/L1 table/repository/internal DTO access.
- Loading raw PDF/Drive/Mongo/sealed content or internal chunk tables.
- Guessing links from filename, URL, text, name, business key or topology.
- Creating locators, facts, edges, pointers, checksums or upstream links.
- Code, plan/tasks, other-module edits or checkpoint changes in this phase.

## Actors and trust boundaries

| Actor | Trusted responsibility | M06 rule |
| --- | --- | --- |
| M01 | Order, deadline, response, audit | Calls PRE -> bind -> plan -> trace -> POST/revalidate. |
| M02 | Step, necessity, budget | M06 executes exactly; never adds fan-out. |
| M03-M05 | Hits and typed pointers | M06 verifies; never derives pointers. |
| M07 | Assertion-support mapping | Receives chain/status; M06 does not answer. |
| M08 | PRE, hit policy, POST | PRE precedes every read; M06 only narrows. |
| L3-M04 | Head/receipt/catalog/lineage truth | Public contracts only; no repair/direct DB. |

Metadata is not inherently public. Existence, title, path, collection, file ID, excerpt, count,
cursor and latency may disclose protected facts. Client/source content is untrusted and cannot
select a tenant, policy, hidden manifest, locator or traversal.

## Baseline and evidence classification

Verified at HEAD:

- local HEAD and remote `origin/main` are `97f1409830dd8419acde56b6631a02ec7e8a22a2`;
  `46515535...` is only an older baseline;
- L3-M04 source, persistence and capability-gated composition exist; and
- public DRAFT V1 head, receipt, reference-validation and lineage shapes exist.

- Head V1 models manifest/receipt/checksum/head token/projection versions; ResolveHead authorizes
  READ_HEAD and reports revoke/token mismatch.
- Lineage V1 models CURRENT/PINNED selector, anchor, direction, limit/max_edges, nodes/edges and gaps.
- Drive and Mongo source-reference values explicitly distinguish PRESENT, NOT_PROVIDED and
  NOT_APPLICABLE.
- M08 V1/V2 publishes entries, omissions, quality/review/lineage roots, access-policy/source/evidence
  references and checksums.
- M03-M05 provide reference candidates, but related contracts/checkpoints remain DRAFT/BLOCKED.
- `layer4/metadata_lineage.py` is a minimal wrapper, not a complete accepted M06 module.

Blocked despite code:

- no accepted public catalog query, receipt-read, explicit PINNED verification or revalidate API;
- ReadLineage ignores selector/max_edges; its repository returns edges but no hydrated nodes;
- anchor literals omit direct graph relation, document-element and citation kinds;
- generic completeness is not claim-type, selector, checksum or policy-filter proof;
- Head request lacks full M08 policy/filter context and receipt-state read;
- ResolveHead does not populate modeled projection versions; and
- internal catalog tables do not authorize SQL access. All L3 contracts remain DRAFT; L3-CP00 and
  CP02-CP06 remain BLOCKED, with CP01 DRAFT.

### Discrepancy register

| ID | Requirement / HEAD gap | Producer owner and M06 impact |
| --- | --- | --- |
| D-01 | CURRENT needs COMPLETED receipt, eligibility and tokens; head V1 does not attest all. | L3-M04 adds proof; verified binding/CP02 blocked. |
| D-02 | PINNED verification/history reason has no operation. | L3-M04+M08 add contract; deny by default. |
| D-03 | No filtered public catalog page. | L3-M04+M08; catalog blocked, no SQL/broad fallback. |
| D-04 | Trace ignores selector/max_edges and returns no nodes. | L3-M04 fixes semantics; current result cannot prove COMPLETE. |
| D-05 | Relation/document/citation anchors absent. | Producers version resolver; never guess. |

| D-06 | Completeness is generic, not claim-type. | L3-M04 exposes links; M06 normalizes only verified facts. |
| D-07 | Locator/run/L1 values are not hydrated publicly. | Upstream/L3-M04 publish fields/absence; no design-as-runtime claim. |
| D-08 | No explicit response-time binding/policy revalidate. | L3-M04+M08; required response fails closed. |
| D-09 | Cursor binds tenant/kind, not policy/principal/purpose/selector/filter. | Producer or M01/M08; continuation disabled. |
| D-10 | Real lineage/benchmark evidence absent. | Integration owner; local tests cannot promote checkpoints. |

## Request sequence and use cases

**UC-01 bind before planning**: M01 obtains M08 PRE, asks M06 once per permitted scope, and passes
only a verified CURRENT/PINNED binding to M02. Missing proof yields a safe blocked status.

**UC-02 trace a hit**: M06 accepts the exact typed ID/version/checksum and source/evidence pointers
from an M03-M05 hit, applies the same binding and plan limits, validates each returned link, and
emits verified subchain/gaps for M07.

**UC-03 catalog**: M06 calls an accepted producer-filtered catalog page. Catalog permission never
implies content permission. Until D-03 closes, it returns FILTER_UNSUPPORTED/BLOCKED.

**UC-04 response revalidation**: M06 rechecks the exact binding while M08 rechecks policy. A normal
v1->v2 change may retain v1 only when public authority says it remains eligible; otherwise M01
retries the whole request. Revoke/deny fails closed. M06 never patches v1 hits with v2 lineage.

## Public producer-capability matrix

Operation names below are logical requirements until the owner registers a versioned contract; this
spec does not assert suggested DTOs already exist.

| Required public operation | Producer owner | Consumer | Version / maturity at HEAD |
| --- | --- | --- | --- |
| Resolve CURRENT head | L3-M04 | L4-M06/M01 | `head-read` V1 DRAFT; incomplete for D-01 |
| Verify PINNED manifest | L3-M04 with M08 policy | L4-M06/M01 | Required; no public operation yet |
| Read receipt/eligibility | L3-M04 | L4-M06 | Receipt V1 DTO DRAFT; no public read operation |
| Read filtered catalog page | L3-M04 | L4-M06/L5 via L4 | Required; no public operation yet |
| Trace typed lineage | L3-M04 | L4-M06 | `lineage-read` V1 DRAFT; D-04 through D-06 open |
| Resolve typed reference/locator | L3-M04/upstream owner | L4-M06 | Validation receipt V1 DRAFT; hydrated resolver absent |
| Revalidate before response | L3-M04 and M08 | L4-M06/M01 | Required; no complete public operation yet |

| Capability | Producer -> consumer | Minimum input/output | Security/status/unlock |
| --- | --- | --- | --- |
| Resolve CURRENT | L3-M04 -> M06/M01 | org/scope/principal/purpose/filter -> exact manifest, COMPLETED receipt, eligibility, revoke, tokens | PRE first; CURRENT/NOT_READY/REVOKED/NOT_FOUND/DENIED/STALE; D-01 real race tests |
| Verify PINNED | L3-M04 -> M06/M01 | exact manifest/checksum/history reason/policy -> historical eligibility | no CURRENT fallback; VALID/STALE/REVOKED/DENIED; D-02 history tests |
| Read receipt | L3-M04 -> M06 | exact binding -> state/completeness/counts/omissions/projections | no enumeration; DTO exists, reader absent; tamper and PARTIAL/COMPLETED tests |

| Read catalog | L3-M04 -> M06 | binding + authorized filters + page budget -> permitted metadata/quality/review/cursor | filters before count/limit; OK/DENIED/FILTER_UNSUPPORTED; D-03 leakage tests |
| Trace lineage | L3-M04 -> M06 | binding + typed ID/version/checksum + direction/depth/edge/page budget -> verified nodes/edges/gaps | selector enforced; D-04-D-06 cycle/mismatch tests |
| Resolve locator | L3-M04/upstream -> M06 | typed ref identity + binding -> exact locator/source/run fields with explicit availability | no inference; RESOLVED/MISSING/DENIED/MISMATCH; D-05/D-07 tests |
| Revalidate | L3-M04/M08 -> M06/M01 | prior binding/head token + policy checksum -> still eligible/retry/revoke/deny | response fails closed; D-08 race tests |

M06 requirements are validation, narrowed bounded calls, exact preservation, mismatch rejection,
completeness/error normalization and M07 handoff. L3-M04 requirements are selector/filter
enforcement and registry/head/receipt/catalog/lineage truth. An M06 fake test cannot satisfy a
producer requirement or promote a real gate.

## Logical inputs and outputs

Inputs: server-owned M08 context; one scope intent or accepted M02 step; one exact binding for
post-hit work; exact M03-M05 typed pointer; finite deadline/depth/edges/pages/calls/limit; and
producer capability proof. Missing/conflicting authority makes zero L3 calls.

Outputs are: (1) exact binding result with manifest/receipt/eligibility/tokens; (2) permitted
catalog items with classification, quality/review and safe cursor; and (3) verified typed
lineage links with real locator/source/run facts, completeness, gaps and M07 instruction.

The initial result shape is logical. Plan work must define strict versioned M06 contracts.
Unknown major versions fail closed; changed selector, completeness, locator, policy or error
semantics require V2 and producer-consumer tests.

## Manifest, receipt and snapshot invariants

- Manifest completeness COMPLETE/PARTIAL is distinct from receipt state COMPLETED. A PARTIAL
  manifest may serve only its accepted subset after a COMPLETED receipt.
- Only PUBLISHED, accepted, materialized and eligible entries may appear; omissions never become
  retrievable artifacts.
- One scope keeps one organization/manifest/version/checksum/receipt across catalog, hits and
  lineage. No implicit latest under PINNED.
- Matching ID with wrong version/checksum/root is an integrity failure, never COMPLETE.
- CURRENT v2 excludes an artifact removed from v2; v1 needs authorized explicit PINNED.
- M06 never imports M08/L3 internals to fill a public gap.

## Evidence chain and completeness

Each admitted link has typed public identity, version/checksum, producer, tenant/scope/manifest,
state and public reference. Availability is PRESENT, NOT_PROVIDED or NOT_APPLICABLE. Locator
requirements depend on source/claim type; a valid page/span without a line is not automatically
missing.

| Hit/claim | Mandatory links for COMPLETE | Optional/PARTIAL | MISSING and M07 rule |
| --- | --- | --- | --- |
| PDF citation/element | exact locator/map; artifact; published membership; source reference | line if page/span valid; optional Drive/L2/L1 fields | unverifiable locator/artifact/source/mismatch/deny; assertion unsupported |

| Mongo record | exact source-record ref; artifact/membership; published collection + `_id` or equivalent | provider checksum and optional public run/L1 | business key/name substitution or required source absent; never infer |
| Accepted fact | fact ID/version/checksum, ACCEPTED, evidence IDs, artifact/manifest and required evidence root | confidence/review and optional upstream | confidence-only/rejected/mismatch; factual assertion unsupported |
| Vector chunk | chunk and citation-map ID/version/checksum, artifact/membership, evidence/source pointers | authorized excerpt/locator and optional upstream | internal chunk lookup or unverifiable map; relevance alone is not proof |

| Graph node | stable identity/version/checksum where public, membership, required node evidence | type-specific upstream | topology/name only, wrong snapshot or missing required pointer; cannot prove another relation |
| Graph relation | exact relation ID/version/checksum/endpoints/direction, membership, relation evidence | endpoint evidence and optional upstream | missing resolver/evidence or node-evidence substitution; edge assertion unsupported |
| Catalog metadata | exact object/asset/source/manifest, authorized projection, binding/classification | permitted quality/review/locator | unsupported filter/denied field/outside binding; metadata visibility never grants content |

COMPLETE means every claim-type mandatory link is verified, policy-allowed and consistent.
PARTIAL means mandatory minimum proof is valid but named optional links are NOT_PROVIDED.
MISSING/MISSING_REFERENCE means a mandatory link is absent, broken, mismatched, unresolved,
unauthorized or unsupported. Valid remaining links may be described safely but cannot fully support
the assertion. Dependency unavailable, timeout, denial and filter unsupported are operational or
security states, not evidence absence.

## Domain invariants

- INV01: M08 PRE precedes every head/PINNED/catalog/lineage call.
- INV02: one immutable binding per scope; no latest fallback or same-scope mixing.
- INV03: public contracts only; no table, repository or internal DTO.

- INV04: typed references only; no filename, URL, text, name or topology inference.
- INV05: mandatory filters execute before count/limit/page/traversal.
- INV06: only published/materialized/eligible accepted membership serves.
- INV07: ID equality never compensates for version/checksum mismatch.
- INV08: completeness is claim-type specific and never hides gap codes.
- INV09: node evidence cannot prove a graph edge.
- INV10: depth/edges/pages/calls/limit/deadline are finite; cycles terminate.
- INV11: deny/revoke/stale/unavailable/timeout are not no-match/no-evidence.
- INV12: protected content/metadata cannot leak through error/audit/cursor/cache.
- INV13: response-time revoke/invalid receipt/lost policy fails closed.
- INV14: fixed input/binding/policy yields deterministic chain/status.
- INV15: M06 writes or invents nothing.

## Functional requirements

- **L4-M06-FR01** accept only server-owned authorization, one coherent scope intent or accepted
  LINEAGE/CATALOG step, exact binding, capability proof and finite budget.
- **L4-M06-FR02** make zero calls for absent/expired/cross-org/out-of-scope authority.
- **L4-M06-FR03** resolve CURRENT only through public L3-M04 after PRE.
- **L4-M06-FR04** require exact manifest/receipt/checksums, receipt COMPLETED, eligibility,
  revocation state and required projection tokens before a verified CURRENT binding.
- **L4-M06-FR05** verify PINNED only with exact identity, reason and M08 authorization; never
  fallback to CURRENT.
- **L4-M06-FR06** preserve one binding per organization/scope through all branches.

- **L4-M06-FR07** distinguish PARTIAL manifest from COMPLETED receipt and exclude omissions.
- **L4-M06-FR08** run catalog only when mandatory tenant/asset/source/field/classification filters
  are producer-supported before count/limit/cursor.
- **L4-M06-FR09** catalog-only output excludes raw values, PDF text, PII and protected locator/title;
  POST remains mandatory.
- **L4-M06-FR10** accept only exact typed hit/reference identities from M03-M05 or authorized catalog.
- **L4-M06-FR11** map each kind to an accepted public operation; unsupported kind is a blocker with
  no internal fallback.
- **L4-M06-FR12** validate every node/edge against org, scope, selector, manifest, artifact,
  reference, version/checksum, membership and policy.

- **L4-M06-FR13** reject cross-snapshot, revoked, superseded-as-current, conflicting or orphan links.
- **L4-M06-FR14** preserve real availability/locator semantics; never create page/line/span, Drive
  revision/checksum, Mongo collection/`_id`, run or L1 reference.
- **L4-M06-FR15** preserve producer-declared code-point citation offsets; never convert to bytes.
- **L4-M06-FR16** compute completeness with the claim matrix, not link count or confidence.
- **L4-M06-FR17** return deterministic gap codes and safe subchains without claiming full provenance.
- **L4-M06-FR18** require relation-specific graph evidence; endpoint evidence cannot substitute.

- **L4-M06-FR19** stop on exact repeat/cycle or any depth/edge/page/call/limit/deadline bound.
- **L4-M06-FR20** disable continuation until cursor binds tenant, principal, purpose, policy,
  selector, anchor, filters and traversal identity.
- **L4-M06-FR21** distinguish NOT_FOUND, DENIED, STALE_PIN, REVOKED, RECEIPT_NOT_COMPLETED,
  REFERENCE_MISSING, CHECKSUM_MISMATCH, FILTER_UNSUPPORTED, STORE_UNAVAILABLE and DEADLINE.
- **L4-M06-FR22** retry only bounded transient reads; never auth/tenant/policy/checksum/reference/pin.
- **L4-M06-FR23** REQUIRED failure emits no supported conclusion; OPTIONAL may degrade only when plan
  and claim type allow it.

- **L4-M06-FR24** revalidate binding and M08 policy before response; head change keeps an eligible
  pin or retries the whole request, while revoke/deny fails closed.
- **L4-M06-FR25** never fallback to L3 SQL, M08 internals, L2/L1 tables, raw sources, internal chunks
  or another manifest.
- **L4-M06-FR26** diagnostics contain only safe correlation, operation, allowed IDs, outcome,
  bounded counts and latency; never content, token, secret, PII or protected IDs.
- **L4-M06-FR27** initial profile has no cache; future cache binds tenant/principal/purpose/policy/
  binding/reference and invalidates on revoke.
- **L4-M06-FR28** separate fake/consumer evidence from real integration and never change checkpoint.
- **L4-M06-FR29** unknown major or changed selector/filter/completeness/locator/error fails closed.
- **L4-M06-FR30** tell M07: complete support, partial trace with optional gaps, or unusable support.

## Security and failure model

| Condition | M06 outcome | Payload / retry / M07 rule |
| --- | --- | --- |
| verified chain | SUCCEEDED_COMPLETE | permitted chain; may support matching assertion |
| optional link absent | SUCCEEDED_PARTIAL | chain + exact optional gaps; M07 PARTIAL |
| authorized no object | NOT_FOUND | none; distinct from denial |
| required link broken | REFERENCE_MISSING | safe subchain; assertion unsupported |
| version/checksum mismatch | CHECKSUM_MISMATCH | integrity failure; no retry |
| denied/wrong tenant | DENIED | concealed existence; no retry |
| stale PINNED | STALE_PIN | no CURRENT fallback |
| revoked | REVOKED | fail closed |
| invalid receipt | RECEIPT_NOT_COMPLETED | no serving |

| filter unsupported | FILTER_UNSUPPORTED | zero broad fetch; producer blocker |
| dependency unavailable | STORE_UNAVAILABLE | bounded transient retry only if planned |
| deadline/budget | DEADLINE_EXCEEDED/BUDGET_EXHAUSTED | discard late output; REQUIRED fails |

Wrong tenant/denied resource must not be distinguishable by title, locator, count, cursor, timing,
cache or error. Audit/logs contain safe correlation, operation, allowed scope/reference, outcome and
duration only; never query text, PDF/Mongo content, excerpt, token, secret, PII, SQL/table/DSN or
protected cross-tenant IDs.

## Data ownership

M06 owns no durable business, catalog, lineage, policy, manifest or receipt data. It owns only
request-local validated values and future versioned M06 DTOs. L3-M04 owns catalog persistence; M08
owns policy; M07 owns assertion-support mapping. M06 creates no schema/write port/retention rule.

## Acceptance scenarios

All use fixed synthetic IDs and exact checksums. Default context: org-a, support-1, case-review,
policy-7 checksum p*64; scope run-lineage-1; CURRENT manifest-v2/version 2/checksum m*64 and
COMPLETED receipt-v2/checksum r*64. Each test asserts exact public calls, chain/status and forbidden
fallback.

1. **L4-M06-AC01 PDF complete**: a published citation with verified page/span or line, map identity,
   artifact and public links traces to permitted Drive file ID/revision, sealed checksum, L2 run and
   L1 ref when defined; versions match, COMPLETE, and no raw PDF is loaded.
2. **L4-M06-AC02 Mongo source**: Customer C or Order O traces by exact source-record reference to
   published collection/`_id` or equivalent, never business key/name/text.

3. **L4-M06-AC03 Accepted fact**: fact ID/version/checksum, ACCEPTED disposition, evidence IDs,
   artifact and exact manifest match; confidence stays metadata and never replaces evidence.
4. **L4-M06-AC04 Vector map**: chunk citation-map ID/version/checksum and pointers hydrate locator/
   text only through an authorized public resolver; missing capability is a gap, not internal read.
5. **L4-M06-AC05 Graph edge**: relation ID/version/checksum without edge evidence uses a public
   relation-evidence resolver or returns MISSING_REFERENCE/BLOCKED; node evidence is not substituted.
6. **L4-M06-AC06 Required gap**: one missing/wrong-checksum mandatory link gives MISSING_REFERENCE;
   safe valid links remain descriptive and M07 cannot assert the affected fact.

7. **L4-M06-AC07 Optional gap**: mandatory citation/manifest/source minimum is valid but an explicit
   optional upstream link is NOT_PROVIDED; status PARTIAL names the gap and never says COMPLETE.
8. **L4-M06-AC08 PARTIAL omission**: PARTIAL manifest with accepted PDF A, omitted B and COMPLETED
   receipt serves/traces A only; B never appears as current evidence.
9. **L4-M06-AC09 CURRENT/PINNED**: v2 removed v1 artifact; CURRENT excludes v1. Exact PINNED v1 works
   only with historical permission/reason and never falls forward.
10. **L4-M06-AC10 Head race**: v1->v2 after resolve retains eligible v1 or retries the whole request;
    never mixes v2 lineage. Revoke/new deny fails closed before response.

11. **L4-M06-AC11 Denial**: wrong tenant, denied asset/source or field returns no metadata, title,
    locator, excerpt, count, cursor or timing existence signal and makes no broad call.
12. **L4-M06-AC12 Catalog-only**: returns permitted metadata only; no raw PDF text, record value, PII
    or protected source ID, and POST masking remains mandatory.
13. **L4-M06-AC13 Filter unsupported**: producer cannot filter before pagination; M06 returns
    FILTER_UNSUPPORTED and never reads 100 broad entries then filters locally.
14. **L4-M06-AC14 Cycle**: repeated/cyclic graph terminates within depth/edge/call budget, dedupes
    exact identity/version/checksum and keeps distinct versions separate.

15. **L4-M06-AC15 Determinism/isolation**: same reference/binding/policy yields same chain/status;
    changed checksum/policy/binding cannot reuse cursor/cache/result.
16. **L4-M06-AC16 Dependency absent**: unavailable/missing L3-M04 public operation returns
    unavailable/BLOCKED; no SQL, M08 internal, raw source or owner repository fallback.
17. **L4-M06-AC17 Timeout**: REQUIRED lineage timeout yields no supported conclusion; OPTIONAL may
    become M07 PARTIAL only if plan and claim permit; timeout is not missing evidence.
18. **L4-M06-AC18 Code points**: citation offsets remain code points; unverifiable map creates a gap,
    never invented page/line or byte conversion.
19. **L4-M06-AC19 Midflight revoke**: revoke after trace is stopped by binding/policy revalidation and
    POST; earlier success/cache cannot bypass it.

## Edge cases and assumptions

Edge cases include missing/non-COMPLETED receipt; PARTIAL manifest with no accepted target entry;
same display ID in another tenant/manifest; duplicate edge ID with different checksum; VERIFIED
nodes connected by BROKEN required edge; page/span without line; Drive modified time without
revision/checksum; Mongo collection/`_id` without provider checksum; relation topology without
edge-evidence resolver; cursor issued before revoke; late optional result; and multiple scopes with
independent versions.

Assumptions: M08 provides server-owned PRE/hit/POST/revalidation; M01 owns both M06 call positions
and whole-request retry; M02 owns steps/necessity/budgets; M03-M05 preserve exact pointers; L3-M04
remains DRAFT/capability-gated; history is deny-by-default; catalog access does not grant content;
initial M06 has no cache or continuation.

## Measurable success criteria

- **SC-01** 100% admitted bindings have exact tenant/scope/manifest/receipt; zero same-scope mixing.
- **SC-02** 100% admitted links match typed identity/version/checksum and snapshot; zero inferred links.
- **SC-03** 100% claim chains receive deterministic COMPLETE/PARTIAL/MISSING and exact gaps.
- **SC-04** all 19 scenarios automated; unauthorized fixtures leak zero content/title/locator/count/cursor.
- **SC-05** REQUIRED missing/unavailable lineage yields zero supported conclusions.
- **SC-06** traversal never exceeds plan bounds and every cycle terminates.
- **SC-07** fixed inputs reproduce identically; changed policy/checksum/binding rejects reuse.
- **SC-08** warm structured/lineage p95 is measured against proposed <=1 s with p50/p95,
  environment, corpus, pins, call count, cache state and breakdown; unmet/unmeasured stays blocker.
- **SC-09** real CP06 covers v1->v2, omissions, revoke/policy, catalog-only, gaps and real stores on
  one immutable SHA before any PASS claim.

## L4 BR/NFR alignment

| Rule | M06 application |
| --- | --- |
| BR-01/04/08 | PRE, producer-filtered reads, POST and non-leaking metadata/errors. |
| BR-02/03/09 | exact scope binding, accepted COMPLETED subset, isolated no-cache profile. |
| BR-05/06 | claim-specific evidence and exact typed IDs only. |
| BR-07 | bounded work and honest REQUIRED failures. |
| BR-10 | request-local read-only behavior. |
| NFR-01/02 | tenant/snapshot/evidence correctness and determinism. |
| NFR-03/04 | measured latency and bounded depth/edge/page/call cost. |
| NFR-05/06 | honest capability plus versioned producer-consumer evidence. |

## Requirement traceability

| FRs | ACs | Minimum test class | Gate |
| --- | --- | --- | --- |
| FR01-FR07 | AC08-AC10, AC16 | contract consumer; snapshot/receipt/current-pin/revoke race | CP00/CP02 |
| FR08-FR09 | AC11-AC13 | catalog pagination/filter security; catalog-only | CP00/CP06 |
| FR10-FR18 | AC01-AC07, AC18 | chain domain; typed producer consumer; checksum/locator | CP00/CP02/CP05 |
| FR19-FR20 | AC14-AC15 | cycle/budget/cursor/determinism | CP02/CP05 |
| FR21-FR23 | AC06, AC16-AC17 | error/retry/required-optional resilience | CP02/CP05 |
| FR24 | AC10, AC19 | snapshot/policy race; real integration | CP02/CP06 |
| FR25-FR29 | AC11, AC13, AC15-AC16, AC19 | architecture/security/schema/dependency | CP00/CP06 |
| FR30 | AC01-AC07, AC17 | M07 assertion-support/compound evidence | CP05 |

Required classes: domain chain, public-contract consumer, real L3-M04 integration, security negative,
snapshot/revoke race, catalog pagination, architecture and performance.

## Acceptance checkpoints

1. **L4-CP00**: operation matrix identifies owner, consumer, version, fields, errors, policy,
   maturity and unlock test. D-01-D-10 keep named owners. This spec changes no status.
2. **L4-CP02**: M03 hit -> M06 lineage -> M07 assertion/citation through M08 PRE/POST. Fake tests
   are local candidates; real integration stays BLOCKED until immutable L3-M04 evidence.
3. **L4-CP05**: compound structured/vector/graph evidence retains exact lineage and
   COMPLETE/PARTIAL/MISSING; graph node evidence never replaces edge evidence.
4. **L4-CP06**: real stores cover v1->v2, omissions, revoke/policy, catalog-only, gaps, dependency
   failure and latency with p50/p95, environment, corpus, pins, cache/calls and breakdown.

## Open verification facts and blockers

No scope clarification marker remains.

| Fact/blocker | Owner / required evidence |
| --- | --- |
| Attested CURRENT with COMPLETED receipt/tokens | L3-M04; PARTIAL/COMPLETED, mismatch, revoke tests |
| Exact PINNED/history transport | L3-M04+M08; valid/denied/revoked tests |
| Filtered public catalog/cursor/count | L3-M04+M08; denied-first-page, catalog-only tests |
| Selector/max-edge and hydrated nodes | L3-M04; CURRENT/PINNED/node/edge/checksum tests |
| Relation/document/citation resolver | L3-M03/L3-M04/upstream; typed fixtures |
| Source/locator/run/L1 fields | upstream/L3-M04; Drive/Mongo E2E and explicit absence |
| Response revalidation | L3-M04+M08+M01; head/revoke/policy race |
| Secure cursor binding | L3-M04 or M01/M08; cross-context rejection |
| Real CP06/benchmark | integration owners; actual services, commands/results, immutable SHA |

Specification review means M06 is ready for `$speckit-clarify` or `$speckit-plan` around explicit
blockers. It does not mean implementation exists, producer contracts are promoted, capabilities
are enabled, checkpoints pass, or runtime/checkpoint files changed.
