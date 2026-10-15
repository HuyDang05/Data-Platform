# Data Model: L5-M01 Management Gateway

L5-M01 owns no Layer 1 business persistence.

| Projection/value | Owner | Key fields/invariants |
| --- | --- | --- |
| Management request context | L5-M01 transport | organization, principal, roles, request/correlation IDs |
| Page request/result | L5-M01 contract | page size 1..200, allowlisted sort/filter, opaque cursor |
| Capability decision | L1-M02 | connector/action/allowed/code/reason; server authoritative |
| Source/config projection | L1-M01 | sanitized immutable versions; no credential material |
| Durable run | L1-M03 | UUID, exact config snapshot, state, attempt, lease, deadline, terminal code |
| Candidate/manifest/reference | L1-M03 | eligibility/publish gates, immutable versions and receipts |
| Problem | L5-M01 mapping | status, code, safe detail, correlation ID |

Run state follows QUEUED → RUNNING → SUCCEEDED/PARTIAL/FAILED/CANCELLED/EXPIRED. PARTIAL may resume
only against the same exact snapshot/cursor. Terminal state is first-writer-wins.
