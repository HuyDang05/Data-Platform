# Module Specification: L4-M08 - Access Policy Enforcement

**Status**: DRAFT - specification complete; policy authority, producer acceptance and real integration BLOCKED
**Owner**: Layer 4 M08
**Boundary**: Layer 4 - Governed Knowledge & Data Access
**Date**: 2026-11-22
**Source baseline**: local `main` and latest locally fetched `origin/main` at `3604c9ce2c06f9080cc151a811e6aa103a2dd54e`; live GitHub lookup was unavailable during inspection
**Historical baseline**: `24e5ce010657d1abffd7d965c7efaae3b16cbc35` is an ancestor, not the inspected HEAD
**Document basis**: Google document tabs “Thiết kế chi tiết layer 4” (20/11/2026) and “Quy trình phát triển Layer 4” (21/11/2026), with Layer 3 design and current source used to correct stale statements

## Purpose and outcomes

L4-M08 is the single Layer 4 authority that decides and enforces what a verified principal may
read at query time. It prevents a request from reading or returning content outside the allowed
organization, purpose, scope, asset, source, classification, row and field grants. It issues one
immutable server-owned authorization context after PRE authorization, rejects any retrieval path
that cannot enforce mandatory policy before limit, top-k or graph traversal, checks every returned
hit before composition, and masks or drops every sensitive copy after composition.

The intended outcome is a governed response in which denied or masked data cannot reappear through
facts, snippets, graph topology, citations, lineage, metadata, counts, cursors, diagnostics, audit or
future caches. Policy and serving eligibility are revalidated immediately before release. Missing
identity, policy, obligation, snapshot authority or producer filtering capability fails closed.

### User stories

1. As a verified business user, I can read only the business data allowed for my organization and
   declared purpose, with required masking applied consistently to every representation.
2. As a policy owner, I can prove which immutable policy snapshot produced each decision and that a
   policy change or revocation stopped stale authority before response release.
3. As a security reviewer, I can prove that denied requests caused zero head/store calls and that
   denied candidates never influenced top-k, path selection, counts or evidence.
4. As an integration owner, I can determine per producer which policy dimensions are enforceable
   before limit/top-k/path and keep unsupported capabilities disabled without broad reads.
5. As an auditor, I can review safe decision metadata without seeing raw query text, tokens,
   business values, vectors, snippets, policy secrets or connection information.

## Scope

### In scope

- PRE decisions `DENY`, `ALLOW` and `ALLOW_WITH_MASKING`, including normalized obligations.
- Intersection of client-requested filters with policy grants; intersection may only preserve or
  narrow authority and never widen it.
- Logical contracts for policy snapshot/decision, `AuthorizedQueryContextV1`, hit authorization,
  POST enforcement and revalidation.
- Capability proof for each L3-M01/M02/M03/M04 read before dispatch.
- Per-hit checks for organization, scope, manifest/artifact, membership, source/asset,
  classification, field and policy metadata before M07.
- POST drop/mask over all composed output surfaces and safe status repair when evidence is removed.
- Midflight policy, asset and serving-eligibility revalidation, bounded whole-request retry rules,
  safe decision/audit metadata and transport parity.
- Contract, domain, security, producer/consumer, race, leak-scan, isolation and performance
  acceptance criteria owned by M08.

### Out of scope

- Credential verification and login. Foundation or another trusted identity adapter owns it.
- Policy authoring, role assignment, administration UI, policy persistence/retention and policy
  audit views. Layer 5 or an explicitly appointed policy authority owns them.
- Current-head resolution, receipt verification and materialization eligibility. L3-M04 owns the
  public authority; M08 controls whether it may be called and rechecks its result.
- Retrieval planning (M02), structured/vector/graph/lineage reads (M03-M06), composition (M07),
  public route/status mapping and audit transport (M01).
- Direct SQL, vector-store or graph queries; private producer imports; raw source reads; Layer 3
  writes; a second policy-administration module; plan/tasks; implementation; checkpoint changes.
- Treating a principal ID, role string, authorization object, adapter, fixture or local test as proof
  of asset/source/classification/row/field authorization.
- Enabling cache. The initial profile has cache disabled until isolation and revocation invalidation
  are demonstrated.

## Ownership, actors and trust boundaries

| Party | Authority and M08 rule |
| --- | --- |
| Client/application/agent | Untrusted for organization, roles, scopes, clearance, policy identity/version, historical privilege and masking. May request organization, purpose and narrowing filters only. |
| Verified-principal adapter | Server-owned source for verified principal ID, organization, roles and scopes after credential verification. It does not by itself grant data access. |
| Layer 5 policy authority | Owns versioned policy definitions, assignment, effective/revoked state and public read/decision service. It must not pass private store objects to M08. |
| Temporary PoC policy seed | Permitted only while the Layer 5 authority is absent: server-owned, versioned, checksum-verified, deny-by-default, scoped to named fixtures, owned and replaceable. It is not evidence that L5 policy administration exists. |
| L4-M08 | Sole owner of PRE decision, authorized context, capability gate, hit decision, POST mask/drop and policy revalidation semantics. |
| L4-M01 | Owns ingress/orchestration, safe transport mapping and audit delivery. It cannot manufacture or relax an M08 decision. |
| L4-M02-M07 | Consume only the M08 context and approved public contracts. They cannot accept client-created authority or bypass M08. |
| L3-M01-M04 | Producer owners. A producer contract must prove each mandatory filter is applied before its limiting operation. |
| Internal/MCP transports | No implicit trust. When enabled, they use the same principal, PRE, capability, hit, POST, revalidation and audit path as REST. |

M08 owns no business facts, policy administration state, source data, Layer 3 schema or current-head
truth. Its durable output, if persisted by another owner, is a safe decision/audit projection only.
The authorization context is request-scoped transient authority, not a reusable bearer credential.

## Baseline, evidence classification and discrepancies

### Verified as built at the inspected baseline

- `foundation/api/security.py` verifies one opaque local bearer token and exact configured
  environment/tenant. It is a local adapter, not OIDC/Keycloak and not a data-policy service.
