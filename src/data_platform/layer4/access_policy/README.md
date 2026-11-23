# L4-M08 Access Policy Enforcement

This module owns PRE policy decisions, the immutable authorized query context, producer capability
gates, per-hit decisions, POST masking/drop and final policy/snapshot revalidation.

The composition root is disabled by default. `PocPolicyCatalog` is immutable, fixture-scoped and
eligible only for local-candidate evidence; it has no write API, cache or stale fallback. Production
enablement requires an accepted Layer 5 policy reader, accepted producer capabilities, an accepted
M07 POST handoff and same-SHA CP06 evidence. Unsupported dimensions fail before producer I/O.

M08 owns no database or migration. M01 owns orchestration, transport mapping, audit delivery and the
single whole-request retry. No POST result is releasable until final authority returns `RELEASE`.
