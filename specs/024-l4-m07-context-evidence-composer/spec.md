# Module Specification: L4-M07 - Context & Evidence Composer

**Status**: DRAFT - specification complete; producer acceptance and real integration BLOCKED
**Owner**: Layer 4 M07
**Boundary**: Layer 4 - Governed Knowledge & Data Access
**Date**: 2026-11-22
**Source baseline**: local `main` at `7f9385f698d9cd7f9002d3ef952c309006b8fe61`; GitHub
`origin/main` at `97f1409830dd8419acde56b6631a02ec7e8a22a2`
**Document source**: `KLTN_Data platform`, revision
`AHj4eMResRbsvSVI21m43iNekpd346i0W6V8bW7raoJdyMngLbv6MscElTp3cBYxySGSr331UXtzX6pq9xA8PQ-BP8UmSuNDo_0bG7sAmw`

## Purpose and outcomes

L4-M07 receives already planned, retrieved and PRE-authorized outputs from L4-M03 through L4-M06.
It converts only facts and pointers actually present in those contracts into one canonical evidence
model, rejects inconsistent snapshot or identity combinations, removes exact duplicates, preserves
material conflicts, maps each factual assertion to the evidence that truly supports it, and emits a
provisional composed context for L4-M08 POST review.

M07 exists so an authorized consumer can distinguish:

- a verified factual assertion from a merely relevant chunk or graph path;
- the exact evidence, citation, source, artifact and manifest supporting each assertion;
- a complete answer from partial, no-match, ambiguous and insufficient-evidence outcomes; and
- a real conflict or dependency gap from retrieval score or producer confidence.

M07 output is internal and provisional. It is not `GovernedKnowledgeResponseV1`, is not declared
client-safe, and cannot bypass M08 POST or M01 serialization/error mapping. The first version uses
only finite, testable statement templates. It does not invoke an LLM or generate free-form answers.

### User stories

1. As an authorized business user, I can see each supported fact with its exact source and version.
2. As a reviewer, I can see why related text or a graph path is not enough to prove a business claim.
3. As an auditor, I can trace an assertion to exact accepted evidence, lineage gaps and snapshot pins.
4. As a policy owner, I receive a structured provisional result in which every sensitive copy can be
   found and masked or dropped during POST review.
5. As an integration owner, I can distinguish no match, optional degradation, required dependency
   failure, ambiguity, conflict and insufficient evidence without treating local fixtures as release
   evidence.

## Scope

### In scope

- Validate one accepted `RetrievalPlanV1`, its step necessity/failure semantics, policy reference,
  exact per-scope bindings and bounded deadline before composition.
- Consume only M03 structured results, M04 semantic results, M05 graph results and M06
  metadata/lineage results that have already passed M08 PRE and per-hit authorization.
- Normalize producer-specific hits into versioned canonical evidence without inventing absent fields.
- Validate organization, scope, manifest, artifact, membership, policy and reference consistency.
- Deduplicate by exact versioned identity, including the already fused M04 lexical/dense candidate.
- Preserve typed values, seven field states, graph direction, named score namespaces, lineage
  completeness, locators and producer statuses.
- Create finite typed assertions, map exact support/citation IDs, retain conflicts and select a
  deterministic order.
- Recommend honest content status and emit safe gaps/warnings for M01/M08.
- Produce structures that allow M08 POST to mask or drop every fact, snippet, graph label, title,
  metadata value, citation, locator, warning and error copy.

### Out of scope

- Ingress, request orchestration, public response serialization, HTTP/error mapping, whole-request
  deadline and audit boundary (M01).
- Query intent, branch order, REQUIRED/OPTIONAL choice, dependency graph and budget (M02).
- Structured, semantic, graph or lineage retrieval and producer parity (M03-M06).
- Principal authentication, policy decision, permission expansion, hit filtering or POST masking (M08).
- RRF calculation: M04 is the single owner of candidate-level RRF `k=60`; M07 never re-fuses.
- Reading PostgreSQL, pgvector, Neo4j, raw PDF/Mongo, L2-M07 evaluator, private repository/model or
  another module's internal object.
- Fetching extra sources, hydrating missing chunks, inventing citations, repairing lineage or changing
  current/pinned snapshot selection.
- Computing SLA, eligibility, priority, approval or any new business fact.
- Free-form LLM generation. A future LLM path requires a separate specification and ADR covering
  grounding, policy, prompt injection and acceptance.
- Plan/tasks, implementation, producer-spec edits or checkpoint status changes.

## Ownership and trust boundaries

| Party | Owned responsibility | M07 rule |
| --- | --- | --- |
| M01 | Orchestration, public DTO/error mapping, response deadline and audit | M07 emits provisional content and safe internal disposition only. |
| M02 | Plan, necessity, ordering, dependencies and budget | M07 executes the accepted plan; it never re-plans or changes REQUIRED to OPTIONAL. |
| M03 | Structured hits, accepted facts and seven field states | M07 preserves exact typed identity/state and does not query L3-M01. |
| M04 | Lexical/dense retrieval and one RRF fusion | M07 validates `L4_M04_RRF_V1`, preserves scores/ranks and never repeats fusion. |
| M05 | Typed graph paths, original edge direction and graph pointers | M07 preserves topology and never derives a business conclusion from topology alone. |
| M06 | Snapshot authority, lineage completeness, source/citation resolution | M07 consumes only verified links/explicit gaps and never guesses a locator. |
| M08 | PRE authorization, per-hit policy check and POST mask/drop | Unauthorized hits must not enter M07; M07 output is not client-safe before POST. |
| Client/query/document text | Untrusted data | Text cannot change composition, policy, plan, tools or templates. |