- Layer 5 management V2 installs a server-owned `TrustedPrincipal(principal_id,
  organization_id, roles, scopes)` only for its management route family. It has no purpose,
  classification ceiling, asset/source grants, row/field rules, masking obligations or policy
  identity/version/checksum.
- No `layer4/access_policy` owning module, `PolicyDecisionPortV1`, `PolicySnapshotV1`, accepted M08
  POST contract or Layer 4 policy administration runtime exists.
- M02 contains a DRAFT `AuthorizedQueryContextV1` with principal, organization, purpose, policy
  reference, permitted scopes, filters and obligation codes. M03-M06 contain different DRAFT
  authorized-context shapes or adapters. These are consumer candidates, not an accepted M08
  producer contract.
- M07's `m08_post.post_handoff` is explicitly provisional and rejects unless an `accepted` flag is
  supplied. It performs no mask/drop or revalidation.
- L3-M01 through M04 public read source exists. Their maturity and Layer 4 contracts remain DRAFT;
  Layer 4 integration checkpoints remain BLOCKED or local-candidate only.
- The worktree already contained unrelated modifications in L3 curated-store routing tests/source;
  they are not evidence for this specification and are not modified here.

### Producer facts relevant to authorization

- L3-M01 binds organization and manifest visibility and offers fixed query variants. Only record and
  document-element queries expose `source_asset_id`; it exposes no general classification, field or
  row-policy filter.
- L3-M02 exposes and applies asset, document, document-type and classification filters inside the
  search scope before ranking/top-k. It exposes no source, field or row-policy filter.
- L3-M03 binds organization/snapshot and applies entity/relation type, direction, depth and limit in
  traversal. It exposes no asset, source, classification, field or row-policy filter for nodes or
  edges.
- L3-M04 head and lineage requests carry organization, principal and purpose and call an action
  authorizer. `HeadReadResultV1` does not prove rich policy dimensions. The current lineage use case
  does not apply its selector when reading the repository page, and filtered catalog is not a
  public L3-M04 contract; the L4 adapter returns `POLICY_FILTER_UNSUPPORTED` when absent.

### Discrepancy and open-dependency register

| ID | Current fact or mismatch | Owner | Required closure and consumer proof |
| --- | --- | --- | --- |
| D-01 | The document says Layer 3/4 packages were absent at an older SHA; HEAD contains L3-M01-M04 and L4-M02-M07. | Documentation and module owners | Use current contracts for analysis but retain DRAFT/BLOCKED maturity until same-SHA integration evidence. |
| D-02 | Live remote HEAD could not be reached; local `origin/main` equals local `main` at `3604c9ce…`. | Repository/integration owner | Re-run remote SHA verification before planning/implementation evidence; do not claim a newer remote was inspected. |
| D-03 | Management `TrustedPrincipal` is route-local and lacks policy dimensions. | Identity/platform, L5 policy, M08 | Publish a verified-principal handoff and policy reader; test client-forged headers/body cannot alter it. |
| D-04 | No access-policy authority exists. Layer 2 policy registries are for processing policy, not L4 query access. | Layer 5 policy owner | Accept a public versioned reader/decision port or governed PoC seed and test effective/revoked/checksum behavior. |
| D-05 | M02-M07 authorization DTOs are inconsistent DRAFT consumer shapes. | M08 with M01-M07 | Accept one M08-owned context or lossless versioned mappings; mutation tests must reject dropped obligations. |
| D-06 | L3 authorization contexts carry roles/scopes/purpose/policy version but not full obligations. | L3-M01-M03 owners | Add producer-owned filter capability/contract where required; principal ID or role strings are insufficient proof. |
| D-07 | Curated reads cannot express general asset/source/classification/field/row constraints across every query. | L3-M01 with M03/M08 consumers | Extend/version public read contract and prove filtering before logical limit/cursor, or M08 blocks the affected query. |
| D-08 | Vector search cannot express source/field/row constraints. | L3-M02 with M04/M08 consumers | Extend/version filter contract and prove pre-top-k application, or M08 blocks affected modes. |
| D-09 | Graph read cannot express asset/source/classification/field/row constraints. | L3-M03 with M05/M08 consumers | Extend/version traversal contract and negative-path test, or M08 disables graph for such policies. |
| D-10 | L3-M04 action authorization and lineage selector handling do not prove filtered, snapshot-bound metadata/lineage. | L3-M04 with M06/M08 consumers | Apply selector and policy filters before pagination; prove safe metadata/count/cursor and revalidation. |
| D-11 | `HeadReadResultV1.store_projection_versions` exists but current resolver does not populate it; graph CURRENT token shape also differs. | L3-M03/M04 and M06 | Accept common snapshot/revalidation semantics and producer/consumer race tests. |
| D-12 | M07 output is provisional and M08 POST is absent. | M07, M08, M01 | Accept redaction addresses, support repair and public-release handoff; leak-scan all nested surfaces. |

No discrepancy permits a private import, direct store read, broad retrieval followed by M08 cutting,
client-authored context or checkpoint promotion.

## Public contracts and compatibility

| Contract | Producer | Consumers | Current status | Compatibility rule |
| --- | --- | --- | --- | --- |
| Verified principal handoff | Identity/platform adapter | M01/M08 | GAP; management-local shape exists | Server-owned only; organization/role/scope semantic change requires a reviewed version. |
| `PolicyDecisionRequestV1` | M08 | Policy authority | Logical DRAFT | Carries verified identity reference, requested org/purpose/mode/scope/asset/source/classification/row/field/history and request/correlation binding; never a client policy version. |
| `PolicySnapshotV1` | Policy authority | M08 | Logical DRAFT / source GAP | Policy ID/version/checksum, effective interval/state, principal/org/purpose binding, grants, rules, obligations and decision reference are immutable. |
| `PolicyDecisionV1` | M08 | M01 and M08 stages | Logical DRAFT | Decision meaning, reason-code concealment and obligation semantics are V1 invariants. |
| `AuthorizedQueryContextV1` | M08 PRE | M01-M07 | Logical canonical DRAFT; incompatible DRAFT variants exist | Client cannot construct it. Breaking a binding/filter/obligation/decision semantic requires V2; additive diagnostics cannot widen authority. |
| `FilterCapabilityProofV1` | Producer capability owner, evaluated by M08 | M01-M06 | Logical DRAFT | Identifies producer contract/checksum, dimension, limiting stage, proof state and test evidence. Unknown/missing mandatory dimension fails closed. |
| `HitPolicyDecisionV1` | M08 | M01/M07 | Logical DRAFT | Binds hit identity/checksums, snapshot, policy and ALLOW/MASK/DENY outcome; no content in diagnostics. |
| `PostEnforcementResultV1` | M08 | M01 | Logical DRAFT | Changes to mask/drop/support/status semantics require V2. |
| `PolicyRevalidationResultV1` | M08 using policy/head public authorities | M01 | Logical DRAFT | Binds original and current refs, release/retry/deny outcome and whole-attempt identity. |
| Safe decision/audit projection | M08, delivered by M01 | Authorized audit sink/view | GAP | Allowlist only; schema changes need leak-scan and audit-view authorization tests. |

