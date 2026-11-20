# Counts and roots

Real acceptance fixture: **BLOCKED** because M04 and an approved Neo4j target are absent.

The deterministic local recovery fixture wrote one page containing one entity. After a simulated
crash following commit and before acknowledgment, replay produced zero additional pages/entities,
reported one unchanged page and preserved the original graph root. This proves local idempotency
logic only; M05/M06 fixture-wide counts and roots remain unmeasured.