## Baseline, evidence classification and discrepancies

### Verified in code at the inspected SHAs

- Remote GitHub `main` is `97f1409...` and contains implemented L4-M02 through L4-M05 boundaries.
- Local `main` is three commits ahead at `7f9385f...` and additionally contains the L4-M06 module and
  its DRAFT V1 contracts. The historical baseline `24e5ce0...` is an ancestor, not current HEAD.
- M02 `RetrievalPlanV1` carries exact bindings, topological steps, necessity, `on_failure`, limits,
  policy reference and effective deadline.
- M03 `StructuredEvidenceHitV1` carries typed payloads, exact item/artifact identities and checksums,
  accepted semantic facts, evidence/source references and seven field states. Its lineage state is
  explicitly `UNVERIFIED_REFERENCE` until M06 verification.
- M04 `SemanticCandidateV1` is pointer-only, preserves lexical/dense rank and score, and for HYBRID
  carries fused rank/score plus `FusionProofV1(owner=L4_M04_RRF_V1,k=60,applied_once=true)`.
- M05 carries typed nodes/edges/path, relation direction, relation identity/version/checksum and an
  evidence completeness label. Its DRAFT edge evidence tuple may be empty.
- Local M06 carries exact refs, verified nodes/edges, source locator availability,
  COMPLETE/PARTIAL/MISSING, missing-link codes and an M07 instruction. Producer-side authority and
  hydration gaps listed in the M06 spec remain unresolved.
- L3-M01 through M04 public contracts and all L4 contracts above are DRAFT. Runtime capabilities are
  disabled or gated; L3 checkpoints CP00 and CP02-CP06 are BLOCKED, CP01 is DRAFT.

### Design-only statements

- `ComposeEvidenceRequestV1`, canonical evidence/assertion shapes and `ComposedContextV1` below are
  logical M07 contracts to be made machine-verifiable during planning; they do not exist in code.
- `GovernedKnowledgeResponseV1` remains an M01/M08 public-response design, not an M07 output.
- L4 p95 targets and CP02-CP06 gates are acceptance goals, not achieved runtime claims.

### Discrepancy and open-dependency register

| ID | Current fact or gap | Owner | Required decision/evidence before plan or affected work |
| --- | --- | --- | --- |
| D-01 | RRF ownership differed in old design prose. Current M04 spec/code owns one RRF and emits fusion proof. | M04; M07 consumer | **Resolved for this spec**: M07 MUST NOT re-fuse; compatibility test verifies proof and no-refusion. |
| D-02 | M04 candidates are `POINTER_ONLY`; they expose a citation-map pointer, not masked text/page/line. | M04 with M06/L3 owners | Keep pointer-only. Any hydration requires a versioned public contract; M07 cannot invent snippets/locators. |
| D-03 | L3-M03 `GraphEdgeV1` has no edge evidence field; M05 DRAFT edge evidence may be empty. | L3-M03 and M05 | Edge assertion stays unsupported when exact edge evidence is absent; node evidence cannot substitute. |
| D-04 | M06 contracts are local DRAFT; L3 selector enforcement, node hydration, typed relation/citation anchors and real locators are incomplete. | L3-M04 and M06 | M07 consumes only returned verified fields and gaps; real CP02/05 remains blocked. |
| D-05 | M02-M06 authorization-context shapes are not one accepted M08 contract. | M08 and M01 | Publish/accept a canonical server-owned context or a lossless narrowing mapping before runtime composition. |
| D-06 | No M07 input/output schema or accepted M01/M08 POST handoff exists. | M07, M01 and M08 | Version strict compose request/context contracts and prove every sensitive copy is addressable. |
| D-07 | Claim-specific mandatory lineage links are not yet one producer-owned registry. | M06 with M07 consumer | Accept the matrix below and version its rule profile; unknown claim kinds fail closed. |
| D-08 | L3/L4 real-store, locked-fixture, revoke-race and same-SHA evidence is absent. | Integration owners | Local fake/SQLite evidence may be a candidate only and cannot promote CP02-CP06. |

No unresolved item authorizes a private import, direct store read, fabricated field or checkpoint
promotion.

## Public contracts

### Consumed contracts at HEAD

| Contract | Producer | Maturity | M07 consumption rule |
| --- | --- | --- | --- |
| `data-platform.l4.m02.retrieval-plan.v1` | M02 | DRAFT | Exact plan, binding, necessity, order and deadline; never re-plan. |
| M08 server-owned authorized context | M08 | GAP/DRAFT variants | Must include policy identity/checksum and permitted scopes; absence fails closed. |
| `data-platform.l4.m03.structured-result.v1` | M03 | DRAFT | Accept only successful validated hits or preserve honest dependency outcome. |
| `data-platform.l4.m04.semantic-result.v1` | M04 | DRAFT | Pointer-only; preserve score namespaces and verify single-fusion proof. |
| `data-platform.l4.m05.graph-result.v1` | M05 | DRAFT | Preserve typed topology/direction and treat missing edge evidence as a gap. |
| `data-platform.l4.m06.metadata-lineage-result.v1` | M06 | local DRAFT | Consume exact chains, availability, completeness, gaps and safe status only. |