All strict contracts reject unknown major versions and contradictory states. A checksum mismatch,
missing effective state, unknown obligation or lost mapping is a denial, not a compatibility fallback.

## Canonical policy and authorization model

### `PolicySnapshotV1`

The logical snapshot contains:

- `policy_id`, monotonic/versioned `version`, canonical `checksum`, `decision_ref` and policy-owner
  contract identity;
- `effective_from`, optional `effective_until`, state `ACTIVE|EXPIRED|REVOKED|SUPERSEDED`, and a
  server-observed revision/revocation token;
- exact principal or principal-group binding, organization, allowed purpose codes and query modes;
- allowed scope, asset, source, classification, row-policy and field sets/rules;
- per field/asset/source action `ALLOW|MASK|DENY`, mask method reference, and obligations;
- historical-access grant and required reason rules;
- a safe reason-code vocabulary and audit obligations, excluding policy secrets/rule expressions.

The policy authority verifies canonical checksum and effective state. M08 never accepts a policy
identity/version/checksum from the client and never derives clearance or grants from a role string
without a versioned policy rule.

### Decision semantics

| Decision | Meaning | Context/result rule |
| --- | --- | --- |
| `DENY` | The request or mandatory capability is not authorized. | No authorized context; zero later head/store calls for PRE denial; safe reason only. |
| `ALLOW` | Every requested/effective surface is allowed without content transformation. | Context contains only intersected grants and mandatory checks; POST still verifies completeness/revocation. |
| `ALLOW_WITH_MASKING` | Retrieval is permitted only with named versioned mask/drop obligations. | Context includes exact redaction actions/targets. Missing addressability or producer prefilter still denies. |

At field, asset and source level, `MASK` preserves only the structure explicitly allowed by policy;
`DENY` removes content and related evidence/existence signals. POST masking never authorizes a query
whose mandatory prefilter cannot be expressed.

### `AuthorizedQueryContextV1`

The canonical request-scoped context contains:

- contract/schema version, server issuance ID, request ID, correlation ID and issue/expiry time;
- verified principal ID, organization, verified roles/scopes as identity attributes, and authorized
  purpose/query mode;
- policy decision reference plus policy ID/version/checksum and observed revocation token;
- permitted scope keys, asset IDs, source IDs, document IDs/types and classification ceiling/set;
- normalized row-policy reference/checksum and field rules with explicit `ALLOW|MASK|DENY` actions;
- historical grant/reason binding when PINNED is authorized;
- mandatory producer-filter dimensions, hit-check obligations, POST redaction obligations and audit
  obligations;
- client-filter intersection result and a canonical context fingerprint bound to this request.

The context is immutable, non-serializable to clients as authority, non-transferable across requests,
organizations, purposes or policy snapshots, and valid only inside the accepted M01 orchestration.
Downstream modules receive it through reviewed public boundaries or lossless adapters; they do not
receive raw credentials.

### PRE decision matrix

| Verified principal | Request | Policy state/capability | PRE outcome | Authorized context and calls |
| --- | --- | --- | --- | --- |
| Missing/invalid | Any | Any | `DENY/AUTHENTICATION_REQUIRED` | No context; 0 head/store calls. |
| Org A | Requests org B | Any | concealed `DENY` | No context; 0 head/store calls. |
| Valid | Purpose absent/not allowed | Active | `DENY/PURPOSE_DENIED` | No context; 0 head/store calls. |
| Valid | Any | Missing, expired, revoked, malformed or checksum mismatch | `DENY/POLICY_UNAVAILABLE_OR_INVALID` | No context; 0 head/store calls; no cached decision. |
| Valid | Filters within grants | Active; all mandatory producer filters proved | `ALLOW` | Context carries exact intersection; head/store may run after PRE. |
| Valid | Allowed data with mask obligations | Active; prefilters proved and POST addressable | `ALLOW_WITH_MASKING` | Context carries exact mask/drop rules and policy pin. |
| Valid | Client filter wider than grants | Active | Allow only if non-empty safe intersection satisfies query; otherwise deny | Context contains intersection, never requested excess. |
| Valid | Mandatory field/source/asset predicate unsupported before limit/top-k/path | Active | `DENY/FILTER_UNSUPPORTED` | No affected producer call; POST cannot compensate. |
| Valid | Explicit PINNED without historical grant/reason | Active | `DENY/HISTORICAL_ACCESS_DENIED` | No CURRENT fallback and no store call for that scope. |
| Valid | Multiple scopes across organizations | Active | `DENY/ORG_MISMATCH` | No context; only same-org scopes may be authorized. |

## Mandatory request lifecycle

1. M01 validates request shape/bounds and obtains a server-verified principal.
2. M08 compares organization and evaluates the latest effective policy snapshot. PRE completes
   before any L3-M04 head/catalog/lineage or L3-M01/M02/M03 read.
3. M08 intersects requested filters and creates the immutable `AuthorizedQueryContextV1` only for
   `ALLOW` or `ALLOW_WITH_MASKING`.
