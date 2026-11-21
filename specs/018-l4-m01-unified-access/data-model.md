# Data Model: L4-M01 Unified Data & Knowledge Access API

M01 owns no durable business data or database schema. The entities below are immutable public or
application values for one request. Persistence by another owner does not transfer write authority
to M01.

## 1. KnowledgeQuery

Identity: `(organization_id, request_id)` for trace purposes only; it is not an idempotency or
authorization key.

Fields:

- contract/schema version, request ID, optional client correlation ID;
- claimed organization ID, purpose code and ordered unique scope keys;
- exactly one tagged payload: `TextQuery` or `StructuredQuery`;
- query mode `AUTO | STRUCTURED | LEXICAL | DENSE | HYBRID | GRAPH | LINEAGE`;
- narrowing filters, snapshot selector, top-k, page size, optional cursor and deadline.

Validation:

- body <=64 KiB; text <=8 KiB UTF-8; 1-16 scopes; top-k 1-20; page 1-100;
- deadline is timezone-aware, future and <=30 seconds from receipt;
- text and structured payload are mutually exclusive; mode/payload combinations are allowlisted;
- filters are declarative narrowing values only, never SQL/Cypher/executable expressions;
- PINNED contains exact identity/checksum for every scope and never falls back to CURRENT.
- runtime validation requires PINNED pins to have unique scope keys and match `scope_keys` exactly;
  JSON Schema shape validation alone is not sufficient for this bijection.

## 2. VerifiedPrincipal

Server-owned projection: principal ID, organization ID, roles, scopes and authentication reference.
It never comes from the request body. M01 compares organization and forwards it to M08; M01 does not
decide policy from roles.

## 3. AuthorizedQueryContext

External L4-M08 value consumed by M01: decision/reference, policy ID/version/checksum, principal,
organization, purpose, allowed scopes/assets/sources/fields/classification, row predicate reference,
masks/obligations and revalidation token. It can only narrow `KnowledgeQuery`.

## 4. SnapshotBinding and SnapshotSet

`SnapshotBinding` fields:

- organization ID and scope key;
- manifest ID/version/checksum;
- receipt ID/checksum;
- L3-M04 head token and store projection versions;
- eligibility state/reference and resolution timestamp.

`SnapshotSet` is an ordered, unique-scope tuple plus a canonical root. Every dependency result must
match one binding. A retry creates a new set and discards all prior branch output.

Rules:

- one binding per scope per attempt;
- CURRENT requires an eligible completed receipt; PINNED also requires M08 historical permission;
- wrong tenant/checksum, revoked/not-ready head or missing required field is terminal for the attempt;
- normal head advance does not invalidate an old binding unless eligibility/revalidation says so.

## 5. RetrievalPlanReference and BranchExecution

M01 stores only a reference/projection of the M02 plan:

- plan ID/version/checksum and snapshot-set root;
- branch ID, modality, dependency `REQUIRED | OPTIONAL`, dependency IDs and sub-deadline;
- execution state `PENDING | READY | RUNNING | SUCCEEDED | NO_MATCH | FAILED | TIMED_OUT | CANCELLED`;
- safe dependency code and result reference, never raw unmasked diagnostic data.

M01 cannot add a branch or change dependency classification.

## 6. QueryAttempt lifecycle

States:

```text
RECEIVED
  -> VALIDATED
  -> PRINCIPAL_VERIFIED
  -> PRE_AUTHORIZED
  -> SNAPSHOTS_PINNED
  -> PLANNED
  -> EXECUTING
  -> COMPOSED
  -> POST_AUTHORIZED
  -> REVALIDATED
  -> AUDIT_ACKNOWLEDGED
  -> RELEASED
```

Terminal alternatives:

- `REJECTED` from validation, identity, PRE, cursor, quota or explicit-pin failure;
- `FAILED` from required dependency, evidence, POST, eligibility, audit or response budget failure;
- `DEADLINE_EXCEEDED` from total deadline;
- `CANCELLED` when the caller cancels before release.