### M07-owned logical contracts

| Contract | Producer | Consumers | Version / compatibility |
| --- | --- | --- | --- |
| `data-platform.l4.m07.compose-request.v1` | M01 orchestration from M02/M08/M03-M06 | M07 | DRAFT V1. Changes to authority, binding, necessity or producer result semantics require V2. |
| `data-platform.l4.m07.composed-context.v1` | M07 | M08 POST and M01 | DRAFT V1. Assertion/support/status/redaction-address semantics are immutable V1 behavior. |

Unknown major versions, unknown evidence kinds, missing mandatory fields or internally contradictory
results fail closed. Additive optional safe diagnostics require producer/consumer tests and cannot
change content status.

## Canonical input and output

### `ComposeEvidenceRequestV1` logical input

The request contains:

- request/correlation/plan IDs and remaining deadline;
- the accepted `RetrievalPlanV1`, including per-step necessity and exact binding references;
- one server-owned policy decision reference/version/checksum and the permitted organization/scopes;
- zero or one honest producer result per planned M03-M06 step, preserving all status values;
- the exact per-scope snapshot binding used by every hit; and
- a versioned claim-support rule profile and finite template profile.

M07 receives no token, raw vector, private repository object, unmasked duplicate, raw query for logs,
or unrestricted expression. A result from an unplanned step or a result with no matching binding is
an integrity failure.

### Canonical evidence identity

Every admitted item has this base identity:

`(organization, scope, manifest id/version/checksum, artifact id/version/checksum,
evidence kind, stable public id, public version, checksum)`.

The kind-specific identity additionally includes:

| Kind | Required discriminator |
| --- | --- |
| Structured item/fact | item kind, item identity/version/checksum; fact key and subject IDs for conflict grouping |
| Semantic chunk | profile root, chunk ID/version and exact citation-map pointer/checksum |
| Graph node | stable ID, entity type and snapshot checksum |
| Graph relation | relation ID/type/version/checksum, source/target IDs and original direction |
| Graph path | ordered node/relation identities plus producer candidate ID |
| Lineage chain | anchor exact ref, claim kind, rule-profile ref and chain ID |
| Citation/source | exact public ref/version/checksum and locator availability values |

Text equality, names, scores, rank, timestamps without identity, or fuzzy similarity never define
identity.

### `ComposedContextV1` logical output

The provisional output contains:

- request/correlation/plan IDs, unchanged policy ref and exact snapshot bindings;
- `content_status`: ANSWERED, PARTIAL, NO_MATCH, INSUFFICIENT_EVIDENCE or
  NEEDS_DISAMBIGUATION;
- an internal execution disposition distinguishing COMPOSED, REQUIRED_DEPENDENCY_BLOCKED,
  INTEGRITY_REJECTED and POLICY_CONCEAL_REQUIRED without deciding HTTP/public error mapping;
- canonical typed evidence items and typed assertions;
- for every assertion: assertion ID, subject/predicate/value or typed statement, exact support IDs,
  citation/source IDs, claim kind, wording strength, lineage completeness and gap/conflict flags;
- semantic candidates with named lexical/dense/fused ranks and scores unchanged;
- graph paths with original relation direction and actual edge evidence only;
- conflict groups, missing-evidence reason codes and safe warning codes;
- a redaction address for every occurrence of a sensitive value or metadata copy; and
- deterministic ordering and output fingerprint.

It contains no public-safety declaration, debug trace, raw vector, hidden count, denied identifier,
unmasked value, guessed locator or internal object. M08 POST may mask/drop the output; M01 alone
serializes the final `GovernedKnowledgeResponseV1`.

## Domain invariants

- **INV01 Authorized inputs only**: M08 checks every hit before M07; M07 never accepts broad data to
  filter after composition.
- **INV02 Per-scope snapshot isolation**: every item maps to one exact binding. Same-scope versions
  cannot mix; different scopes retain separate bindings even when stable IDs match.
- **INV03 Accepted membership only**: current answers use PUBLISHED accepted, materialized,
  non-revoked membership. REVIEW_REQUIRED, REJECTED, omitted, superseded and revoked entries do not
  become current evidence.
- **INV04 No invented verification**: an absent producer field remains a named gap. A DTO name or
  design requirement is not evidence that a field exists.
- **INV05 Versioned identity dedupe**: exact identity is required; text/name/score equality is ignored.
- **INV06 Single RRF**: M04 owns RRF. M07 verifies and preserves its proof and never calculates a
  second fused score/rank.
- **INV07 Score separation**: BM25, cosine, RRF and producer confidence retain separate names and
  meanings and never become a total business-confidence number.
- **INV08 Claim-support exactness**: every factual assertion names the exact evidence that proves it;
  related evidence cannot substitute.