4. M08 evaluates producer capability proofs for every planned/requested modality. An unsupported
   mandatory dimension blocks that producer before dispatch.
5. M01/M06 resolves authorized CURRENT or PINNED snapshot bindings through L3-M04. Each scope has
   one independent pin and every scope belongs to the same organization.
6. M02 plans and M03-M06 execute using only the issued context, exact pins and approved filter
   mappings. Producer filtering occurs before limit/top-k/path/pagination.
7. M08 validates each hit before M07 join/rank/compose. Missing mandatory metadata is a denial for
   that hit or fails the required branch; it is never guessed.
8. M07 composes only eligible hits. M08 POST then applies field/asset/source mask/drop to every
   typed and nested output and repairs support/status.
9. Immediately before response release, M08 re-reads policy revocation/revision and snapshot/asset
   serving eligibility through public authorities.
10. M01 releases only an accepted POST/revalidation result, emits allowlisted audit metadata and
    maps safe reason codes consistently for every enabled transport.

## Producer filter capability matrix

`SUPPORTED` means the public contract and inspected source express the dimension before the named
limiting operation; real producer/consumer acceptance may still be BLOCKED. `GAP` means the public
contract cannot express the policy. `BLOCKED` means source/contract behavior is insufficient to
make the security claim now.

| Policy rule / obligation | Public producer filter or guarantee | Before limit/top-k/path? | Test required | Status | Owner | Safe fallback |
| --- | --- | --- | --- | --- | --- | --- |
| M01 organization | `organization_id` in request and projection query | Yes | cross-org rows never scanned/returned; concealed error | SUPPORTED, integration BLOCKED | L3-M01/M03 | Deny M01 capability if proof fails. |
| M01 scope/current manifest | exact CURRENT visibility with manifest/receipt/projection | Yes | v1→v2, revoked, wrong receipt/projection | SUPPORTED, integration BLOCKED | L3-M01/M03/M06 | Fail snapshot unavailable; no old fallback. |
| M01 PINNED history | exact manifest; reason field is optional in current contract | Before page, but policy reason not guaranteed | missing/forged reason and revoked pin | GAP | L3-M01/M03/M08 | Deny PINNED until reason/grant is mandatory and tested. |
| M01 asset/source | `source_asset_id` only on record/document-element variants; not a general policy filter | Applied before logical result limit only for those variants | >limit denied-first and cursor isolation per variant | GAP for general use | L3-M01/M03 | Permit only a reviewed supported variant; otherwise `FILTER_UNSUPPORTED`. |
| M01 classification | No read predicate | No | confidential-first set | GAP | L3-M01/M03 | Block query requiring classification filter. |
| M01 row policy | Fixed query variants are not a versioned row-policy predicate | No | row-deny before pagination | GAP | L3-M01/M03 | Block query; do not read 100/500 then cut. |
| M01 field allow/mask/deny | Producer returns typed item bodies without field projection | No | denied field absent before page and POST duplicates masked | GAP | L3-M01/M03 | Block reads needing field denial; masking alone only after an otherwise permitted read. |
| M02 organization/scope/profile/current pin | organization, visibility and profile are exact search scope | Yes | tenant/scope/profile mismatch and tombstone/current | SUPPORTED, integration BLOCKED | L3-M02/M04/M06 | Deny vector mode on mismatch. |
| M02 asset/document/type/classification | `SearchFilterV1`; source states filters run inside store query | Yes, pre-top-k | unauthorized documents cannot affect hits/rank/eligible_count | SUPPORTED, integration BLOCKED | L3-M02/M04/M08 | Deny if capability checksum/test absent. |
| M02 source | No source filter | No | unauthorized source before top-k | GAP | L3-M02/M04 | `FILTER_UNSUPPORTED`; do not overfetch. |
| M02 row/field | No row or field filter | No | row/field-denied chunks before top-k | GAP | L3-M02/M04 | Block vector query carrying these obligations. |
| M03 organization/scope/snapshot | org and CURRENT/PINNED selector constrain membership | Yes | cross-tenant endpoints, revoked/lagged projection | SUPPORTED, integration BLOCKED | L3-M03/M05/M06 | Deny graph capability on mismatch. |
| M03 entity/relation type, direction, depth | allowlisted type/direction/depth parameters in traversal | Yes, pre-path | forbidden type/node/path and topology side-channel | SUPPORTED, integration BLOCKED | L3-M03/M05 | Deny unsupported type/direction. |
| M03 asset/source/classification/row/field | No predicates on nodes/edges | No | path containing one denied node/source | GAP | L3-M03/M05 | Disable graph for policies needing any missing dimension. |
| M04 head org/scope/action | org/scope plus principal/purpose action authorization | Before head read | denied request has 0 repository calls; conceal status | SUPPORTED only for coarse action; integration BLOCKED | L3-M04/M06/M08 | PRE deny or snapshot unavailable. |
| M04 policy/asset/source/classification/field metadata | No rich policy context/filter in head/lineage contracts | No | metadata locator/count leak | GAP | L3-M04/M06 | Return no metadata; `FILTER_UNSUPPORTED`. |
| M04 lineage selector/snapshot | Selector exists but inspected use case does not apply it to repository paging | No proven guarantee | wrong manifest/scope/checksum before pagination | BLOCKED | L3-M04/M06 | Disable lineage serving until producer fix/test. |
| M04 catalog filter | No public filtered catalog reader; L4 adapter gates absence | No | catalog-only safe projection | BLOCKED | L3-M04/M06 | `FILTERED_CATALOG_NOT_READY`; no private read. |

POST is defense in depth and output governance; it is never evidence that a GAP/BLOCKED prefilter is
safe to execute.

## Hit authorization

For every producer hit, M08 validates organization, requested/authorized scope, exact manifest and
artifact identity/version/checksum, current/historical membership, serving eligibility,
classification, asset/source/document and addressable field obligations. Vector hits also retain
profile and rank provenance; graph paths validate every node and edge; lineage validates every node,
edge, locator and missing-link projection. A missing required attribute is `DENY`, not `UNKNOWN
therefore allow`.