Only the current state may transition forward. Terminal attempts reject late results. One transient
snapshot race may create a second whole `QueryAttempt` under the same public request/deadline;
outputs from attempts never merge.

## 7. ComposedKnowledgeResult

External L4-M07 value consumed by M01:

- outcome candidate and status basis;
- typed facts/chunks/paths as opaque public projections;
- result-to-evidence and result-to-citation associations;
- conflicts, missing-support reasons and safe warnings.

M01 validates organization/snapshot associations and response budgets, then passes this value to
M08 POST. It does not create or reinterpret an assertion/citation.

## 8. GovernedKnowledgeResponse

Fields:

- contract/schema version, request/correlation IDs;
- policy decision reference/version/checksum;
- complete snapshot binding tuple;
- status `ANSWERED | PARTIAL | NO_MATCH | INSUFFICIENT_EVIDENCE |
  NEEDS_DISAMBIGUATION`;
- typed results and evidence/citation associations;
- masked field identifiers, safe warnings and optional next cursor.

Rules:

- `ANSWERED`: all required branches and mandatory support succeeded;
- `PARTIAL`: only predeclared optional loss with still-valid evidence;
- `NO_MATCH`: completed authorized searches found nothing eligible;
- `INSUFFICIENT_EVIDENCE`: candidate/conclusion lacks mandatory support;
- `NEEDS_DISAMBIGUATION`: no safe bounded target/plan;
- serialized response <=1 MiB; evidence associations are never truncated away.
- runtime validation enforces unique IDs, result/evidence/citation referential integrity and status
  cardinality (`ANSWERED`/`PARTIAL` have results; `NO_MATCH`/`NEEDS_DISAMBIGUATION` do not).

## 9. SafeError

Fields mirror shared `ErrorEnvelope`: schema version, producer, uppercase underscore code, safe
message, retryable, UTC timestamp, correlation UUID and optional allowlisted details.

Stable M01 code families:

- identity/policy: `L4_AUTH_REQUIRED`, `L4_ACCESS_DENIED`, `L4_POLICY_UNAVAILABLE`;
- validation/budget: `L4_INVALID_REQUEST`, `L4_BUDGET_EXCEEDED`, `L4_RATE_LIMITED`;
- snapshot/cursor: `L4_SNAPSHOT_UNAVAILABLE`, `L4_SNAPSHOT_REVOKED`,
  `L4_PIN_STALE`, `L4_CURSOR_INVALID`;
- dependency/evidence: `L4_FILTER_UNSUPPORTED`, `L4_STORE_UNAVAILABLE`,
  `L4_EVIDENCE_GAP`, `L4_AUDIT_UNAVAILABLE`;
- execution: `L4_DEADLINE_EXCEEDED`, `L4_INTERNAL_ERROR`.

No detail contains raw query, business value, token, internal endpoint, exception or DSN.

## 10. CursorClaims

Signed, non-confidential claims:

- contract version and key ID;
- organization/principal/purpose;
- policy checksum, request hash and snapshot-set root;
- page position, issued-at and expires-at.

Raw query/filter/business data is excluded. Any signature, expiry or binding mismatch rejects before
M02/L3 calls.

## 11. AuditMetadataEvent

Fields: event ID/version, request/correlation IDs, principal ID, organization, purpose, policy
decision reference/checksum, snapshot references, requested/executed modalities, safe asset IDs,
outcome, duration, mask count, denial code and timestamp.

The event excludes tokens, query text, vectors, snippets, business values and unmasked fields.
Allowed response requires `ACKNOWLEDGED`; denied response remains denied if the sink fails.

## 12. CapabilitySnapshot

For each `CURATED | VECTOR | GRAPH | LINEAGE | POLICY`:

- state `UNAVAILABLE | DEGRADED | AVAILABLE`;
- accepted contract version/checkpoint reference;
- safe reason code and observed timestamp.

`POLICY` and the requested modality must be AVAILABLE before business execution. Source importability
or a passing unit test alone cannot produce AVAILABLE.