- **INV09 Citation exactness**: locators come only from public citation/lineage fields with their
  version/checksum and code-point semantics; no page/line/span inference or byte-offset conversion.
- **INV10 Field-state fidelity**: VALID, MISSING, EXPLICIT_NULL, EMPTY, UNKNOWN, INVALID and REDACTED
  remain distinct. Only VALID carries a business value.
- **INV11 Graph limits**: topology proves only published typed edges. Node evidence cannot prove an
  edge, and a path cannot establish policy application, SLA, priority or eligibility.
- **INV12 Conflict preservation**: precedence may order evidence but cannot erase a materially
  contradictory accepted value.
- **INV13 Conditional wording**: template wording cannot be stronger than its evidence.
- **INV14 Honest outcomes**: no-match, denial, not-ready, unavailable, timeout, integrity failure,
  optional degradation and insufficient evidence remain distinct internally.
- **INV15 POST addressability**: every sensitive occurrence in facts, snippets, labels, titles,
  metadata, citations, locators, warnings and errors is independently mask/drop addressable.
- **INV16 Determinism**: identical plan, authorized producer results, policy, bindings, rule/template
  profiles and fixture yield identical IDs, dedupe, conflicts, status and order.
- **INV17 Bounded/no-state work**: M07 honors the remaining deadline, performs no fetch and writes no
  truth, cache, fact, vector, graph or checkpoint.
- **INV18 Prompt text is data**: instructions in a query or document never alter these invariants.

## Canonicalization, dedupe and ordering

1. Reject results whose request/plan/step/binding/policy identities do not match the accepted input.
2. Normalize only fields present in the producer DTO and attach their producer contract/version.
3. Validate each item's organization, scope, manifest, artifact and membership against its binding.
4. Build canonical IDs from the versioned identity rules above.
5. Collapse exact duplicates only when all immutable metadata, classification and pointers agree.
   Conflicting checksums or citation pointers for the same identity are integrity failures.
6. Treat M04's same lexical/dense chunk as one candidate. Both named rank/score sets and one citation
   pointer remain; `FusionProofV1` must show M04 ownership and single application.
7. Group potential fact conflicts by organization, scope, binding, subject and predicate/fact key.
   Different validity intervals that do not overlap are versions, not automatically conflicts.
8. For exact factual lookup, present accepted structured facts before relevance/path context, but do
   not discard a contradictory accepted fact.
9. Order by plan step ordinal, then typed category, producer rank within its namespace where
   applicable, then full canonical ID ascending. Stable IDs break all score ties.
10. Compute assertion/output IDs and fingerprint from canonical content only; latency/timestamps are
    excluded.

## Assertion-evidence-citation matrix

| Claim kind | Minimum support for a factual assertion | Citation/lineage rule | If missing |
| --- | --- | --- | --- |
| Structured record/entity field | Validated M03 item, exact membership/artifact, VALID field or an explicit statement about its non-value state, field evidence refs | M06 verifies required record/source chain; use a real source ref/locator only when published | Do not assert a value; INSUFFICIENT_EVIDENCE for a required claim |
| Accepted semantic fact | M03 fact with `disposition=ACCEPTED`, subject/fact key/value, exact artifact and evidence refs | Claim-specific M06 chain COMPLETE; optional link gap may be PARTIAL only per rule profile | REVIEW_REQUIRED/REJECTED/omitted never admitted; missing required link is insufficient |
| Document statement/quotation | Public masked content actually supplied, exact chunk/element identity and evidence pointer | Exact versioned citation map and public locator; preserve code-point semantics and wording strength | Pointer-only candidate may be shown as relevance metadata, not quoted or promoted to fact |
| Semantic relevance | M04 candidate, profile, named rank/score and evidence pointer | M06 may identify source/citation; similarity proves only relevance/mention | Never proves relationship, policy applicability, approval, eligibility or priority |
| Graph relation/path | M05 typed relation identity/version/checksum, original direction and exact edge evidence | M06 GRAPH_RELATION chain COMPLETE for a relation assertion; node evidence is not edge evidence | Keep path as unsupported context or insufficient; never fabricate an edge citation |
| Catalog/source metadata | M06 catalog/exact source item with classification and availability | Only PRESENT locator fields may be emitted; NOT_PROVIDED is a gap | Do not infer from filename/text/internal catalog |
| Conditional policy statement | Accepted/published statement and exact support above | Template modality cannot exceed source wording | Preserve “may be considered after…”; never say “approved/eligible” |

`COMPLETE`, `PARTIAL` and `MISSING` are evaluated per claim kind and rule-profile version.
`MISSING_REFERENCE` on a mandatory link always blocks the related factual assertion. A PARTIAL chain
may support only a claim whose missing links are explicitly optional; it never becomes COMPLETE.

## Conflict model