Denied or malformed hits do not reach M07, do not contribute to rank/fusion/dedupe/count/cursor and
do not become evidence. A required branch whose producer cannot prove eligible candidates fails
safe; an optional branch may produce `PARTIAL` only under M02's already accepted necessity rule.

## POST output safety matrix

| Output surface | Sensitive/existence risk | POST action |
| --- | --- | --- |
| Typed fact/record field | raw PII, restricted business value, denied field | Apply exact versioned mask or remove field/record; preserve explicit safe state only if policy allows. |
| Text/snippet/title | repeated value, document/asset existence | Mask every occurrence using policy obligation; deny removes snippet/title and associated evidence. |
| Graph node label/path | PII, denied node/source, topology/count leak | Mask allowed label fields; any denied path element removes the path and unsafe counts. |
| Citation excerpt/locator/support ID | raw excerpt, file/page/source locator, existence link | Mask/drop excerpt and locator; remove citation/support links that expose denied content. |
| Metadata/lineage | source asset, file ID/revision, missing links, counts | Project only allowlisted safe metadata; drop denied nodes/edges/locators/counts/cursors. |
| Assertion/status | support removed by POST | Never rewrite into certainty. Recalculate to `INSUFFICIENT_EVIDENCE`, `PARTIAL` or safe deny. |
| Warning/error/diagnostic | tenant/resource existence, policy rule, raw query, internal details | Stable safe code and retryability only; conceal cross-tenant differences. |
| Audit projection | query, values, token, vector, snippet, secret, DSN | Allowlist request/correlation, principal/org/purpose, decision/policy refs, safe pins/assets, outcome, mask count, reason code and duration. |
| Cursor | tenant/policy/snapshot/filter state | Opaque, integrity-bound to org/principal/purpose/policy checksum/snapshot/profile/filter; reject cross-context reuse. |
| Future cache | stale or cross-context response | Disabled until key isolation and revocation invalidation are proven; never cache pre-POST content for public reuse. |

Masking is policy-driven, not field-name-driven. If `support_agent` may see Order O while email and
phone are masked, every copy in fact, PDF snippet, graph label, citation and lineage receives the
same policy-versioned treatment.

## Midflight revalidation and retry matrix

| State immediately before release | Revalidation result | Response/retry rule |
| --- | --- | --- |
| Same policy ID/version/checksum/revocation token; every pin/asset eligible | `RELEASE` | Release POST-approved response. |
| Head advanced normally; original CURRENT-resolved pin still serving eligible | `RELEASE_PINNED_ATTEMPT` | Keep original pin; do not mix new-head hits. |
| Policy version/checksum/revision changed but is active | `ATTEMPT_INVALID` | Discard every hit/output. Retry the whole request at most once if deadline/budget allow; otherwise fail closed. Never merge attempts. |
| Policy or principal grant revoked/expired/denied | `DENY_REVOKED` | Discard response and fail closed; do not use cached PRE decision. |
| Asset/source revoked or original pin no longer eligible | `SNAPSHOT_REVOKED` | Discard response. CURRENT may retry whole request once on a new eligible pin; explicit PINNED never falls back. |
| Head/policy authority unavailable or returns unverifiable identity/checksum | `REVALIDATION_UNAVAILABLE` | Fail closed; optional store semantics do not apply to policy/revalidation. |
| Only an optional data store failed while policy/pins remain valid | `RELEASE_PARTIAL` | POST still runs; M01 may return `PARTIAL` with a safe warning. Required failure is not `NO_MATCH`. |

One bounded retry is the initial profile. It re-runs PRE, head resolution, planning, every producer,
hit checks, composition, POST and revalidation under one new attempt ID. No hit, count, cursor or
audit outcome is combined across policy versions or snapshot attempts.

## Domain invariants

- **L4-BR-01**: verified identity and PRE authorization complete before any head/store read.
- **L4-BR-02**: every scope has one exact manifest/receipt pin per attempt; no mixed versions.
- **L4-BR-03**: only published, completed, serving-eligible and non-revoked membership is usable.
- **L4-BR-04**: mandatory filters apply before limit/top-k/path/truncation; POST cannot substitute.
- **L4-BR-08**: masked/denied data cannot reappear through any output, diagnostic, audit or cache.
- **L4-BR-09**: any future cache is isolated by tenant, principal, purpose, policy checksum, snapshot,
  profile and filters and invalidated on revocation.
- `AuthorizedQueryContextV1` is server-owned, immutable, request-bound and non-replayable.
- Client filters are intersected with grants; empty/unrepresentable required intersection denies.
- Unknown obligation, policy state, checksum, mask target or producer capability fails closed.
- A role string is an input to policy evaluation, never a direct data grant.
- Denied candidates cannot influence ranking, eligible count, path selection, pagination or timing
  beyond approved bounded/concealed behavior.
- Internal callers and audit viewers have no bypass.

## Functional requirements

- **L4-M08-FR01 - Trusted principal only**: consume identity only from the verified server boundary
  and ignore/reject client authority claims. Traces BR01/08; CP01.
- **L4-M08-FR02 - Organization concealment**: compare request organization before any resource read
  and use safe concealment for cross-tenant access. Traces BR01/08; CP01.
- **L4-M08-FR03 - Versioned policy authority**: resolve an active snapshot through a public owner
  contract or governed PoC seed and verify ID/version/checksum/effectivity/revocation. CP00/01.
- **L4-M08-FR04 - Deny by default**: deny missing, expired, revoked, malformed, unverifiable or
  semantically unknown policy/obligation without stale fallback. BR01/08; CP01/06.
- **L4-M08-FR05 - Complete PRE evaluation**: evaluate org, purpose, scopes, mode, asset, source,
  classification, row, field and historical access before head/store. BR01/04; CP01.
- **L4-M08-FR06 - Non-widening intersection**: canonicalize and intersect client filters with policy
  grants; never union or infer new grants. BR04; CP01/02.
- **L4-M08-FR07 - Decision semantics**: produce exactly DENY, ALLOW or ALLOW_WITH_MASKING with safe
  reason and versioned obligations. BR08; CP01.