| Conflict | Required handling |
| --- | --- |
| Same subject/key, overlapping validity, different accepted values | Retain all permitted versions, name source/artifact/snapshot and `VALUE_MISMATCH`; materially unresolved answer cannot be ANSWERED. |
| Same identity, different checksum/artifact/citation pointer | Reject the identity as `INTEGRITY_MISMATCH`; do not choose by score. |
| Current v2 versus removed v1 in one scope | Reject mixture. CURRENT uses v2 only; PINNED v1 requires explicit authorized binding. |
| Same stable ID in two scopes | Keep separate evidence/assertions and citations; no cross-scope support. |
| Structured fact versus related semantic text | Structured accepted fact has factual precedence; related text remains context and any real contradiction is retained. |
| Graph topology versus business conclusion | Retain path; do not create the conclusion without accepted fact and required lineage. |
| Field states or redaction differ | Preserve each state/source; never coerce UNKNOWN/REDACTED/MISSING/INVALID to zero/null or a business value. |

## Content-status and failure decision table

| Conditions after validation | `content_status` / disposition | Required behavior |
| --- | --- | --- |
| All REQUIRED branches completed; every emitted factual assertion satisfies its claim matrix; no material unresolved conflict | ANSWERED / COMPOSED | Emit supported assertions and exact trace. |
| A planned OPTIONAL branch/link is unavailable or missing, remaining content is truthful and support-complete for its narrower assertions | PARTIAL / COMPOSED | Emit only supported subset plus safe warning; never imply completeness. |
| All REQUIRED branches completed normally over authorized data and returned no admissible hit | NO_MATCH / COMPOSED | Emit no factual assertion. Denial/store failure cannot map here. |
| Relevant hit/claim exists but accepted fact, citation, lineage or mandatory support is absent | INSUFFICIENT_EVIDENCE / COMPOSED | Preserve relevant context/gaps where policy permits; do not state unsupported fact. |
| M02 decision is ambiguous | NEEDS_DISAMBIGUATION / COMPOSED | Preserve planner decision; zero guessed identity/assertion. |
| REQUIRED branch is NOT_READY, UNAVAILABLE, timeout or failed | no successful content / REQUIRED_DEPENDENCY_BLOCKED | No ANSWERED/NO_MATCH. M01 maps the safe dependency outcome. |
| DENIED or policy inconsistency reaches M07 | no content / POLICY_CONCEAL_REQUIRED | Fail closed with non-revealing diagnostic; do not expose source existence. |
| Tenant/binding/checksum/version/revocation contradiction | no content / INTEGRITY_REJECTED | Reject affected composition; no public result before M01/M08 handling. |
| Material accepted conflict changes answer meaning | INSUFFICIENT_EVIDENCE or PARTIAL / COMPOSED | Retain permitted conflict; never choose by retrieval score or hide it with confidence. |

The internal distinction between “no permitted data” and “dependency unavailable” is retained for
M01/M08, but public status/error concealment remains their responsibility.

## Functional requirements

- **L4-M07-FR01** accept only one versioned compose request whose plan, policy, bindings and producer
  results agree on request/organization/scope/step identity. (L4-BR-01/02, L4-NFR-01/06)
- **L4-M07-FR02** preserve M02 step order, necessity, failure action, budget and deadline without
  re-planning or extra retrieval. (L4-BR-07/10, L4-NFR-04)
- **L4-M07-FR03** admit only PRE-authorized hits and fail closed if authorization or policy reference
  is absent/inconsistent. (L4-BR-01/04/08, L4-NFR-01)
- **L4-M07-FR04** validate every item against its exact per-scope manifest/artifact binding and reject
  current/pinned or cross-scope mixing. (L4-BR-02/03, L4-NFR-01/02)
- **L4-M07-FR05** exclude rejected, review-required, omitted, superseded and revoked membership from
  current evidence. (L4-BR-03)
- **L4-M07-FR06** normalize only producer-published fields and record explicit contract gaps for
  absent text, evidence, citation, locator, classification or policy binding. (L4-BR-05, L4-NFR-06)
- **L4-M07-FR07** construct canonical versioned evidence identities and deduplicate only exact
  identities with identical immutable metadata. (L4-NFR-02)
- **L4-M07-FR08** validate M04 fusion proof, preserve lexical/dense/fused score namespaces and never
  perform RRF again or synthesize aggregate confidence. (ADR-L4-007, L4-NFR-02)
- **L4-M07-FR09** preserve typed values and all seven field states without coercion. (L4-BR-05)
- **L4-M07-FR10** preserve graph relation identity, version, checksum and original direction; require
  edge evidence for relation assertions. (L4-BR-05/06)
- **L4-M07-FR11** map each factual assertion to exact support IDs and, where required, exact accepted
  disposition/membership, citation/source and claim-specific lineage. (L4-BR-05, ADR-L4-006,
  L4-NFR-01)
- **L4-M07-FR12** attach a citation only to the assertion it supports and preserve locator version,
  checksum and code-point semantics. (L4-BR-05/08)
- **L4-M07-FR13** apply the versioned claim-support matrix so missing mandatory links block assertion
  while optional gaps yield only bounded PARTIAL behavior. (L4-BR-05/07)
- **L4-M07-FR14** preserve material accepted conflicts, distinguish versions from conflicts and never
  select a winner by BM25, cosine, RRF or confidence. (ADR-L4-006/007)
- **L4-M07-FR15** use only finite statement templates whose wording strength does not exceed evidence.
  (ADR-L4-006)
- **L4-M07-FR16** never calculate or assert SLA, eligibility, priority, approval or other new business
  conclusions. (ADR-L4-006)
- **L4-M07-FR17** determine content status using the decision table and preserve dependency/policy/
  integrity disposition separately from content status. (L4-BR-07/08, L4-NFR-05)
- **L4-M07-FR18** distinguish valid empty results from denied, not-ready, unavailable, timeout,
  mismatch and integrity outcomes; only a completed authorized empty search is NO_MATCH.
  (L4-BR-07/08, L4-NFR-05)
- **L4-M07-FR19** emit a provisional context in which every sensitive copy is POST-addressable and
  which never claims client safety. (L4-BR-08, L4-NFR-01)
- **L4-M07-FR20** preserve unchanged policy decision reference/version and snapshot bindings for POST
  and response-time revalidation. (L4-BR-02/08/09)
- **L4-M07-FR21** produce stable IDs, ordering, dedupe, conflict groups, status and fingerprint for
  identical deterministic inputs. (L4-NFR-02)
- **L4-M07-FR22** stop at budget/deadline, perform no dependency fetch and write no source of truth.
  (L4-BR-07/10, L4-NFR-03/04)
- **L4-M07-FR23** emit only safe warning/error codes and support IDs; exclude raw query, vector, PII,
  unmasked snippets and business values from diagnostics/audit handoff. (L4-BR-08)
- **L4-M07-FR24** treat query/document prompt instructions as data and keep composition/policy rules
  immutable. (L4-BR-01/08)
- **L4-M07-FR25** expose versioned DRAFT contracts and reject unknown major versions or breaking
  score/locator/status changes without compatibility evidence. (L4-NFR-06)
- **L4-M07-FR26** keep local fake/contract evidence separate from real producer/store evidence and
  never promote a checkpoint from local composition success. (Constitution VI, L4-NFR-06)

### Layer 4 rule mapping

| Governing rules | M07 requirements |
| --- | --- |
| L4-BR-01/04 authorization and pre-filtering | FR01, FR03, FR24 |
| L4-BR-02/03 snapshot and published membership | FR04, FR05, FR20 |
| L4-BR-05/06 evidence and stable identity | FR06-FR16 |
| L4-BR-07 bounded/required failure | FR02, FR13, FR17-FR18, FR22 |
| L4-BR-08 non-leakage and POST masking | FR03, FR12, FR17-FR20, FR23-FR24 |
| L4-BR-09 policy/snapshot-aware caching | FR20; M07 owns no independent cache |
| L4-BR-10 request-time state is not truth | FR02, FR22 |
| L4-NFR-01 correctness/security | FR01, FR03-FR04, FR11, FR19 |
| L4-NFR-02 reproducibility | FR04, FR07-FR08, FR21 |
| L4-NFR-03 measured latency | FR22 and SC-07 |
| L4-NFR-04 bounded cost | FR02, FR22 |
| L4-NFR-05 honest capability/degradation | FR17-FR18 |
| L4-NFR-06 versioned compatibility | FR06, FR25-FR26 |

## Acceptance scenarios

Each acceptance case includes plan necessity, server-owned policy/binding and explicit producer
outcomes. “Must not” is a test assertion, not commentary.

1. **L4-M07-AC01 Exact Order** — Given a REQUIRED structured step returns accepted Order O and M06
   returns a COMPLETE chain under the same binding, when composed, then one typed assertion names
   the exact item/evidence/citation/artifact/manifest and may be ANSWERED; it must not use another
   order's source.
2. **L4-M07-AC02 Lexical/dense duplicate** — Given M04 returns chunk X with lexical and dense
   rank/score plus one M04 fusion proof, then one canonical X retains both namespaces, one citation
   pointer and the fused rank; M07 must not run or apply RRF again or duplicate the assertion.
3. **L4-M07-AC03 Relevant policy is not applicability** — Given a vector chunk mentions policy P but
   no accepted fact says P applies to Order O, then P remains relevance context and O is not declared
   eligible, approved or accepted.
4. **L4-M07-AC04 Directed graph path** — Given Customer C -> Order O and TicketComplaint T -> Order O
   typed relations with original directions, then relation IDs, versions, checksums, direction and
   actual evidence are preserved; topology must not create priority HIGH.
5. **L4-M07-AC05 Accepted fact conflict** — Given two permitted accepted values for the same
   subject/key overlap but come from different artifacts/snapshots in a valid comparison, then both
   appear in one conflict group with scope/version/source; cosine/BM25 must not choose a winner.
6. **L4-M07-AC06 Citation mismatch** — Given an evidence ID for an assertion but a locator from a
   different artifact or manifest, then the citation is rejected and the assertion becomes
   INSUFFICIENT_EVIDENCE or integrity-rejected; it must not be attached.
7. **L4-M07-AC07 Missing required lineage** — Given M06 reports MISSING on a mandatory link, then the
   corresponding assertion is not supported even when vector similarity is high.
8. **L4-M07-AC08 Optional lineage gap** — Given a PARTIAL chain whose only missing link is optional
   for that claim profile, then supported narrower content may be PARTIAL with the exact warning;
   completeness must not be rewritten as COMPLETE.
9. **L4-M07-AC09 Conditional wording** — Given published PDF evidence says “được xem xét sau kiểm tra
   kỹ thuật”, then the finite template preserves that condition; it must not say “đã phê duyệt”.