- **L4-M08-FR08 - Server-owned context**: issue the canonical immutable request-bound context only
  after allow and make client construction/replay invalid. BR01/09; CP00/01.
- **L4-M08-FR09 - Lossless consumer mapping**: every M02-M07 mapping preserves all mandatory fields
  and obligations; missing mapping fails closed. NFR06; CP00/01/05.
- **L4-M08-FR10 - Capability gate**: require a versioned producer proof for each mandatory policy
  dimension at the correct pre-limit/top-k/path stage. BR04; CP00/02-04.
- **L4-M08-FR11 - Unsupported filter denial**: return safe `L4-FILTER-UNSUPPORTED` and make zero
  affected producer calls when a mandatory predicate is not expressible. BR04; CP02-04.
- **L4-M08-FR12 - Snapshot authorization**: authorize scope and historical access before M04 head or
  lineage calls; PINNED never falls back to CURRENT. BR01-03; CP02/06.
- **L4-M08-FR13 - Per-hit validation**: check every hit's tenant, scope, pin, artifact, membership,
  classification, source/asset/field and policy binding before M07. BR02-04/08; CP02-05.
- **L4-M08-FR14 - Rank/topology isolation**: denied candidates cannot affect top-k, eligible count,
  ranking, graph path, cursor or safe result count. BR04/08; CP03/04/06.
- **L4-M08-FR15 - Whole-output POST**: apply policy actions to all surfaces in the POST matrix before
  public response or audit release. BR08; CP01/05/06.
- **L4-M08-FR16 - Policy-driven masks**: use exact snapshot rules/method refs, never hard-coded field
  names or guessed PII. BR08; CP05.
- **L4-M08-FR17 - Denied evidence removal**: remove evidence/citations/support that reveal denied
  content or existence. BR05/08; CP05.
- **L4-M08-FR18 - Honest status repair**: if POST removes required support, prohibit ANSWERED and
  emit insufficient/partial/safe-deny semantics through M01. BR05/07/08; CP05.
- **L4-M08-FR19 - Revalidation**: immediately before release, verify latest policy revision/revoke
  state plus pin/asset serving eligibility through public authorities. BR02/03/08; CP05/06.
- **L4-M08-FR20 - Whole-request retry**: on an eligible midflight change, discard the attempt and
  retry all stages at most once within deadline; never combine versions. BR02/07; CP06.
- **L4-M08-FR21 - Required/optional failure safety**: policy/revalidation failure always fails closed;
  optional store failure may be partial only after POST. BR07/08; CP05/06.
- **L4-M08-FR22 - Safe errors**: expose stable codes/retryability/correlation only and prevent
  401/403/404 differences from enabling enumeration. BR08; CP01/06.
- **L4-M08-FR23 - Safe audit projection**: emit only the allowlisted metadata and apply authorization
  to the audit view. BR08; CP01/06.
- **L4-M08-FR24 - Cursor/cache isolation**: reject cursor/cache entries bound to any different
  context dimension; cache remains disabled until invalidation proof. BR09; CP05/06.
- **L4-M08-FR25 - Transport parity**: every enabled REST/internal/MCP path uses identical M08 stages,
  decision, filters, masks and audit obligations. BR01/08; CP01/06.
- **L4-M08-FR26 - Bounded operation**: policy reads, checks, POST traversal and retry remain within
  the request deadline and finite output bounds. BR07; CP06.
- **L4-M08-FR27 - Determinism**: identical verified input, policy, capabilities and pins produce the
  same decision/context/actions excluding timing. NFR02; CP01/06.
- **L4-M08-FR28 - Contract evolution**: strict versioning, producer/consumer tests and architecture
  checks protect every public handoff; semantic changes require V2. NFR06; CP00/06.
- **L4-M08-FR29 - Evidence honesty**: local fixture/fake success is labeled local candidate and
  cannot promote real integration or release. Constitution VI; CP00-06.

## Acceptance scenarios

Each scenario records principal, policy, request, expected decision/context, downstream calls and
safe output. `L3 calls` includes L3-M04 authority and L3-M01-M03 reads unless stated otherwise.

1. **L4-M08-AC01 Anonymous/invalid** - Given no verified principal and any policy fixture, when an L4
   request arrives, then M08/M01 return authentication-required, issue no context, make 0 L3 calls
   and disclose no asset identity.
2. **L4-M08-AC02 Forged authority** - Given principal A and a client body/header claiming another
   organization, role, scope or clearance, when PRE runs, then only server identity and policy are
   used, authority does not increase, and calls/output match the verified grants.
3. **L4-M08-AC03 Cross-tenant asset** - Given principal org A requests an org B asset under any
   policy, then concealed DENY occurs before reads, 0 L3 calls occur, and error/count/cursor reveal
   no existence.
4. **L4-M08-AC04 Purpose denied** - Given an active snapshot that excludes the requested purpose,
   then PRE denies, issues no context, makes 0 L3 calls, and changing a client purpose cannot
   self-grant access.
5. **L4-M08-AC05 Invalid policy** - Given missing, expired, revoked, malformed or checksum-mismatched
   policy, then deny-by-default occurs with 0 L3 calls and no stale cached decision is used.
6. **L4-M08-AC06 Consistent masking** - Given `support_agent` may view Order O but phone/email are
   masked, then PRE returns ALLOW_WITH_MASKING and one policy-bound context; every copy in fact,
   snippet, graph, citation and lineage is masked/dropped consistently before output.
7. **L4-M08-AC07 Denied document pre-rank** - Given document P is denied, when vector/graph retrieval
   executes, then producer proof shows P excluded before top-k/path, P affects no rank/count/evidence,
   and no output names P.
8. **L4-M08-AC08 Unsupported predicate** - Given a required field/source/asset predicate cannot be
   expressed before limit, then M08 returns `FILTER_UNSUPPORTED`, makes 0 calls to that producer and
   never reads 100/500 items to cut later.
9. **L4-M08-AC09 Denied graph path** - Given a path contains an allowed node and a denied node/source,
   then that topology is neither traversed nor returned; absent pre-path capability disables graph
   with a safe code and no topology/count leak.