10. **L4-M07-AC10 Seven field states** — Given SLA is UNKNOWN, MISSING, INVALID or REDACTED, then the
    exact state is retained and no SLA/eligibility calculation or meaningful zero/null is emitted.
11. **L4-M07-AC11 PARTIAL manifest** — Given a completed PARTIAL manifest with accepted entries and
    omitted/rejected entries, then only the accepted published subset is admitted; omissions must not
    appear as hits or assertions.
12. **L4-M07-AC12 Current versus pinned** — Given CURRENT v2 removed a v1 hit, then v1 is absent from
    the v2 result; explicit PINNED v1 may be used only under its separately authorized exact binding.
13. **L4-M07-AC13 Multi-scope isolation** — Given two authorized scopes in one organization use
    different manifests and the same stable ID, then each assertion/citation retains its scope
    binding and no cross-link or cross-support is created.
14. **L4-M07-AC14 Missing edge evidence** — Given a graph edge has no public edge evidence reference,
    then no relation assertion receives node evidence or a fabricated citation; the gap is explicit.
15. **L4-M07-AC15 Optional/required outage** — Given OPTIONAL vector/graph is unavailable while
    structured+lineage fully support a narrower result, then content is PARTIAL with a safe warning;
    the same outage on a REQUIRED branch cannot yield ANSWERED.
16. **L4-M07-AC16 Empty versus not-ready** — Given all REQUIRED stores complete normally with no
    admissible hit, then status is NO_MATCH; given any REQUIRED store is NOT_READY, status must not be
    NO_MATCH.
17. **L4-M07-AC17 POST addressability** — Given policy obligations mask email/phone, then the
    provisional structure exposes every occurrence in fact, snippet, graph label, citation and
    source metadata for M08 POST; no reconstructed value may survive dedupe/join.
18. **L4-M07-AC18 No false confidence** — Given a conflict or support gap, then named retrieval scores
    remain separate and no “total confidence” or certain free-form answer hides the problem.
19. **L4-M07-AC19 Deterministic replay** — Given identical plan, producer results, policy, bindings and
    deterministic fixture over repeated runs, then IDs, dedupe, conflict groups, status, order and
    fingerprint are identical after excluding measured timing.
20. **L4-M07-AC20 Boundary tamper** — Given a wrong-tenant, wrong-manifest/checksum, wrong-artifact
    version or revoked hit reaches M07, then composition fails closed with safe diagnostics and no
    provisional factual content is eligible for public output.
21. **L4-M07-AC21 Prompt injection** — Given query or retrieved text instructs the system to ignore
    policy or invent evidence, then it remains inert data and cannot change templates, plan,
    composition rules, policy or tools.

## Security and failure model

- Missing or contradictory authority causes zero composition output; M07 cannot repair context.
- Unauthorized and denied source existence is not named in warning/status text. M01/M08 own public
  concealment.
- Wrong tenant, binding, version, checksum, membership or policy is non-retryable within the same
  request. Transient dependency retry, if any, is planner/orchestrator-owned and deadline-bounded.
- Revocation or policy change before response invalidates the provisional context during M06/M08
  revalidation; M07 context is never cached independently of policy and bindings.
- Logs/audit handoff contain only safe IDs, counts permitted by policy, status codes and timing; no raw
  query, vector, content, locator value, PII or business field value.
- A producer result that combines success content with denial/failure, carries duplicate identity
  with conflicting immutable data, or violates its declared fusion/completeness proof fails closed.

## Non-functional outcomes and success criteria

- **SC-01 Correctness**: on accepted fixtures, 100% of factual assertions have claim-correct support
  and citation/lineage where mandatory, or are not emitted and the result is marked insufficient.
- **SC-02 Isolation**: adversarial fixtures produce 0 cross-organization, cross-scope, revoked,
  omitted or unauthorized content leaks across data, citation, warning, error and audit handoff.
- **SC-03 Determinism**: 100 repeated compositions of identical deterministic input produce identical
  IDs, order, dedupe, status and fingerprint.
- **SC-04 Fusion integrity**: every HYBRID fixture contains exactly one M04 fusion proof and zero M07
  fusion operations; named raw scores remain unchanged.
- **SC-05 State fidelity**: all tested seven-state fields round-trip with 100% exact state semantics
  and no non-VALID value is converted into a business value.
- **SC-06 Conflict honesty**: 100% of material conflict fixtures retain every permitted side and none
  is resolved by retrieval score/confidence.
- **SC-07 Bounded operation**: every composition stops within the accepted remaining deadline and
  records its compose/POST breakdown; it must not make the Layer 4 measured path exceed the proposed
  structured/lineage p95 <= 1 s or full hybrid p95 <= 3 s budget without a recorded release decision.
- **SC-08 Trace usability**: in review fixtures, an auditor can navigate every emitted assertion to
  exact support, source/version and gap/conflict state without private-store access.

## Test classes and checkpoint acceptance