10. **L4-M08-AC10 Catalog-only** - Given a catalog-only principal, then only approved safe metadata is
    returned; PDF excerpt, source locator, PII, unsafe missing-link/count and cursor data are absent.
11. **L4-M08-AC11 PINNED without grant** - Given explicit manifest v1 and no historical grant/reason,
    then PRE denies with 0 related L3 calls and never falls back to CURRENT.
12. **L4-M08-AC12 CURRENT omission** - Given CURRENT v2 removed a v1 record/chunk, then no v1 hit is
    eligible or displayed and its former existence does not affect counts/cursor.
13. **L4-M08-AC13 Policy changes midflight** - Given policy revision/revocation changes after PRE but
    before POST/release, then the attempt is discarded and denied or wholly retried once; no old-
    policy data is returned or combined with the new attempt.
14. **L4-M08-AC14 Head change/revoke** - Given a normal head advance while the original pin remains
    eligible, then the response retains that pin; given revocation, the response is discarded and
    fails closed or CURRENT wholly retries, while PINNED never falls back.
15. **L4-M08-AC15 Malformed hit** - Given a hit with wrong org/scope/manifest/checksum/classification
    or missing mandatory metadata, then it is blocked before M07, contributes no evidence/count and
    produces safe diagnostics only.
16. **L4-M08-AC16 Support removed by POST** - Given an M07 assertion loses required citation/support
    through mask/drop, then final status is not ANSWERED and unsafe links are removed consistently.
17. **L4-M08-AC17 Store failure** - Given an OPTIONAL store is down, then POST still protects a
    permitted PARTIAL response; given a REQUIRED store is down, the outcome is not NO_MATCH and no
    unsupported conclusion is released.
18. **L4-M08-AC18 Transport parity** - Given the same request/principal through REST and enabled
    internal/MCP transports, then decision, context fingerprint, filters, masks, status and audit
    obligations are identical.
19. **L4-M08-AC19 Cursor/cache isolation** - Given a cursor or future cache entry from a different
    tenant/principal/purpose/policy/snapshot/profile/filter, then reuse is rejected and no data or
    existence signal leaks.
20. **L4-M08-AC20 Leak-free operations** - Given response, audit, log and error observations, then
    automated scan finds no raw query, token, vector, PII, unmasked snippet, policy secret, raw rule,
    SQL/Cypher, endpoint or DSN.
21. **L4-M08-AC21 Masking is not prefilter** - Given ALLOW_WITH_MASKING but an L3 adapter cannot prove
    required asset/source prefilter, then the query is denied before that producer and POST masking
    is not accepted as justification to run it.

## Security and failure model

- Threats include identity/tenant spoofing, purpose escalation, policy drift, stale decisions,
  cross-tenant enumeration, denied-first top-k, topology/count leaks, cursor/cache poisoning,
  sensitive duplicates, unsafe diagnostics and internal-transport bypass.
- Authentication failure, org mismatch, policy failure, unknown obligation, unsupported filter,
  checksum mismatch and revoke are non-retryable inside the same attempt.
- Only transient public policy/head reads and an accepted whole-request change race may retry, once,
  within the total deadline. No retry relaxes a predicate or mask.
- Policy expressions/secrets and raw business content are never logged. Safe diagnostics identify
  the owner category and code, not the denied resource or rule.
- Document/query text is data, not instruction, and cannot modify policy, mask rules, tools or
  capability decisions.

## Non-functional outcomes and success criteria

- **L4-NFR-01 / SC-01 Correctness and isolation**: adversarial fixtures produce 0 unauthorized,
  cross-tenant, revoked or unmasked values across every output/audit surface; 100% released hits
  match policy and snapshot bindings.
- **L4-NFR-02 / SC-02 Determinism**: 100 repeated runs of identical deterministic inputs produce the
  same decision, context fingerprint, intersections, hit actions, POST actions and safe status.
- **L4-NFR-03 / SC-03 Timeliness**: on the locked PoC fixture, 95% of requests complete PRE and POST
  governance within the allocated request budget, while the existing Layer 4 targets remain p95
  <=1 second for structured/lineage and <=3 seconds for full hybrid; cold and provider latency are
  reported separately and targets are not claimed before measurement.
- **L4-NFR-04 / SC-04 Bounded cost**: every request obeys finite scopes, top-k, page, path, output and
  deadline limits; at most one whole-request retry occurs and no denied broad read is used.
- **L4-NFR-05 / SC-05 Capability honesty**: 100% of unsupported mandatory producer dimensions are
  rejected before the producer call; health reports GAP/BLOCKED rather than advertising readiness.
- **L4-NFR-06 / SC-06 Compatibility**: every public contract/mapping has strict schema,
  producer/consumer and obligation-mutation tests; unknown major/field semantic changes fail closed.
- **SC-07 PRE ordering**: every denial case in AC01/03/04/05/08/11/21 records exactly 0 prohibited
  head/store calls.
- **SC-08 Mask completeness**: mutation/leak fixtures containing the same sensitive value on all
  surfaces yield 0 unmasked occurrences and correct support/status repair.
- **SC-09 Race safety**: 100% of policy/head/asset revoke races either release the original still-
  eligible pin or discard the whole attempt; no response mixes versions.
- **SC-10 Transport/audit parity**: all enabled transports produce identical governance semantics,
  and automated log/audit/error scans find 0 forbidden payload classes.

## Test classes and checkpoint acceptance

| Test class | Required evidence | Checkpoint |
| --- | --- | --- |
| Policy domain unit | decision table, intersection, mask/drop, effectivity/revoke, deterministic fingerprint | CP01 local candidate |
| Contract and compatibility | strict policy/context/hit/POST/revalidation schemas; obligation-mutation for M01-M07 mappings | CP00/01/05 |
| Middleware trust boundary | invalid token, forged headers/body, route parity, 0-call spies | CP01/06 |
| Per-port filter integration | denied-first >limit/top-k/path, eligible count/rank/cursor, CURRENT/PINNED | CP02-04 |
| Hit and POST security | wrong binding/checksum, nested duplicate masks, denied evidence, status repair | CP02/05 |
| Race/revocation | policy/head/asset changes at every PRE-hit-POST-release boundary; whole retry | CP05/06 |
| Cursor/cache isolation | every context dimension mutation and revoke invalidation; cache-disabled assertion | CP05/06 |
| Leak scan | response, warning, error, log, audit and evidence artifacts contain no forbidden payload | CP01/05/06 |
| Architecture | public imports only; M08 owner boundary; no L3/L5 private stores; no bypass transport | CP00/06 |
| Performance | locked corpus, warm/cold p50/p95, policy/head/producer/POST breakdown on one SHA | CP06 |