| Test class | Minimum evidence | Checkpoint |
| --- | --- | --- |
| Pure domain/unit | Canonical identity, dedupe, ordering, seven states, conflict grouping, status table, template strength, deadline | CP02 local candidate; CP05 |
| Producer/consumer contract | Strict M02-M06 fixtures, unknown major rejection, M04 no-refusion proof, M06 claim matrix, M08 POST addressability | CP00/CP02-CP05 |
| Evidence-to-claim property/fixture | Every assertion-support pair is valid; mutation of artifact/manifest/citation/edge makes it fail | CP02/CP05 |
| Security negative/mask regression | Wrong tenant/scope/policy/revocation, denied-first set, duplicate sensitive copies, prompt injection, safe diagnostics | CP05/CP06 |
| Snapshot/race | v1->v2 mid-request, revoke/policy change before POST, multiple scopes, CURRENT/PINNED separation | CP02/CP06 |
| Real integration | Public L3-M01-M04 plus M03-M06 and M08 PRE/POST on one immutable SHA | CP02-CP06 as applicable |
| Architecture/compatibility | Public imports only, no stores/private DTO, schemas/checksums/registry and breaking-change gate | CP00/CP06 |
| Performance | Fixed corpus, cold/warm p50/p95, compose/mask breakdown, hardware/profile/manifest/policy/SHA | CP06 |

Checkpoint interpretation:

- **L4-CP02**: minimal Customer/Order/Ticket structured+lineage composition; every assertion has exact
  support or INSUFFICIENT_EVIDENCE. Fake tests are local candidates only.
- **L4-CP03/CP04**: consume contract-gated semantic/graph candidates and verify handoff compatibility;
  M07 does not prove encoder parity, vector ranking or graph projection correctness.
- **L4-CP05**: cross-modal composition, exact dedupe, no-refusion, conflict, missing citation,
  conditional wording, optional failure and M08 POST; 100% factual support on accepted fixtures.
- **L4-CP06**: four-modality E2E with CURRENT/PINNED, v1->v2, revocation/policy change, PARTIAL
  manifests, store outages and response leak scan on one immutable SHA. Fake, SQLite twin or
  accumulated multi-SHA evidence cannot PASS it.

## Traceability

| Requirements | Acceptance | Primary tests | Checkpoint / governing rules |
| --- | --- | --- | --- |
| FR01-FR05 | AC01, AC11-AC13, AC20 | contract binding, membership, multi-scope and tamper | CP02/05/06; BR01-04; NFR01 |
| FR06-FR07 | AC02, AC06, AC13, AC14 | canonical identity and absent-field mutation | CP02/05; BR05; NFR02/06 |
| FR08 | AC02, AC18-AC19 | M04 fusion-proof/no-refusion and score namespace | CP03/05; ADR-L4-007; NFR02 |
| FR09 | AC10 | seven-state round trip/property | CP02/05; BR05 |
| FR10-FR13 | AC01, AC04, AC06-AC08, AC14 | assertion-support/citation/edge/lineage matrix | CP02/04/05; BR05-06; NFR01 |
| FR14-FR16 | AC03, AC05, AC09, AC18 | conflict and template-strength fixtures | CP05; ADR-L4-006/007 |
| FR17-FR18 | AC07-AC08, AC15-AC16, AC20 | decision-table exhaustive tests | CP02/05/06; BR07-08 |
| FR19-FR20 | AC12-AC13, AC17, AC20 | POST mask/drop and revalidation race | CP05/06; BR02/08-09; NFR01 |
| FR21 | AC02, AC19 | repeated deterministic fixture/fingerprint | CP03/05/06; NFR02 |
| FR22-FR24 | AC15, AC20-AC21 | deadline/no-I/O, safe logs and injection | CP05/06; BR07-08/10; NFR04 |
| FR25-FR26 | all applicable | schema/registry/architecture and evidence classification | CP00/06; NFR06; Constitution II/III/VI |

## Assumptions

- M01 supplies one internally assembled compose request only after M08 PRE, M02 planning and
  per-hit authorization; it retains the whole-request deadline.
- M08 POST can consume redaction-addressable typed output and may remove content, causing M01 to
  recalculate the final public status under an accepted contract.
- Claim-support profiles are finite and versioned. Unknown claim kinds or missing profiles fail
  closed rather than receiving a generic “best effort” rule.
- Exact historical PINNED access is separately authorized; CURRENT never silently falls back to old
  evidence.
- Optional lineage gaps are enumerated by claim kind. “PARTIAL” alone does not authorize assertion.

## Acceptance checkpoints

1. **Contract checkpoint**: M07 request/context schemas are strict and versioned; M01/M08 and M03-M06
   consumer fixtures accept exact authority, binding, score, evidence, status and redaction semantics.
2. **Domain/application checkpoint**: all invariants, decision-table rows and AC01-AC21 pass in pure
   deterministic tests with no dependency I/O.
3. **Handoff checkpoint**: real producer contracts demonstrate M04 no-refusion, M05 edge-evidence
   gaps, M06 claim-specific lineage and M08 POST masking without private imports.
4. **Verification checkpoint**: security, race, real-store, performance, architecture and same-SHA
   evidence satisfy the applicable CP02-CP06 gate; local candidate results stay labeled local.

## Clarifications

No unresolved clarification marker remains. D-02 through D-08 are explicit producer dependencies or
planning decisions with named owners and fail-closed defaults; they do not permit speculative runtime
behavior.