Checkpoint interpretation:

- **L4-CP00**: policy/principal/context contracts, policy owner and four-port capability matrix are
  reviewed; every GAP has owner and unlocking test. Source presence alone is not acceptance.
- **L4-CP01**: PRE/POST and M01 ingress pass with fixtures/fakes, including zero-call denial and
  nested masking. This is local candidate behavior and returns no real business content.
- **L4-CP02**: real structured+lineage policy path proves prefilter, hit check, POST, CURRENT v1→v2
  and cross-tenant behavior. Current L3-M04 selector/catalog gaps keep integration BLOCKED.
- **L4-CP03/04**: real vector pre-top-k and graph pre-path negative security tests pass; postfilter
  evidence cannot promote either checkpoint.
- **L4-CP05**: nested output/citation/graph/lineage masking, conflict/support repair and optional
  failure behavior pass against accepted M07/M01 handoffs.
- **L4-CP06**: same immutable SHA proves four real stores, policy revoke midflight, all enabled
  transports, cursor/cache isolation, leak scan, quality gates and measured performance. Evidence
  from multiple SHAs or fake-only lanes cannot be combined into PASS.

## Traceability

| Requirements | Acceptance | Primary tests | Checkpoint / rules |
| --- | --- | --- | --- |
| FR01-FR05 | AC01-AC05, AC11 | middleware/identity, policy effectivity/checksum, 0-call spies | CP00/01; BR01/08; NFR01 |
| FR06-FR09 | AC02, AC04, AC06, AC18 | filter intersection, context replay, mapping mutation, transport parity | CP00/01/05; BR01/04/08; NFR02/06 |
| FR10-FR12 | AC07-AC11, AC21 | capability matrix, denied-first per-port, historical grant | CP02-04; BR01-04; NFR05 |
| FR13-FR14 | AC07, AC09, AC12, AC15 | hit tamper, pre-rank/pre-path/count/cursor isolation | CP02-04/06; BR02-04/08; NFR01 |
| FR15-FR18 | AC06, AC10, AC16-AC17, AC20 | nested mask/drop, support repair, leak scan | CP01/05/06; BR05/07/08; NFR01 |
| FR19-FR21 | AC13-AC14, AC17 | policy/head/asset race and whole retry | CP05/06; BR02/03/07/08; NFR02/04 |
| FR22-FR25 | AC03, AC18-AC20 | concealment, audit allowlist, cursor/cache and transport matrix | CP01/05/06; BR08/09; NFR01/05 |
| FR26-FR29 | all applicable | deadlines, repeatability, schema/architecture and evidence classification | CP00-06; BR07; NFR02/04/06; Constitution II/III/VI |

## Assumptions and owner decisions before affected work is READY

- Layer 5 is the target policy administration owner. Until its public access-policy reader exists,
  a named PoC seed owner may supply only the fixed acceptance fixtures described here; replacement
  requires policy parity, revoke and consumer tests.
- The initial retry limit is one whole request. Cache is off. These are safe defaults, not evidence
  that retry/invalidation infrastructure exists.
- L3 action authorizers remain defense in depth; they do not replace M08's rich policy decision.
- M02's DRAFT `AuthorizedQueryContextV1` is a compatibility candidate. M08 owns the canonical
  semantics and planning must choose a versioned migration/mapping, not silently treat it as final.
- Exact query-size, total-deadline and response-size constants remain M01 contract constants; M08
  must honor the accepted finite budgets without owning ingress.

Owner decisions required before the related plan/task can be READY:

| Decision | Owner | Blocking test/condition |
| --- | --- | --- |
| Public policy authority vs governed PoC seed and replacement date | Layer 5 policy owner, M08 | missing/expired/revoked/checksum/parity tests |
| Verified-principal handoff reusable outside management routes | Identity/platform and M01/M08 | forged-header/body and route-family tests |
| One canonical M08 context and migration of DRAFT variants | M08 with M01-M07 | lossless obligation mutation suite |
| L3-M01 general asset/source/classification/row/field filtering | L3-M01/M03 | denied-first pre-limit/pagination integration |
| L3-M02 source/row/field filtering where policy requires it | L3-M02/M04 | denied-first pre-top-k/rank/count integration |
| L3-M03 node/edge asset/source/classification/row/field filtering | L3-M03/M05 | denied-node pre-path/topology integration |
| L3-M04 selector-bound lineage, filtered catalog and revalidation authority | L3-M04/M06 | snapshot/pagination/locator/count and revoke-race tests |
| M07 redaction-address and M01 final status/error/audit handoff | M07/M01/M08 | nested mask/drop, support repair and leak scan |

## Acceptance checkpoints

1. **Contract checkpoint**: owner-reviewed, strict logical policy/context/capability/hit/POST/
   revalidation contracts and four-port matrix exist; every gap has a producer, consumer test and
   safe fallback.
2. **Domain/application checkpoint**: PRE, intersection, capability gating, hit checks, POST,
   revalidation and retry rules pass AC01-AC21 with deterministic fakes and 0 prohibited calls.
3. **Handoff checkpoint**: M01-M07 accept the canonical context and POST result; real producers prove
   supported prefilters and blocked dimensions remain disabled.
4. **Verification checkpoint**: same-SHA real integration, security races, leak scan, architecture,
   compatibility and performance evidence satisfy CP02-CP06 without changing checkpoint status in
   this specification.

## Clarifications

No unresolved user clarification is required for specification. The owner decisions above are
explicit dependency gates with deny-by-default behavior; they do not authorize implementation or
integration claims.
